// The OpenBot status line (openbot_connect.js), from GET /agent/openbot.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const O = require('../openbot_connect');

const COMMAND = '~/.gigamail/bin/gigamail-server';
const SOURCE = fs.readFileSync(path.join(__dirname, '..', 'openbot_connect.js'), 'utf-8');

test('connected shows the command to give OpenBot', () => {
  const l = O.label({ available: true, present: true, connected: true, command: COMMAND });
  assert.equal(l.cls, 'ok');
  assert.ok(l.text.endsWith(COMMAND));
});

test('not asked yet, stale, not the desktop app, unreadable', () => {
  assert.equal(O.label({ available: true, present: false, connected: false }).cls, 'warn');
  const stale = O.label({ available: true, present: true, connected: false });
  const never = O.label({ available: true, present: false, connected: false });
  assert.equal(stale.cls, 'warn');
  assert.notEqual(stale.text, never.text);
  const pip = O.label({ available: false, present: false, connected: false });
  assert.equal(pip.cls, 'warn');
  assert.notEqual(pip.text, never.text);
  assert.equal(O.label({ available: true, present: true, error: 'ValueError: x' }).cls, 'err');
  assert.equal(O.label(null).cls, 'err');
});

test('the button asks the backend to write the launcher, and shows what came back', async () => {
  const { JSDOM } = require('jsdom');
  const dom = new JSDOM('<!DOCTYPE html><body><span class="ai-card-status" id="s">…</span><button id="b">Collega</button></body>',
    { runScripts: 'outside-only', url: 'http://localhost/' });
  const calls = [];
  const answers = {
    'GET /agent/openbot': { available: true, present: false, connected: false, command: COMMAND },
    'POST /agent/openbot/connect': { available: true, present: true, connected: true, command: COMMAND },
  };
  dom.window.fetch = async (url, opts) => {
    const key = `${(opts && opts.method) || 'GET'} ${new URL(url).pathname}`;
    calls.push(key);
    return { ok: true, status: 200, json: async () => answers[key] };
  };
  vm.runInContext(SOURCE, dom.getInternalVMContext());
  const status = dom.window.document.getElementById('s');
  const button = dom.window.document.getElementById('b');

  const refresh = dom.window.OpenbotConnect.bind('s', 'b');
  await refresh();
  assert.deepEqual(calls, ['GET /agent/openbot']);
  assert.match(status.className, /warn/);
  assert.equal(button.disabled, false);

  button.click();
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(calls, ['GET /agent/openbot', 'POST /agent/openbot/connect']);
  assert.match(status.className, /\bok\b/);
  assert.ok(status.textContent.endsWith(COMMAND));
  assert.equal(button.disabled, false);
});

test('outside the desktop app the button is off', async () => {
  const { JSDOM } = require('jsdom');
  const dom = new JSDOM('<!DOCTYPE html><body><span id="s"></span><button id="b"></button></body>',
    { runScripts: 'outside-only', url: 'http://localhost/' });
  dom.window.fetch = async () => ({ ok: true, status: 200, json: async () => ({ available: false, present: false, connected: false }) });
  vm.runInContext(SOURCE, dom.getInternalVMContext());
  await dom.window.OpenbotConnect.bind('s', 'b')();
  assert.equal(dom.window.document.getElementById('b').disabled, true);
});
