# GigaMail — mail for your AI agent
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""Notifica desktop locale, best-effort.

Il canale "PC" della notifica di approvazione: quando il watcher (o un
tool MCP) crea una richiesta, l'umano deve VEDERLA anche se non sta
guardando ne' la chat ne' la console. Windows: toast nativa (WinRT, la
stessa famiglia gia' usata per Windows Hello); macOS: osascript; Linux:
notify-send se esiste.

La toast NON approva mai da sola: i suoi bottoni (Approva/Rifiuta) aprono
un URL gigamail:// che lancia la CLI, e la CLI alza Windows Hello. Il
canale che mostra apre la porta; solo l'umano la passa.

GIGAMAIL_NOTIFY_DESKTOP=0 la spegne (default: attiva).
"""
import logging
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import List, Optional, Tuple

_APP_ID = "GigaMail"
# Drawn by Windows next to the name in every notification.
_LOGO = Path(__file__).resolve().parent.parent / "assets" / "notification-logo.png"
_log = logging.getLogger(__name__)


def enabled() -> bool:
    return os.environ.get("GIGAMAIL_NOTIFY_DESKTOP", "1") not in ("0", "false", "")


def _xml_escape(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))


# Misurato dal vivo (Windows 11, 2026-08-21): la chiave di registro
# HKCU\Software\Classes\AppUserModelId da sola NON basta — Windows scarta
# silenziosamente le toast finche' non esiste un collegamento nel menu
# Start (per-utente) con la proprieta' System.AppUserModel.ID. E' il
# requisito documentato per le app desktop non pacchettizzate; qui lo
# assolviamo da soli, una volta, senza installer. Il COM (IShellLink +
# IPropertyStore) lo fa un PowerShell embedded: farlo in ctypes puro
# sarebbe piu' fragile del problema che risolve.
_SHORTCUT_PS = r'''
$code = @"
using System;
using System.Runtime.InteropServices;
public static class ShortcutWithAumid {
  [ComImport, Guid("00021401-0000-0000-C000-000000000046")] class ShellLink { }
  [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("000214F9-0000-0000-C000-000000000046")]
  interface IShellLinkW {
    void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] System.Text.StringBuilder f, int cch, IntPtr pfd, uint fl);
    void GetIDList(out IntPtr p); void SetIDList(IntPtr p);
    void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] System.Text.StringBuilder s, int cch);
    void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string s);
    void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] System.Text.StringBuilder s, int cch);
    void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string s);
    void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] System.Text.StringBuilder s, int cch);
    void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string s);
    void GetHotkey(out short h); void SetHotkey(short h);
    void GetShowCmd(out int c); void SetShowCmd(int c);
    void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] System.Text.StringBuilder s, int cch, out int i);
    void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string s, int i);
    void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string s, uint r);
    void Resolve(IntPtr h, uint f);
    void SetPath([MarshalAs(UnmanagedType.LPWStr)] string s);
  }
  [StructLayout(LayoutKind.Sequential, Pack = 4)] struct PropertyKey { public Guid fmtid; public uint pid; }
  [StructLayout(LayoutKind.Explicit)] struct PropVariant {
    [FieldOffset(0)] public ushort vt; [FieldOffset(8)] public IntPtr p;
  }
  [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")]
  interface IPropertyStore {
    void GetCount(out uint n); void GetAt(uint i, out PropertyKey k);
    void GetValue(ref PropertyKey k, out PropVariant v);
    void SetValue(ref PropertyKey k, ref PropVariant v); void Commit();
  }
  [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("0000010b-0000-0000-C000-000000000046")]
  interface IPersistFile {
    void GetClassID(out Guid g); void IsDirty();
    void Load([MarshalAs(UnmanagedType.LPWStr)] string f, uint m);
    void Save([MarshalAs(UnmanagedType.LPWStr)] string f, [MarshalAs(UnmanagedType.Bool)] bool r);
    void SaveCompleted([MarshalAs(UnmanagedType.LPWStr)] string f);
    void GetCurFile([MarshalAs(UnmanagedType.LPWStr)] out string f);
  }
  public static void Create(string lnk, string target, string aumid) {
    var link = (IShellLinkW)new ShellLink();
    link.SetPath(target);
    var store = (IPropertyStore)link;
    var key = new PropertyKey { fmtid = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), pid = 5 };
    var pv = new PropVariant { vt = 31, p = Marshal.StringToCoTaskMemUni(aumid) };
    store.SetValue(ref key, ref pv); store.Commit();
    Marshal.FreeCoTaskMem(pv.p);
    ((IPersistFile)link).Save(lnk, true);
  }
}
"@
Add-Type -TypeDefinition $code
[ShortcutWithAumid]::Create($env:GM_LNK, $env:GM_TARGET, $env:GM_AUMID)
'''


# Click sulla toast → approvazione. La toast puo' solo APRIRE un URL
# (activationType="protocol"): lo schema gigamail:// lancia la CLI —
# `gigamail open-url gigamail://approve/<id>` → `approvals approve` →
# prompt Hello. La toast non approva mai da sola: apre la porta, l'umano
# la passa.
#
# Misurato dal vivo (Windows 11, 2026-08-22): la registrazione PER-UTENTE
# (HKCU\Software\Classes) basta alla shell (Start-Process gigamail://...
# apre la CLI) ma NON ai bottoni delle toast, che risolvono lo schema solo
# dalle registrazioni DI MACCHINA (HKLM). Nemmeno Capabilities +
# RegisteredApplications per-utente bastano (provato). Quindi:
#   - `gigamail desktop-setup` scrive HKLM una volta, con prompt UAC
#     (register_protocol_machine);
#   - finche' non e' fatto, la toast esce SENZA bottoni (il testo dice
#     comunque come approvare): meglio di un dialogo "Ottieni un'app".
PROTOCOL = "gigamail"
# The summary toast's button: the console's "Waiting for you" list.
PENDING_URL = "gigamail://pending"
# The board reminder's click: the console's board for today.
BOARD_URL = "gigamail://board"


_PROTOCOL_ARGS = '-m gigamail.cli open-url "%1"'
# Machines registered before the module was renamed have this in HKLM,
# pointing at the OLD project's venv. It was accepted as valid, and the
# toast buttons kept opening that old CLI in a terminal (no bridge to the
# console, a python process left waiting for ENTER at every click). Not
# ours any more: the console offers "enable the buttons" again, and one
# UAC prompt moves HKLM to this installation.
_LEGACY_PROTOCOL_ARGS = '-m ade_mail_agent.cli open-url "%1"'


def protocol_command() -> str:
    return f'"{sys.executable}" {_PROTOCOL_ARGS}'


def protocol_registered() -> bool:
    """True se HKLM lancia la CLI GigaMail sullo schema gigamail://.

    Il confronto NON e' con sys.executable. Che i bottoni funzionino
    dipende dal comando REGISTRATO — un python che esiste e che sa aprire
    `gigamail.cli open-url` — non dal fatto che sia lo stesso
    interprete che in questo momento sta costruendo la toast. Con
    l'uguaglianza esatta bastava un secondo interprete sulla macchina (il
    python di sistema accanto a quello del venv) perche' la toast uscisse
    muta, in silenzio e senza che niente lo spiegasse: il caso piu'
    frequente, non quello raro.

    Resta stretto dove serve: gli argomenti devono essere esattamente i
    nostri e l'eseguibile deve esistere davvero, cosi' una registrazione
    di qualcun altro — o rimasta indietro rispetto a un venv cancellato —
    non ci fa promettere bottoni che poi darebbero "Ottieni un'app"."""
    if sys.platform != "win32":
        return False
    val = _machine_command()
    return val is not None and registered_command_ok(val)


def _machine_command() -> Optional[str]:
    """The command HKLM runs for gigamail://, None when there is none."""
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                           rf"Software\Classes\{PROTOCOL}\shell\open\command")
        val, _ = winreg.QueryValueEx(k, None)
        winreg.CloseKey(k)
    except Exception:
        return None
    return str(val)


