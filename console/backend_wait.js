// backend_wait.js — waiting for the backend to answer, without making the
// window wait longer than the backend takes.
//
// The console asks "are you up?" every POLL_MS and opens the window at the
// first yes. The questions overlap on purpose: a "no" can be slow to come
// back (each request may run up to its one-second timeout), and with one
// question at a time (ask, wait for the no, sleep, ask again) the window
// opened that much after the backend was ready. Pure: tests/backend_wait.test.js.
'use strict';

const POLL_MS = 100;

/** Resolves true at the first probe that says yes, false once maxMs have
 *  passed without one (a yes that arrives later does not count). probe() returns a promise of a boolean and may be
 *  slow or reject: its answer is used when it comes, it holds nothing up. */
function waitForBackend(probe, { maxMs = 20000, pollMs = POLL_MS } = {}) {
  return new Promise((resolve) => {
    let done = false;
    let poll = null;
    let deadline = null;
    const finish = (ok) => {
      if (done) return;
      done = true;
      clearInterval(poll);
      clearTimeout(deadline);
      resolve(ok);
    };
    const ask = () => {
      if (done) return;
      Promise.resolve().then(probe).then((up) => { if (up === true) finish(true); }, () => {});
    };
    // The limit has its own timer: it does not wait for the next question,
    // and a yes that comes back after it is too late.
    deadline = setTimeout(() => finish(false), maxMs);
    poll = setInterval(ask, pollMs);
    ask();
  });
}

module.exports = { waitForBackend, POLL_MS };
