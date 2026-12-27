// Unit tests for ms_login_view.js: what follows each answer to
// "I entered the code".
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { next } = require('../ms_login_view');

test('a completed sign-in is done', () => {
  assert.equal(next({ success: true }).action, 'done');
});

test('a code not entered yet keeps the same code and asks to try again', () => {
  const step = next({ success: false, reason: 'pending' });
  assert.equal(step.action, 'wait');
  assert.equal(step.key, 'ob_ms_retry');
});

test('an older backend, which gives no reason, is treated as before', () => {
  assert.equal(next({ success: false }).action, 'wait');
  assert.equal(next(null).action, 'wait');
});

for (const reason of ['expired', 'no_flow', 'failed', 'something new']) {
  test(`a code that is gone (${reason}) gets a new one`, () => {
    const step = next({ success: false, reason });
    assert.equal(step.action, 'restart');
    assert.equal(step.key, 'ms_login_new_code');
  });
}

test('the page loads the module before the scripts that use it', () => {
  const html = fs.readFileSync(path.join(__dirname, '..', 'index_v2.html'), 'utf-8');
  const at = (name) => html.indexOf(`<script src="${name}"`);
  assert.ok(at('ms_login_view.js') > 0, 'ms_login_view.js is not loaded by the page');
  assert.ok(at('ms_login_view.js') < at('renderer.js'));
  assert.ok(at('ms_login_view.js') < at('renderer_onboarding.js'));
});

test('both sign-in screens go through it and block a second click', () => {
  for (const file of ['renderer.js', 'renderer_onboarding.js']) {
    const src = fs.readFileSync(path.join(__dirname, '..', file), 'utf-8');
    assert.match(src, /MsLoginView\.next\(/, file);
    assert.match(src, /\.disabled = true/, file);
  }
});

test('the new message exists in every language', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'i18n.js'), 'utf-8');
  assert.equal(src.split('ms_login_new_code:').length - 1, 3);
});

test('the id that came with the code goes back with "I entered the code"', () => {
  const preload = fs.readFileSync(path.join(__dirname, '..', 'preload.js'), 'utf-8');
  assert.match(preload, /completeLogin:\s*\(flowId\)[^\n]*flow_id=\$\{encodeURIComponent\(flowId\)\}/);
  for (const file of ['renderer.js', 'renderer_onboarding.js']) {
    const src = fs.readFileSync(path.join(__dirname, '..', file), 'utf-8');
    assert.match(src, /= data\.flow_id \|\| null/, file);
    assert.match(src, /api\.completeLogin\((msLoginFlowId|msFlowId)\)/, file);
  }
});

test('"here is a new code" is said only when a new code was shown', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'renderer.js'), 'utf-8');
  assert.match(main, /if \(await showMsLoginCode\(\)\) showToast\(T\(step\.key/);
  const ob = fs.readFileSync(path.join(__dirname, '..', 'renderer_onboarding.js'), 'utf-8');
  assert.match(ob, /step\.action !== 'restart' \|\| await msStart\(\)/);
  // and a start that failed goes back to the first step, hiding the old code
  assert.match(main, /setHidden\('loginStep1', false\); setHidden\('loginStep2', true\);\s*showToast/);
  assert.match(ob, /setHidden\('obMsStep1', false\); setHidden\('obMsStep2', true\);\s*setStatus/);
});