def buttons_off_reason() -> str:
    """Why a toast would go out without its buttons: "" when they work,
    "legacy" when HKLM still runs the old ade_mail_agent CLI, "missing"
    when HKLM has no usable command, "platform" off Windows. A toast that
    lost its buttons said nothing about it, and the audit called it a
    toast like any other."""
    if sys.platform != "win32":
        return "platform"
    if protocol_registered():
        return ""
    val = (_machine_command() or "").strip()
    if val.lower().endswith(_LEGACY_PROTOCOL_ARGS.lower()):
        return "legacy"
    return "missing"


def registered_command_ok(val: str) -> bool:
    """Il comando letto da HKLM e' il nostro e puo' partire? Pura, cosi'
    il caso "secondo interprete" resta coperto da un test invece che da un
    registro di Windows."""
    val = (val or "").strip()
    if val.lower().endswith(_PROTOCOL_ARGS.lower()):
        exe = val[: -len(_PROTOCOL_ARGS)].strip().strip('"')
        return bool(exe) and os.path.exists(exe)
    return False


def register_protocol_machine() -> bool:
    r"""Scrive HKLM\Software\Classes\gigamail con un PowerShell elevato
    (prompt UAC: e' l'utente a dire si'). Ritorna True se dopo la
    registrazione risulta corretta. Idempotente."""
    if sys.platform != "win32":
        return False
    if protocol_registered():
        return True
    # A legacy registration is REPLACED, not kept: that is the point.
    cmd = protocol_command().replace("'", "''")
    base = "HKLM:\\Software\\Classes\\" + PROTOCOL
    sub = base + "\\shell\\open\\command"
    script = "\n".join([
        f"$cmd = '{cmd}'",
        f"New-Item -Path '{base}' -Force | Out-Null",
        f"Set-ItemProperty '{base}' -Name '(default)' -Value 'URL:GigaMail'",
        f"Set-ItemProperty '{base}' -Name 'URL Protocol' -Value ''",
        f"New-Item -Path '{sub}' -Force | Out-Null",
        f"Set-ItemProperty '{sub}' -Name '(default)' -Value $cmd",
    ])
    path = ""
    try:
        import tempfile
        fd, path = tempfile.mkstemp(prefix="gigamail-protocol-", suffix=".ps1")
        with os.fdopen(fd, "w", encoding="utf-8-sig") as f:
            f.write(script)
        # Lo script viaggia su file: niente quoting annidato; -Verb RunAs
        # apre il prompt UAC, -Wait aspetta che l'utente risponda.
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             "Start-Process powershell -Verb RunAs -Wait -ArgumentList "
             f"'-NoProfile','-ExecutionPolicy','Bypass','-File','{path}'"],
            timeout=300, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        return False
    finally:
        try:
            os.unlink(path)
        except Exception:
            pass
    return protocol_registered()


