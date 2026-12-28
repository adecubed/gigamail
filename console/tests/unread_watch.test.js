// When the console announces new mail (unread_watch.js).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { readCount, step } = require('../unread_watch');

test('the first poll only remembers the count', () => {
  assert.deepEqual(step(undefined, { count: 12 }), { count: 12, fresh: 0 });
});

test('a higher count announces the difference', () => {
  assert.deepEqual(step(12, { count: 15 }), { count: 15, fresh: 3 });
});

test('a lower or equal count announces nothing', () => {
  assert.deepEqual(step(12, { count: 12 }), { count: 12, fresh: 0 });
  assert.deepEqual(step(12, { count: 4 }), { count: 4, fresh: 0 });
});

test('an answer with no count is not zero unread', () => {
  // what the backend sends when the mail server does not answer
  for (const bad of [{ detail: 'Mail server unreachable' }, null, undefined, 'x', { count: null }, { count: '7' }, { count: -1 }, { count: NaN }]) {
    assert.equal(readCount(bad), null);
    assert.deepEqual(step(12, bad), { count: 12, fresh: 0 });
  }
});

test('after a failed poll the mail already there is not announced again', () => {
  let state = step(undefined, { count: 30 });
  state = step(state.count, { detail: 'Mail server unreachable' });
  state = step(state.count, { count: 30 });
  assert.equal(state.fresh, 0);
  state = step(state.count, { count: 31 });
  assert.equal(state.fresh, 1);
});

test('a real zero is remembered: the next mail is announced', () => {
  let state = step(5, { count: 0 });
  assert.deepEqual(state, { count: 0, fresh: 0 });
  assert.equal(step(state.count, { count: 2 }).fresh, 2);
});

test('the console polls through it', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf8');
  assert.match(main, /require\('\.\/unread_watch'\)/);
  assert.match(main, /unreadWatch\.step\(lastUnreadCounts\[aid\], data\)/);
  assert.doesNotMatch(main, /data\?\.count \?\? 0/);
});
