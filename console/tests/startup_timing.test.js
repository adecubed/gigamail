// Unit tests for startup_timing.js: the marks of one start, the line they
// become, and the log file that keeps them.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { createTimer, formatLine, logFile, trimmed, append } = require('../startup_timing');

function clock(times) {
  let i = 0;
  return () => times[Math.min(i++, times.length - 1)];
}

test('marks are milliseconds from the creation of the process', () => {
  const t = createTimer(1000, clock([1400, 2650]));
  t.mark('app_ready');
  t.mark('backend_ready');
  assert.deepEqual(t.marks, [{ name: 'app_ready', ms: 400 }, { name: 'backend_ready', ms: 1650 }]);
});

test('without a creation time the timer starts when it is created', () => {
  const t = createTimer(null, clock([5000, 5300]));
  t.mark('app_ready');
  assert.deepEqual(t.marks, [{ name: 'app_ready', ms: 300 }]);
});

test('a mark is recorded once: the second window does not move it', () => {
  const t = createTimer(0, clock([100, 150, 900]));
  t.mark('window_painted');
  t.mark('window_painted');
  assert.deepEqual(t.marks, [{ name: 'window_painted', ms: 50 }]);
});

test('a clock that went back does not give a negative time', () => {
  const t = createTimer(2000, clock([1500]));
  t.mark('app_ready');
  assert.equal(t.marks[0].ms, 0);
});

test('the backend is "started" until the console says it found one', () => {
  const t = createTimer(1, clock([1]));
  assert.equal(t.backend, 'started');
  t.setBackend('reused');
  assert.equal(t.backend, 'reused');
});

test('the line says when, which app, how the backend was found, then the marks', () => {
  const line = formatLine({
    at: Date.UTC(2026, 0, 2, 3, 4, 5), version: '1.2.3', platform: 'linux', backend: 'reused',
    marks: [{ name: 'app_ready', ms: 400 }, { name: 'window_painted', ms: 1210 }],
  });
  assert.equal(line, '2026-01-02T03:04:05.000Z v1.2.3 linux backend=reused app_ready=400 window_painted=1210');
});

test('the log sits next to the backend log', () => {
  assert.equal(logFile(path.join('data', 'root')), path.join('data', 'root', 'mail', 'logs', 'startup.log'));
});

test('a file under the cap is kept whole', () => {
  assert.equal(trimmed('one\ntwo\n', 100), 'one\ntwo\n');
});

test('a file over the cap keeps its newest lines, whole', () => {
  const text = 'first line\nsecond line\nthird line\nfourth line\n';
  const kept = trimmed(text, 20);
  assert.ok(kept.endsWith('fourth line\n'));
  assert.ok(!kept.includes('first line'));
  assert.ok(/^(second|third|fourth) line\n/.test(kept), `starts at a line start: ${JSON.stringify(kept)}`);
});

test('append creates the folder and adds one line per start', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'gm-startup-'));
  try {
    const file = logFile(dir);
    assert.equal(append(file, 'start one'), true);
    assert.equal(append(file, 'start two'), true);
    assert.equal(fs.readFileSync(file, 'utf8'), 'start one\nstart two\n');
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test('append never throws: a folder that cannot be made is reported, not raised', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'gm-startup-'));
  try {
    const blocker = path.join(dir, 'mail');
    fs.writeFileSync(blocker, 'a file where the folder should be');
    assert.equal(append(logFile(dir), 'start'), false);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});
