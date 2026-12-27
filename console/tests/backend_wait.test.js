// Unit tests for backend_wait.js: the window opens when the backend is up,
// not when the last slow "no" has come back.
const test = require('node:test');
const assert = require('node:assert/strict');
const { waitForBackend, POLL_MS } = require('../backend_wait');

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

test('the console asks ten times a second', () => {
  assert.equal(POLL_MS, 100);
});

test('a backend that is already up is found at the first question', async () => {
  let asked = 0;
  const ok = await waitForBackend(async () => { asked += 1; return true; }, { pollMs: 5 });
  assert.equal(ok, true);
  assert.equal(asked, 1);
});

test('a slow "no" does not delay the "yes" that comes after it', async () => {
  // The backend comes up after 60 ms; every "no" takes 300 ms to come back,
  // as a request that runs into its timeout does.
  const start = Date.now();
  const up = () => Date.now() - start >= 60;
  const probe = async () => { if (up()) return true; await sleep(300); return false; };
  const ok = await waitForBackend(probe, { pollMs: 10 });
  const took = Date.now() - start;
  assert.equal(ok, true);
  assert.ok(took < 200, `found after ${took} ms: it waited for a slow "no"`);
});

test('a probe that throws or rejects counts as a "no" and the wait goes on', async () => {
  let asked = 0;
  const probe = () => { asked += 1; if (asked < 3) throw new Error('refused'); return Promise.resolve(true); };
  assert.equal(await waitForBackend(probe, { pollMs: 5 }), true);
  assert.equal(asked, 3);
});

test('only true is a yes: a truthy answer is not', async () => {
  const ok = await waitForBackend(async () => 'ok', { pollMs: 5, maxMs: 40 });
  assert.equal(ok, false);
});

test('it gives up after maxMs and says so', async () => {
  const start = Date.now();
  const ok = await waitForBackend(async () => false, { pollMs: 5, maxMs: 50 });
  const took = Date.now() - start;
  assert.equal(ok, false);
  assert.ok(took >= 45 && took < 150, `gave up after ${took} ms`);
});

test('a yes that comes back after the limit is too late', async () => {
  const start = Date.now();
  const probe = async () => { await sleep(120); return true; };
  const ok = await waitForBackend(probe, { pollMs: 10, maxMs: 50 });
  const took = Date.now() - start;
  assert.equal(ok, false);
  assert.ok(took < 110, `answered after ${took} ms: it waited for the late yes`);
});

test('the limit does not wait for the next question', async () => {
  const start = Date.now();
  const ok = await waitForBackend(async () => false, { pollMs: 500, maxMs: 40 });
  const took = Date.now() - start;
  assert.equal(ok, false);
  assert.ok(took < 200, `gave up after ${took} ms`);
});

test('nothing is asked once the answer is in', async () => {
  let asked = 0;
  await waitForBackend(async () => { asked += 1; return true; }, { pollMs: 5 });
  const after = asked;
  await sleep(40);
  assert.equal(asked, after);
});
