// watcher_lock.js — who the running watcher is, read from its lock file.
//
// A watcher holds <app folder>/.watcher-alive.lock for the life of its
// process and writes its pid in it, after the first byte (the one that is
// locked): src/gigamail/core/process_lock.py. The console needs it in one
// place: on Windows, before an update is installed. A watcher started at
// login is nobody's child, so ending the backend's process tree does not
// end it, and the installer cannot replace a python.exe that is running.
//
// The file keeps the last holder's pid after that watcher is gone, and
// the system may have given the number to another program: the pid is
// used only when that process's command line is the watcher's. Pure:
// tests/watcher_lock.test.js.
'use strict';

const path = require('path');

const LOCK_FILE = '.watcher-alive.lock';

/** The pid written in the lock file, or 0 (no file, nothing readable). */
function pidInLock(fs, appRoot) {
  let fd = null;
  try {
    // From the second byte on: the first one is the byte the watcher has
    // locked, and on Windows a read that touches it is refused.
    fd = fs.openSync(path.join(appRoot, LOCK_FILE), 'r');
    const buf = Buffer.alloc(32);
    const n = fs.readSync(fd, buf, 0, buf.length, 1);
    const pid = parseInt(buf.subarray(0, n).toString('ascii').trim(), 10);
    return Number.isInteger(pid) && pid > 0 ? pid : 0;
  } catch (_) {
    return 0;
  } finally {
    if (fd !== null) { try { fs.closeSync(fd); } catch (_) { /* nothing to do */ } }
  }
}

/** True when a command line is `... -m gigamail.cli watch ...`. */
function isWatcherCommandLine(line) {
  const words = String(line || '').trim().split(/\s+/);
  const at = words.indexOf('gigamail.cli');
  return at >= 0 && words.slice(at + 1).includes('watch');
}

/** The pid of the watcher to end, or 0: the one in the lock file, when
 *  commandLineOf(pid) says that process is a watcher. */
function watcherPid({ fs, appRoot, commandLineOf, ownPid }) {
  const pid = pidInLock(fs, appRoot);
  if (!pid || pid === ownPid) return 0;
  return isWatcherCommandLine(commandLineOf(pid)) ? pid : 0;
}

module.exports = { LOCK_FILE, pidInLock, isWatcherCommandLine, watcherPid };
