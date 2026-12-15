// The top bar's Menu button on the website (docs/menu.js): on narrow
// screens it opens the section links under the bar, and closes them on a
// link, on Escape or on a click elsewhere.
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const { JSDOM } = require('jsdom');

const MODULE = 'file://' + path.join(__dirname, '..', '..', 'docs', 'menu.js');

function page(lang = 'en') {
  const dom = new JSDOM(`<!doctype html><html lang="${lang}"><body>`
    + '<header class="topbar"><div class="wrap"><a class="brand" href="/">GigaMail</a>'
    + '<nav class="topnav"><a href="./features.html">Features</a><a href="#faq">FAQ</a></nav>'
    + '<a class="btn btn-ghost" href="https://github.com/">GitHub</a><a class="btn btn-primary" href="#install">Download</a></div></header>'
    + '<main><p id="out">text</p></main></body></html>');
  return dom.window.document;
}

async function load() {
  return import(MODULE);
}

test('labels follow the page language', async () => {
  const { labelFor } = await load();
  assert.deepEqual(['en', 'it', 'zh-Hans', 'fr', ''].map(labelFor), ['Menu', 'Menu', '菜单', 'Menu', 'Menu']);
});

test('the button sits just before Download and opens and closes the links', async () => {
  const { addMenu } = await load();
  const doc = page('zh-Hans');
  const btn = addMenu(doc);
  const bar = doc.querySelector('.topbar');
  assert.equal(doc.querySelector('.btn-primary').previousElementSibling, btn);
  assert.equal(btn.textContent, '菜单');
  assert.equal(btn.getAttribute('aria-controls'), doc.querySelector('.topnav').id);
  btn.click();
  assert.ok(bar.classList.contains('menu-open'));
  assert.equal(btn.getAttribute('aria-expanded'), 'true');
  doc.querySelector('.topnav a').click();
  assert.ok(!bar.classList.contains('menu-open'));
  btn.click();
  doc.dispatchEvent(new doc.defaultView.KeyboardEvent('keydown', { key: 'Escape' }));
  assert.ok(!bar.classList.contains('menu-open'));
  btn.click();
  doc.getElementById('out').click();
  assert.equal(btn.getAttribute('aria-expanded'), 'false');
});

test('added once, and not on a page without section links', async () => {
  const { addMenu } = await load();
  const doc = page();
  assert.ok(addMenu(doc));
  assert.equal(addMenu(doc), null);
  assert.equal(doc.querySelectorAll('.menu-btn').length, 1);
  const bare = new JSDOM('<!doctype html><html><body><header class="topbar"></header></body></html>').window.document;
  assert.equal(addMenu(bare), null);
});

// The bar's Download button: straight to the visitor's installer on a
// computer, to the page's download section anywhere else.
const UA = {
  win: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36',
  mac: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15',
  linux: 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36',
  android: 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36',
  iphone: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148',
};

test('Download picks the installer for the visitor\'s computer', async () => {
  const { installerFor } = await load();
  assert.equal(installerFor({ userAgent: UA.win }), 'https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-Setup.exe');
  assert.equal(installerFor({ userAgent: UA.mac, maxTouchPoints: 0 }),
    'https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-arm64.dmg');
  assert.equal(installerFor({ userAgent: UA.linux }),
    'https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-amd64.deb');
  // phones, an iPad that says Macintosh, and unknown systems: no installer
  assert.equal(installerFor({ userAgent: UA.android }), '');
  assert.equal(installerFor({ userAgent: UA.iphone }), '');
  assert.equal(installerFor({ userAgent: UA.mac, maxTouchPoints: 5 }), '');
  assert.equal(installerFor({ userAgent: 'curl/8.0' }), '');
});

test('the bar\'s Download link is rewritten on a computer and left alone on a phone', async () => {
  const { pointDownload } = await load();
  const desk = page();
  pointDownload(desk, { userAgent: UA.win });
  assert.equal(desk.querySelector('.topbar .btn-primary').getAttribute('href'), 'https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-Setup.exe');
  const phone = page();
  assert.equal(pointDownload(phone, { userAgent: UA.android }), null);
  assert.equal(phone.querySelector('.topbar .btn-primary').getAttribute('href'), '#install');
});
