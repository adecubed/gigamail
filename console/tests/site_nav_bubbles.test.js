// Comic bubbles on the home's section menu (docs/nav-bubbles.js): hovering
// an entry shows the summary line its section already carries.
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const { JSDOM } = require('jsdom');

const MODULE = 'file://' + path.join(__dirname, '..', '..', 'docs', 'nav-bubbles.js');
const HTML = `<!doctype html><html><body>
<nav class="sections"><a href="#approval">Approval</a><a href="#empty">Empty</a><a href="/faq.html">FAQ</a></nav>
<div id="approval"><div class="band"><p class="lbl">Approval</p><p class="h">Every email
  waits for your yes.</p></div></div>
<div id="empty"><div class="band"></div></div></body></html>`;

function page(canHover = true) {
  const dom = new JSDOM(HTML, { url: 'https://gigamail.ai/' });
  dom.window.matchMedia = () => ({ matches: canHover });
  return dom.window;
}

test('hovering an entry shows its section summary; leaving hides it', async () => {
  const { install } = await import(MODULE);
  const win = page();
  const doc = win.document;
  assert.equal(install(doc, win), true);
  const a = doc.querySelector('a[href="#approval"]');
  a.dispatchEvent(new win.MouseEvent('mouseenter'));
  const bubble = doc.querySelector('.nav-bubble');
  assert.equal(bubble.hidden, false);
  assert.equal(bubble.textContent, 'Every email waits for your yes.');
  assert.equal(a.getAttribute('aria-describedby'), bubble.id);
  a.dispatchEvent(new win.MouseEvent('mouseleave'));
  assert.equal(bubble.hidden, true);
});

test('no summary, no bubble; links off the page get none', async () => {
  const { install, summaryFor } = await import(MODULE);
  const win = page();
  const doc = win.document;
  install(doc, win);
  doc.querySelector('a[href="#empty"]').dispatchEvent(new win.MouseEvent('mouseenter'));
  assert.equal(doc.querySelector('.nav-bubble').hidden, true);
  assert.equal(summaryFor(doc, '/faq.html'), '');
  assert.equal(summaryFor(doc, '#'), '');
});

test('focus shows it too, Escape hides it', async () => {
  const { install } = await import(MODULE);
  const win = page();
  const doc = win.document;
  install(doc, win);
  doc.querySelector('a[href="#approval"]').dispatchEvent(new win.FocusEvent('focus'));
  assert.equal(doc.querySelector('.nav-bubble').hidden, false);
  doc.dispatchEvent(new win.KeyboardEvent('keydown', { key: 'Escape' }));
  assert.equal(doc.querySelector('.nav-bubble').hidden, true);
});

test('devices that cannot hover get nothing', async () => {
  const { install } = await import(MODULE);
  const win = page(false);
  assert.equal(install(win.document, win), false);
  assert.equal(win.document.querySelector('.nav-bubble'), null);
});
