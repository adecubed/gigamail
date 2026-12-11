# GigaMail - mail for your AI agent
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""Windows Hello owned by an invisible window of GigaMail's own.

The CLI a notification button starts, the console's backend and the
watcher have no window. Asked by them, UserConsentVerifier's
RequestVerificationAsync hangs the Hello prompt on whatever window is in
front at that moment: the console, the terminal of another app. When that
window lost the foreground or closed, Windows cancelled the check
("Canceled") without the user touching it, and the request stayed waiting.

Here the prompt is asked for a window of ours, through
IUserConsentVerifierInterop.RequestVerificationForWindowAsync. The window
is fully transparent and has no taskbar button: the user sees only the
Hello prompt. It lives on its own thread until the answer comes, so no
other window can take the prompt away. Plain ctypes on combase/user32: the
winrt package does not expose the interop interface.
"""
import ctypes
import sys
import threading
import time
import uuid
from typing import Optional

# IUserConsentVerifierInterop (UserConsentVerifierInterop.h)
IID_USER_CONSENT_VERIFIER_INTEROP = uuid.UUID("39E050C3-4E74-441A-8DC0-B81104DF949C")
IID_ASYNC_INFO = uuid.UUID("00000036-0000-0000-C000-000000000046")
# A parameterised interface takes its IID from its signature (WinRT type
# system): a v5 UUID in this namespace.
_PINTERFACE_NAMESPACE = uuid.UUID("11f47ad5-7b73-42c0-abae-878b1e16adee")
_IASYNC_OPERATION = "{9fc2b0bb-e446-44e2-aa61-9cab8f636af2}"
_RESULT_SIGNATURE = "enum(Windows.Security.Credentials.UI.UserConsentVerificationResult;i4)"
_CLASS_NAME = "Windows.Security.Credentials.UI.UserConsentVerifier"

_STARTED, _COMPLETED = 0, 1          # AsyncStatus
CANCELED = 6                         # UserConsentVerificationResult.Canceled
# The user may have walked away: the prompt does not wait for ever.
_TIMEOUT_SECONDS = 10 * 60


def async_operation_iid(result_signature: str = _RESULT_SIGNATURE) -> uuid.UUID:
    """IID of IAsyncOperation<T> for T's WinRT type signature."""
    return uuid.uuid5(_PINTERFACE_NAMESPACE,
                      f"pinterface({_IASYNC_OPERATION};{result_signature})")


class HelloWindowError(RuntimeError):
    """The check could not be started for a window of ours. Nothing was
    shown to the user: the caller may still ask the usual way."""


class _GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_uint32), ("Data2", ctypes.c_uint16),
                ("Data3", ctypes.c_uint16), ("Data4", ctypes.c_ubyte * 8)]

    @classmethod
    def of(cls, u: uuid.UUID) -> "_GUID":
        return cls.from_buffer_copy(u.bytes_le)


def _method(ptr, index: int, *argtypes):
    """Method `index` of the COM vtable behind `ptr` (HRESULT-returning)."""
    vtable = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(vtable[index])


def _release(ptr) -> None:
    if ptr:
        vtable = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])(ptr)


def _check(hr: int, what: str) -> None:
    if hr < 0:
        raise HelloWindowError(f"{what}: HRESULT 0x{hr & 0xFFFFFFFF:08X}")


def _owner_window(user32) -> int:
    """A transparent, topmost window without a taskbar button, centred on
    the screen: the prompt opens over it."""
    from ctypes import wintypes
    WS_POPUP, WS_VISIBLE = 0x80000000, 0x10000000
    WS_EX_TOPMOST, WS_EX_TOOLWINDOW, WS_EX_LAYERED = 0x8, 0x80, 0x80000
    LWA_ALPHA = 0x2
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.CreateWindowExW.argtypes = [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
    sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    # "STATIC" is a system class: no window procedure of ours to keep alive.
    hwnd = user32.CreateWindowExW(
        WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_LAYERED, "STATIC", "GigaMail",
        WS_POPUP | WS_VISIBLE, sw // 2 - 1, sh // 2 - 1, 2, 2, None, None, None, None)
    if not hwnd:
        raise HelloWindowError(f"CreateWindowExW failed: {ctypes.get_last_error()}")
    user32.SetLayeredWindowAttributes(wintypes.HWND(hwnd), 0, 0, LWA_ALPHA)
    return hwnd


def _to_front(user32, kernel32, hwnd: int) -> None:
    """A process without the foreground may take it only with the
    foreground thread's input attached for a moment."""
    try:
        fg = user32.GetForegroundWindow()
        fg_thread = user32.GetWindowThreadProcessId(fg, None) if fg else 0
        me = kernel32.GetCurrentThreadId()
        attached = bool(fg_thread) and fg_thread != me \
            and user32.AttachThreadInput(me, fg_thread, True)
        try:
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        finally:
            if attached:
                user32.AttachThreadInput(me, fg_thread, False)
    except Exception:
        pass


def _pump(user32) -> None:
    from ctypes import wintypes
    msg = wintypes.MSG()
    while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):   # PM_REMOVE
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))


