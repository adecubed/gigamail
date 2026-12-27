// startup_timing.js — how long the console takes to open, one line per start.
//
// Measures the start from the creation of the process to the main window on
// screen, and says whether the backend was already running or had to be
// started. Written to <data root>/mail/logs/startup.log, next to the
// backend's console.log. Only times, the app version and the platform: no
// account, no mail. Pure functions except append(): tests/startup_timing.test.js.
'use strict';

const fs = require('fs');
const path = require('path');

const MAX_BYTES = 64 * 1024;

/** The marks of one start, in milliseconds from `origin` (the creation of
 *  the process when the runtime knows it, else the moment main.js loaded). */
function createTimer(origin, now = Date.now) {
  const start = Number.isFinite(origin) && origin > 0 ? origin : now();
  const marks = [];
  let backend = 'started';
  return {
    /** Records `name` once: a second call with the same name is ignored. */
    mark(name) {
      if (marks.some((m) => m.name === name)) return;
      marks.push({ name, ms: Math.max(0, Math.round(now() - start)) });
    },
    /** 'reused' (found running and current), 'replaced' (found outdated or
     *  hung, stopped, started again) or 'started' (none was running). */
    setBackend(mode) { backend = mode; },
    get backend() { return backend; },
    get marks() { return marks.slice(); },
  };
}

/** One line: when, which app, how the backend was found, then each mark. */
function formatLine({ at, version, platform, backend, marks }) {
  const head = [new Date(at).toISOString(), `v${version}`, platform, `backend=${backend}`];
  return head.concat(marks.map((m) => `${m.name}=${m.ms}`)).join(' ');
}

/** Where the line goes: <data root>/mail/logs/startup.log. */
function logFile(dataRoot) {
  return path.join(dataRoot, 'mail', 'logs', 'startup.log');
}

/** The text to keep when the file is over the cap: its newest half, cut at
 *  a line start. */
function trimmed(text, maxBytes = MAX_BYTES) {
  if (Buffer.byteLength(text) <= maxBytes) return text;
  const tail = text.slice(Math.floor(text.length / 2));
  const firstBreak = tail.indexOf('\n');
  return firstBreak === -1 ? tail : tail.slice(firstBreak + 1);
}

/** Appends the line. Never throws: a start is not worth failing for its
 *  own stopwatch. Returns whether the line was written. */
function append(file, line, maxBytes = MAX_BYTES) {
  try {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    let old = '';
    try { old = fs.readFileSync(file, 'utf8'); } catch (_) { /* first line */ }
    fs.writeFileSync(file, trimmed(old + line + '\n', maxBytes), { mode: 0o600 });
    return true;
  } catch (_) {
    return false;
  }
}

module.exports = { createTimer, formatLine, logFile, trimmed, append, MAX_BYTES };