def _win_register_protocol() -> None:
    """Registrazione per-utente (HKCU): serve a ShellExecute e non guasta;
    per le toast conta register_protocol_machine()."""
    try:
        import winreg
        base = rf"Software\Classes\{PROTOCOL}"
        k = winreg.CreateKey(winreg.HKEY_CURRENT_USER, base)
        winreg.SetValueEx(k, None, 0, winreg.REG_SZ, "URL:GigaMail")
        winreg.SetValueEx(k, "URL Protocol", 0, winreg.REG_SZ, "")
        winreg.CloseKey(k)
        k = winreg.CreateKey(winreg.HKEY_CURRENT_USER, base + r"\shell\open\command")
        winreg.SetValueEx(k, None, 0, winreg.REG_SZ, protocol_command())
        winreg.CloseKey(k)
    except Exception:
        pass


def actions_supported() -> bool:
    """Bottoni cliccabili sulla toast: solo Windows con lo schema
    registrato a livello macchina (gigamail desktop-setup)."""
    return sys.platform == "win32" and protocol_registered()


def build_toast_xml(title: str, body: str,
                    actions: Optional[List[Tuple[str, str]]] = None,
                    sticky: bool = True) -> str:
    """XML della toast. `actions` = [(etichetta, url gigamail://...)]:
    diventano bottoni; il primo e' anche il click sul corpo."""
    xml = "<toast"
    if actions:
        xml += f" activationType='protocol' launch='{_xml_escape(actions[0][1])}'"
        # scenario='reminder': la toast RESTA a schermo finche' l'umano
        # non decide, invece di sparire dopo pochi secondi. Windows non
        # espone una durata arbitraria per il popup (duration='long'
        # arriva a ~25s): per un'approvazione che scade in 15 minuti
        # l'unica cosa sensata e' che non se ne vada da sola. Richiede
        # almeno un bottone, e qui ce ne sono quattro.
        # `sticky=False` is for a toast whose button only opens a page
        # (the board reminder): nothing expires, so it goes away by itself.
        xml += " scenario='reminder'" if sticky else " duration='long'"
    else:
        xml += " duration='long'"
    xml += ("><visual><binding template='ToastGeneric'>"
            f"<text>{_xml_escape(title)}</text>"
            f"<text>{_xml_escape(body)}</text>"
            "</binding></visual>")
    if actions:
        xml += "<actions>"
        for label, url in actions[:5]:
            xml += (f"<action content='{_xml_escape(label)}' "
                    f"activationType='protocol' arguments='{_xml_escape(url)}'/>")
        xml += "</actions>"
    xml += "</toast>"
    return xml


