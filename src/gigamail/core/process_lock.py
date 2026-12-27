"""A lock between processes, for the few decisions two GigaMail processes
must not take at the same time.

The console's backend, the watcher, the MCP server and the one-shot run at
login are separate processes on the same data folder. A threading lock
means nothing between them: the backend and the login start both saw "no
watcher running" in the same second, and each started one.

The lock is a file in the application folder, next to rules.db: what the
locks protect is the watcher on those rules, so two processes that share
the rules share the locks too, wherever each keeps its mail data. It is
locked with the operating system's own call (released by the system if
the process dies, so a crash never leaves it taken). Hold it for the
decision only, never across slow work; a lock for the life of a process
is hold_for_life.
"""
import contextlib
import os
import time

from .data_paths import app_root

POLL_SECONDS = 0.05


class LockTimeout(Exception):
    """The lock stayed with another process for the whole wait."""


def _lock_path(name: str) -> str:
    folder = app_root()
    os.makedirs(folder, exist_ok=True)
    return os.path.join(str(folder), f".{name}.lock")


def _try_lock(handle) -> bool:
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _unlock(handle) -> None:
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass


@contextlib.contextmanager
def held(name: str, timeout: float = 30.0):
    """Hold the lock `name` for the block. Raises LockTimeout when another
    process keeps it for longer than `timeout` seconds."""
    handle = open(_lock_path(name), "a+b")
    try:
        if os.name == "nt" and handle.seek(0, os.SEEK_END) == 0:
            handle.write(b"\0")      # Windows locks a byte that must exist
            handle.flush()
        deadline = time.monotonic() + max(float(timeout), 0.0)
        while not _try_lock(handle):
            if time.monotonic() >= deadline:
                raise LockTimeout(name)
            time.sleep(POLL_SECONDS)
        try:
            yield
        finally:
            _unlock(handle)
    finally:
        handle.close()


# Locks taken for the life of this process: the handles are kept here so
# the files stay open, and locked, until the process ends.
_LIFETIME: dict = {}


def hold_for_life(name: str) -> bool:
    """Take the lock `name` and keep it until this process ends, however
    it ends: the system releases it then. False when another process has
    it; OSError when the lock file cannot be written. For "there is one of me": a watcher that is alive holds it even
    when it is stuck and has stopped writing its heartbeat."""
    path = _lock_path(name)
    if path in _LIFETIME:
        return True
    handle = open(path, "r+b" if os.path.exists(path) else "w+b")
    if handle.seek(0, os.SEEK_END) == 0:
        handle.write(b"\0")      # the byte that is locked; the pid follows it
        handle.flush()
    if not _try_lock(handle):
        handle.close()
        return False
    # Who holds it, written after the byte that is locked: whoever must
    # end this process reads its pid from here, from the holder itself,
    # and not from a number in a database that may by now belong to
    # another program.
    # A holder nobody can name could never be ended by anyone: if the pid
    # cannot be written the lock is given back and the caller is told.
    try:
        handle.seek(1)
        handle.truncate()
        handle.write(str(os.getpid()).encode("ascii"))
        handle.flush()
    except OSError:
        _unlock(handle)
        handle.close()
        raise
    _LIFETIME[path] = handle
    return True


def holder_pid(name: str) -> int:
    """The pid of the process that holds the lock `name` for its life, or
    0 when nobody holds it or the holder did not say. Only meaningful
    while is_held(name): the file keeps the last holder's pid after it."""
    if not is_held(name):
        return 0
    try:
        with open(_lock_path(name), "rb") as f:
            f.seek(1)
            return int(f.read(32).decode("ascii", "ignore").strip() or 0)
    except (OSError, ValueError):
        return 0


def is_held(name: str) -> bool:
    """True when some process holds the lock `name` right now (this one
    included, when it took it with hold_for_life)."""
    path = _lock_path(name)
    if path in _LIFETIME:
        return True
    handle = open(path, "a+b")
    try:
        if os.name == "nt" and handle.seek(0, os.SEEK_END) == 0:
            handle.write(b"\0")
            handle.flush()
        if _try_lock(handle):
            _unlock(handle)
            return False
        return True
    finally:
        handle.close()