def _ask_here(reason: str) -> int:
    from ctypes import wintypes
    combase = ctypes.WinDLL("combase")
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32")
    combase.RoInitialize(ctypes.c_int(0))           # single-threaded apartment
    hstrings, factory, op, info, hwnd = [], ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p(), 0

    def hstring(text: str) -> ctypes.c_void_p:
        h = ctypes.c_void_p()
        _check(combase.WindowsCreateString(ctypes.c_wchar_p(text), ctypes.c_uint32(len(text)),
                                           ctypes.byref(h)), "WindowsCreateString")
        hstrings.append(h)
        return h

    try:
        iid = _GUID.of(IID_USER_CONSENT_VERIFIER_INTEROP)
        _check(combase.RoGetActivationFactory(hstring(_CLASS_NAME), ctypes.byref(iid),
                                              ctypes.byref(factory)), "RoGetActivationFactory")
        hwnd = _owner_window(user32)
        _to_front(user32, kernel32, hwnd)
        _pump(user32)
        iid_op = _GUID.of(async_operation_iid())
        # After IInspectable's six methods: RequestVerificationForWindowAsync.
        _check(_method(factory, 6, wintypes.HWND, ctypes.c_void_p, ctypes.POINTER(_GUID),
                       ctypes.POINTER(ctypes.c_void_p))(
                           factory, hwnd, hstring(reason or "GigaMail"),
                           ctypes.byref(iid_op), ctypes.byref(op)),
               "RequestVerificationForWindowAsync")
        iid_info = _GUID.of(IID_ASYNC_INFO)
        _check(_method(op, 0, ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p))(
            op, ctypes.byref(iid_info), ctypes.byref(info)), "QueryInterface(IAsyncInfo)")
        # From here on the prompt is on screen: no error may let the
        # caller ask a second time, so every failure reads as Canceled.
        get_status = _method(info, 7, ctypes.POINTER(ctypes.c_int))
        status = ctypes.c_int(_STARTED)
        deadline = time.monotonic() + _TIMEOUT_SECONDS
        while True:
            _pump(user32)
            if get_status(info, ctypes.byref(status)) < 0 or status.value != _STARTED:
                break
            if time.monotonic() > deadline:
                _method(info, 9)(info)                   # Cancel
                return CANCELED
            time.sleep(0.05)
        if status.value != _COMPLETED:
            return CANCELED
        result = ctypes.c_int(CANCELED)
        # IAsyncOperation<T>: put_Completed, get_Completed, GetResults.
        if _method(op, 8, ctypes.POINTER(ctypes.c_int))(op, ctypes.byref(result)) < 0:
            return CANCELED
        return int(result.value)
    finally:
        _release(info)
        _release(op)
        _release(factory)
        for h in hstrings:
            combase.WindowsDeleteString(h)
        if hwnd:
            user32.DestroyWindow(wintypes.HWND(hwnd))
        combase.RoUninitialize()


def ask(reason: str) -> int:
    """UserConsentVerificationResult (0 = verified) for `reason`, the
    prompt owned by an invisible window of ours. Runs on a thread of its
    own (its own window and apartment). HelloWindowError: nothing was
    shown, the caller may ask the usual way."""
    if sys.platform != "win32":
        raise HelloWindowError("Windows only")
    box: dict = {}

    def runner():
        try:
            box["r"] = _ask_here(reason)
        except BaseException as e:      # handed over to the caller's thread
            box["e"] = e

    t = threading.Thread(target=runner, name="gigamail-hello", daemon=True)
    t.start()
    t.join()
    if "e" in box:
        e = box["e"]
        raise e if isinstance(e, HelloWindowError) else HelloWindowError(str(e))
    result: Optional[int] = box.get("r")
    if result is None:
        raise HelloWindowError("no result")
    return result