def _win_shortcut_path() -> str:
    return os.path.join(os.environ.get("APPDATA", ""),
                        "Microsoft", "Windows", "Start Menu", "Programs",
                        f"{_APP_ID}.lnk")


def _win_register_aumid() -> None:
    """Registrazione completa dell'AppID, idempotente e best-effort:
    chiave HKCU + collegamento Start Menu con System.AppUserModel.ID —
    senza il secondo, Windows scarta le toast in silenzio."""
    try:
        import winreg
        key = winreg.CreateKey(
            winreg.HKEY_CURRENT_USER,
            rf"Software\Classes\AppUserModelId\{_APP_ID}")
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, "GigaMail")
        if _LOGO.is_file():      # without it: a generic icon
            winreg.SetValueEx(key, "IconUri", 0, winreg.REG_SZ, str(_LOGO))
        winreg.CloseKey(key)
    except Exception:
        pass
    try:
        lnk = _win_shortcut_path()
        if os.path.exists(lnk):
            return
        import shutil
        target = shutil.which("gigamail") or sys.executable
        env = dict(os.environ, GM_LNK=lnk, GM_TARGET=target, GM_AUMID=_APP_ID)
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive",
             "-ExecutionPolicy", "Bypass", "-Command", _SHORTCUT_PS],
            env=env, timeout=30, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def _toast_tag(actions: Optional[List[Tuple[str, str]]]) -> str:
    """Identita' della toast: la request_id che i bottoni aprono.

    Serve a due cose opposte e ugualmente necessarie. Senza tag,
    Windows accorpa le notifiche della stessa app e cinque
    approvazioni diverse finiscono una sopra l'altra: ne vedi una e le
    altre quattro spariscono. Con il tag ognuna e' distinta e restano
    tutte. E rilanciare la MEDESIMA richiesta sostituisce la sua
    toast invece di aggiungerne una copia."""
    import re
    for _, url in actions or []:
        # largo di proposito: un id che non combacia con la regex
        # farebbe tornare il tag vuoto, cioe' di nuovo le toast
        # accorpate, e in silenzio.
        m = re.search(r"(req_[0-9A-Za-z]+)", url)
        if m:
            return m.group(1)[:64]
        # A new-mail notice: one toast per mail.
        if url.startswith("gigamail://mail/"):
            from . import new_mail_notice
            return new_mail_notice.toast_tag(url)
        # The summary of a busy tick: a newer one replaces the older.
        if url == PENDING_URL:
            return "pending"
        # The board reminder: a newer one replaces the older.
        if url == BOARD_URL:
            return "board"
        # The "how did the appointment go" question: one toast per meeting.
        m = re.search(r"outcome/([0-9a-f]{8})", url)
        if m:
            return f"outcome_{m.group(1)}"
        # A client-reply alert: one toast per reply.
        m = re.search(r"reply/([0-9a-f]{8})", url)
        if m:
            return f"reply_{m.group(1)}"
    return ""


