// The console waits for the backend before opening its window: until then
// there was nothing on screen, not even a taskbar button.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');

const ROOT = path.join(__dirname, '..');
const src = fs.readFileSync(path.join(ROOT, 'main.js'), 'utf8');

test('a startup window is scheduled before the wait for the backend', () => {
  const ready = src.slice(src.indexOf('app.whenReady().then(async'));
  const schedule = ready.indexOf('setTimeout(showSplash, SPLASH_DELAY_MS)');
  assert.ok(schedule > 0, 'splash scheduled');
  assert.ok(schedule < ready.indexOf('await backendChosen'), 'before the backend is awaited');
  // not when a notification button opens only the request's window
  assert.match(ready, /else if \(!opensOnlyARequest\) setTimeout\(showSplash/);
});

test('the startup window goes once the console is on screen, never before it', () => {
  const ensure = src.slice(src.indexOf('function ensureMainWindow'), src.indexOf('function handleOpenUrl'));
  assert.ok(ensure.indexOf('createWindow();') < ensure.indexOf("once('ready-to-show', closeSplash)"));
  assert.match(ensure, /did-finish-load', closeSplash/);
  assert.match(src, /handleOpenUrl\(url\); closeSplash\(\);/);
  // a backend that answers at once opens the console with no splash at all
  assert.match(src, /function showSplash\(\) \{\s*if \(consoleReady \|\|/);
});

test('the startup window speaks the system language and has no Node access', () => {
  const html = fs.readFileSync(path.join(ROOT, 'splash.html'), 'utf8');
  assert.match(html, /<script src="splash\.js"><\/script>/);
  const js = fs.readFileSync(path.join(ROOT, 'splash.js'), 'utf8');
  for (const l of ['it', 'en', 'zh']) assert.match(js, new RegExp(`${l}: \\{ msg:`));
  const show = src.slice(src.indexOf('function showSplash'), src.indexOf('function closeSplash'));
  assert.match(show, /nodeIntegration: false/);
  assert.match(show, /const query = \{ lang: splashLang\(\) \}/);
});
