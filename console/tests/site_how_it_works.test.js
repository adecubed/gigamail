// "See how it works" on the home (docs/how-it-works.js): the link opens the
// diagram full size in a dialog.
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const { JSDOM } = require('jsdom');

const MODULE = 'file://' + path.join(__dirname, '..', '..', 'docs', 'how-it-works.js');

function page(lang = 'en', modal = true) {
  const dom = new JSDOM(`<!doctype html><html lang="${lang}"><body>
    <p><a href="/shots/how-it-works.webp" data-how>See how it works</a></p></body></html>`,
    { url: 'https://gigamail.ai/' });
  const win = dom.window;
  if (modal) {
    win.HTMLDialogElement.prototype.showModal = function () { this.open = true; };
    win.HTMLDialogElement.prototype.close = function () { this.open = false; };
  }
  return win;
}

test('the panel opens the diagram in a dialog', async () => {
  const { install, WIDE } = await import(MODULE);
  const win = page();
  const doc = win.document;
  assert.equal(install(doc), true);
  const ev = new win.MouseEvent('click', { bubbles: true, cancelable: true });
  doc.querySelector('a[data-how]').dispatchEvent(ev);
  assert.equal(ev.defaultPrevented, true);
  const dlg = doc.querySelector('dialog.how');
  assert.equal(dlg.open, true);
  assert.equal(dlg.querySelector('img').getAttribute('src'), WIDE);
  assert.match(dlg.querySelector('img').alt, /waits for your OK/);
  dlg.querySelector('.how-x').click();
  assert.equal(dlg.open, false);
});

test('the close button speaks the page language', async () => {
  const { install } = await import(MODULE);
  const win = page('it');
  install(win.document);
  win.document.querySelector('a[data-how]').click();
  assert.equal(win.document.querySelector('.how-x').getAttribute('aria-label'), 'Chiudi');
});

test('without dialog support the link just opens the image', async () => {
  const { install } = await import(MODULE);
  const win = page('en', false);
  win.HTMLDialogElement.prototype.showModal = undefined;
  install(win.document);
  const ev = new win.MouseEvent('click', { bubbles: true, cancelable: true });
  win.document.querySelector('a[data-how]').dispatchEvent(ev);
  assert.equal(ev.defaultPrevented, false);
});

test('a page without the link is left alone', async () => {
  const { install } = await import(MODULE);
  const dom = new JSDOM('<!doctype html><body></body>');
  assert.equal(install(dom.window.document), false);
});

test('a video panel opens the video with controls and pauses it on close', async () => {
  const { install } = await import(MODULE);
  const dom = new JSDOM(`<!doctype html><html lang="en"><body>
    <a href="/shots/how-it-works.mp4" data-how data-how-video="/shots/how-it-works.mp4"><video muted loop></video></a></body></html>`,
    { url: 'https://gigamail.ai/' });
  const win = dom.window;
  win.HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  win.HTMLDialogElement.prototype.close = function () { this.open = false; this.dispatchEvent(new win.Event('close')); };
  const calls = [];
  win.HTMLMediaElement.prototype.play = function () { calls.push(['play', this.muted]); return Promise.resolve(); };
  win.HTMLMediaElement.prototype.pause = function () { calls.push(['pause']); };
  const doc = win.document;
  install(doc);
  const ev = new win.MouseEvent('click', { bubbles: true, cancelable: true });
  doc.querySelector('a[data-how]').dispatchEvent(ev);
  assert.equal(ev.defaultPrevented, true);
  const dlg = doc.querySelector('dialog.how');
  assert.equal(dlg.open, true);
  assert.equal(dlg.querySelector('img'), null);
  const v = dlg.querySelector('video');
  assert.equal(v.getAttribute('src'), '/shots/how-it-works.mp4');
  assert.equal(v.controls, true);
  assert.equal(v.muted, false);
  assert.deepEqual(calls.slice(0, 2), [['pause'], ['play', false]]);
  dlg.querySelector('.how-x').click();
  assert.equal(dlg.open, false);
  assert.ok(calls.length >= 4);
});
