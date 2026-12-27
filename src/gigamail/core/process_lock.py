"""A lock between processes, for the few decisions two GigaMail processes
must not take at the same time.

The console's backend, the watcher, the MCP server and the one-shot run at
login are separate processes on the same data folder. A threading lock
means nothing between them: the backend and the login start both saw "no
watcher running" in the same second, and each started one.

The lock is a file in the data folder, locked with the operating system's
own call (released by the system if the process dies, so a crash never
leaves it taken). Hold it for the decision only, never across slow work.
"""
import contextlib
import os
import time

from .data_paths import data_root

POLL_SECONDS = 0.05


class LockTimeout(Exception):
    """The lock stayed with another process for the whole wait."""


def _lock_path(name: str) -> str:
    folder = data_root()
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