def _buttons_or_note(body: str, actions: Optional[List[Tuple[str, str]]],
                     reason: str) -> Tuple[str, Optional[List[Tuple[str, str]]]]:
    """The toast keeps its buttons when the scheme works; otherwise it goes
    out without them (they would open "Get an app") and says why and where
    to turn them on, instead of leaving the user with nothing to press."""
    if not actions or not reason:
        return body, actions
    from gigamail import policy
    it = policy.user_lang() == "it"
    if reason == "legacy":
        why = ("Bottoni spenti: lo schema gigamail:// apre ancora una vecchia installazione."
               if it else "Buttons off: gigamail:// still opens an old installation.")
    else:
        why = ("Bottoni spenti: lo schema gigamail:// non è registrato."
               if it else "Buttons off: gigamail:// is not registered.")
    how = ("Attivali in GigaMail, Automazioni → Notifiche sul PC → Attiva bottoni (UAC)."
           if it else "Turn them on in GigaMail, Automations → Desktop notifications → "
                      "Enable buttons (UAC).")
    return f"{body}\n{why} {how}", None


def _win_toast(title: str, body: str,
               actions: Optional[List[Tuple[str, str]]] = None,
               expires_in: Optional[int] = None,
               sticky: bool = True) -> bool:
    _win_register_aumid()
    if actions:
        _win_register_protocol()
        body, actions = _buttons_or_note(body, actions, buttons_off_reason())
    try:
        from winrt.windows.data.xml.dom import XmlDocument  # type: ignore
        from winrt.windows.ui.notifications import (  # type: ignore
            ToastNotification,
            ToastNotificationManager,
        )
    except ImportError:
        return _win_toast_powershell(title, body)
    xml = build_toast_xml(title, body, actions, sticky)
    doc = XmlDocument()
    doc.load_xml(xml)
    # pywinrt 3.x espone l'overload con application_id come *_with_id;
    # versioni piu' vecchie come argomento posizionale. Proviamo entrambe.
    try:
        notifier = ToastNotificationManager.create_toast_notifier_with_id(_APP_ID)
    except AttributeError:
        notifier = ToastNotificationManager.create_toast_notifier(_APP_ID)
    notifica = ToastNotification(doc)
    tag = _toast_tag(actions)
    if tag:
        try:
            notifica.tag = tag
            notifica.group = "approvals"
        except Exception:
            pass  # best-effort: meglio una toast accorpata che nessuna
    if expires_in:
        # Quanto resta nel centro notifiche: la richiesta scade, e una
        # toast che sopravvive alla scadenza invita a premere Approva
        # su qualcosa che non e' piu' approvabile.
        try:
            import datetime as _dt
            notifica.expiration_time = (_dt.datetime.now(_dt.timezone.utc)
                                        + _dt.timedelta(seconds=expires_in))
        except Exception:
            pass
    notifier.show(notifica)
    return True


