// backend_stop.js — the backend goes with the console.
// It used to stay running after the window closed, some 130 MB held for
// nothing: every console start replaces it, and what has to go on with
// the console closed is done by the watcher. The console asks it to
// finish (POST /console/stop); it is not killed, so a send in flight ends
// first. An answer that does not come is not waited for: the next start
// replaces a backend left behind, as before.
(function () {
  const TIMEOUT_MS = 1500;

  /** Whether this quit should ask the backend to stop. Not a process that
   *  never became the console (a second launch handing over its link, the
   *  start at login), not twice, and not before an update: that path ends
   *  the backend at once, the installer cannot wait. */
  function shouldAsk({ consoleReady, updateDownloaded, asked }) {
    return !!consoleReady && !updateDownloaded && !asked;
  }

  /** Ask. Resolves true when the backend said it is stopping, false on any
   *  other answer, error or silence. Never rejects. */
  function ask({ http, api, headers, timeoutMs = TIMEOUT_MS }) {
    return new Promise((resolve) => {
      let done = false;
      const finish = (ok) => { if (!done) { done = true; resolve(ok); } };
      let req;
      try {
        req = http.request(`${api}/console/stop`, {
          method: 'POST', timeout: timeoutMs,
          headers: { ...headers, 'Content-Length': 0 },
        }, (res) => {
          let data = '';
          res.on('data', (d) => { data += d; });
          res.on('end', () => {
            try { finish(res.statusCode === 200 && JSON.parse(data).stopping === true); }
            catch (_) { finish(false); }
          });
          res.on('error', () => finish(false));
        });
      } catch (_) { finish(false); return; }
      req.on('error', () => finish(false));
      req.on('timeout', () => { req.destroy(); finish(false); });
      // The socket's own timeout starts at connect: a hard limit too.
      const timer = setTimeout(() => { try { req.destroy(); } catch (_) { /* gone */ } finish(false); }, timeoutMs + 200);
      if (timer.unref) timer.unref();
      req.end();
    });
  }

  const BackendStop = { shouldAsk, ask, TIMEOUT_MS };
  if (typeof module !== 'undefined' && module.exports) module.exports = BackendStop;
})();
