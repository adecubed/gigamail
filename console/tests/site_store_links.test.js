// The site's Windows buttons open the Microsoft Store listing; the install
// pages list the Store first and keep the direct .exe under it.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const { JSDOM } = require('jsdom');

const DOCS = path.join(__dirname, '..', '..', 'docs');
const STORE = 'https://apps.microsoft.com/detail/XPDN41V0QGGZ9R';
const EXE = 'https://github.com/adecubed/gigamail/releases/latest/download/GigaMail-Setup.exe';

function doc(name) {
  return new JSDOM(fs.readFileSync(path.join(DOCS, name), 'utf8')).window.document;
}

test('every big Windows button opens the Store listing', () => {
  const pages = fs.readdirSync(DOCS).filter((f) => f.endsWith('.html'));
  let buttons = 0;
  for (const name of pages) {
    for (const a of doc(name).querySelectorAll('a.btn.os-win')) {
      assert.equal(a.getAttribute('href'), STORE, name);
      buttons += 1;
    }
  }
  assert.ok(buttons >= 11, String(buttons));
});

test('the home lists the Store first among its downloads', () => {
  // The home has its own markup: no .btn.os-win, a grid of download tiles.
  const links = [...doc('index.html').querySelectorAll('#download a')].map((a) => a.getAttribute('href'));
  assert.equal(links[0], STORE);
  assert.equal(links[1], EXE);
});

test('the install pages offer the Store first and the .exe after it', () => {
  for (const name of ['install.html', 'install-it.html', 'install-zh.html']) {
    const links = [...doc(name).querySelectorAll('#step-get .dl a')].map((a) => a.getAttribute('href'));
    assert.equal(links[0], STORE, name);
    assert.equal(links[1], EXE, name);
    assert.equal(doc(name).querySelectorAll('#step-get .dl a[data-platform="win"]').length, 1, name);
  }
});
