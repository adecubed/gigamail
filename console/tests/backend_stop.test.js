// The backend goes with the console (backend_stop.js).
const test = require('node:test');
const assert = require('node:assert');
const http = require('node:http');
const BackendStop = require('../backend_stop');

function serve(handler) {
  return new Promise((resolve) => {
    const server = http.createServer(handler);
    server.listen(0, '127.0.0.1', () => resolve({ server, api: `http://127.0.0.1:${server.address().port}` }));
  });
}

test('a console that is closing asks, once', () => {
  assert.equal(BackendStop.shouldAsk({ consoleReady: true, updateDownloaded: false, asked: false }), true);
  assert.equal(BackendStop.shouldAsk({ consoleReady: true, updateDownloaded: false, asked: true }), false);
});

test('a process that never became the console does not ask', () => {
  // a second launch handing over its link, or the start at login
  assert.equal(BackendStop.shouldAsk({ consoleReady: false, updateDownloaded: false, asked: false }), false);
});

test('before an update the backend is ended at once, not asked', () => {
  assert.equal(BackendStop.shouldAsk({ consoleReady: true, updateDownloaded: true, asked: false }), false);
});

test('the request carries the console token and the click secret', async () => {
  let seen = null;
  const { server, api } = await serve((req, res) => {
    seen = { method: req.method, url: req.url, token: req.headers['x-ade-token'], human: req.headers['x-ade-human'] };
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ stopping: true }));
  });
  const ok = await BackendStop.ask({ http, api, headers: { 'X-ADE-Token': 't', 'X-ADE-Human': 'h' } });
  server.close();
  assert.equal(ok, true);
  assert.deepEqual(seen, { method: 'POST', url: '/console/stop', token: 't', human: 'h' });
});

test('a refusal is not a stop', async () => {
  const { server, api } = await serve((req, res) => { res.writeHead(403); res.end('{"detail":"only from the console"}'); });
  assert.equal(await BackendStop.ask({ http, api, headers: {} }), false);
  server.close();
});

test('a backend that is not there does not hold the quit', async () => {
  const { server, api } = await serve(() => {});
  await new Promise((r) => server.close(r));
  assert.equal(await BackendStop.ask({ http, api, headers: {} }), false);
});

test('a backend that does not answer is not waited for', async () => {
  const { server, api } = await serve(() => { /* never answers */ });
  const started = Date.now();
  assert.equal(await BackendStop.ask({ http, api, headers: {}, timeoutMs: 150 }), false);
  assert.ok(Date.now() - started < 2000);
  server.closeAllConnections?.();
  server.close();
});