def dismiss(request_id: str) -> bool:
    """Toglie dal centro notifiche la toast di una richiesta gia' decisa.

    La toast restava li' anche dopo un si' o un no da Telegram, dalla
    console o dalla CLI, e invitava a premere Approva su qualcosa che non
    era piu' da decidere. Il tag e' la request_id (_toast_tag), il gruppo
    "approvals". Best-effort: mai eccezioni verso chi decide."""
    import re
    tag = str(request_id or "")
    if sys.platform != "win32" or not re.fullmatch(r"req_[0-9A-Za-z]{1,60}", tag):
        return False
    try:
        from winrt.windows.ui.notifications import (  # type: ignore
            ToastNotificationManager,
        )
    except ImportError:
        return _win_dismiss_powershell(tag)
    try:
        storia = ToastNotificationManager.history
        try:
            storia.remove_grouped_tag_with_id(tag, "approvals", _APP_ID)
        except AttributeError:
            storia.remove(tag, "approvals", _APP_ID)
        return True
    except Exception:
        return False


def _win_dismiss_powershell(tag: str) -> bool:
    import subprocess
    script = (
        "[Windows.UI.Notifications.ToastNotificationManager,"
        " Windows.UI.Notifications, ContentType=WindowsRuntime] > $null; "
        "[Windows.UI.Notifications.ToastNotificationManager]::History.Remove("
        f"'{tag}', 'approvals', '{_APP_ID}')")
    try:
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive",
                        "-Command", script], capture_output=True, timeout=15)
        return True
    except Exception:
        return False


def _win_toast_powershell(title: str, body: str) -> bool:
    """Fallback senza dipendenze: la stessa toast, costruita da PowerShell.
    Il testo viaggia via variabili d'ambiente, mai interpolato nel comando."""
    script = (
        "[Windows.UI.Notifications.ToastNotificationManager,"
        "Windows.UI.Notifications,ContentType=WindowsRuntime]|Out-Null;"
        "[Windows.Data.Xml.Dom.XmlDocument,Windows.Data.Xml.Dom.XmlDocument,"
        "ContentType=WindowsRuntime]|Out-Null;"
        "$x=New-Object Windows.Data.Xml.Dom.XmlDocument;"
        "$t=\"<toast><visual><binding template='ToastGeneric'><text>\""
        "+[System.Security.SecurityElement]::Escape($env:GM_TITLE)"
        "+\"</text><text>\""
        "+[System.Security.SecurityElement]::Escape($env:GM_BODY)"
        "+\"</text></binding></visual></toast>\";"
        "$x.LoadXml($t);"
        "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("
        "'GigaMail').Show((New-Object Windows.UI.Notifications.ToastNotification $x))"
    )
    env = dict(os.environ, GM_TITLE=title, GM_BODY=body)
    subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden",
         "-Command", script],
        env=env, timeout=15, stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def _mac_notify(title: str, body: str) -> bool:
    def _q(s: str) -> str:
        return s.replace("\\", "\\\\").replace('"', '\\"')
    subprocess.run(
        ["osascript", "-e",
         f'display notification "{_q(body)}" with title "{_q(title)}"'],
        timeout=15, stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def _linux_notify(title: str, body: str) -> bool:
    import shutil
    if not shutil.which("notify-send"):
        return False
    subprocess.run(["notify-send", title, body], timeout=15,
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    return True


def notify(title: str, body: str, background: bool = True,
           actions: Optional[List[Tuple[str, str]]] = None,
           expires_in: Optional[int] = None,
           sticky: bool = True) -> bool:
    """Mostra una notifica di sistema. Mai eccezioni verso il chiamante,
    mai bloccante (di default parte in un thread): l'esito della notifica
    non deve influenzare la creazione della richiesta."""
    if not enabled():
        return False

    def _run():
        try:
            if sys.platform == "win32":
                _win_toast(title, body, actions, expires_in, sticky)
            elif sys.platform == "darwin":
                _mac_notify(title, body)
            else:
                _linux_notify(title, body)
        except Exception as e:
            # Best-effort towards the caller, but not silent: the watcher's
            # log is where "no toast came" gets its answer.
            _log.warning("desktop notification failed: %s: %s",
                         type(e).__name__, e)

    if background:
        # NON daemon: un processo breve (watch --once, CLI) deve poter
        # uscire DOPO che la notifica e' partita, non ucciderla a meta'.
        threading.Thread(target=_run, daemon=False).start()
        return True
    _run()
    return True
