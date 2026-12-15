// The site's Windows buttons download the .exe again. The Microsoft Store
// did not bring more Windows installs than the direct download, and each
// click to it was a step more; it stays as the second choice, for when
// Windows blocks the .exe ("Windows protected your PC").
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

test('every big Windows button downloads the .exe', () => {
  const pages = fs.readdirSync(DOCS).filter((f) => f.endsWith('.html'));
  let buttons = 0;
  for (const name of pages) {
    for (const a of doc(name).querySelectorAll('a.btn.os-win')) {
      assert.equal(a.getAttribute('href'), EXE, name);
      buttons += 1;
    }
  }
  assert.ok(buttons >= 1, String(buttons));
});

test('no page picks the Store for a Windows visitor', () => {
  for (const name of fs.readdirSync(DOCS).filter((f) => f.endsWith('.html'))) {
    const src = fs.readFileSync(path.join(DOCS, name), 'utf8');
    assert.ok(!src.includes(`windows: {href: '${STORE}'`), name);
  }
});

test('the homes list the .exe first and the Store after it, with the SmartScreen note', () => {
  for (const name of ['index.html', 'it.html', 'zh.html']) {
    const d = doc(name);
    const links = [...d.querySelectorAll('#download a')].map((a) => a.getAttribute('href'));
    assert.equal(links[0], EXE, name);
    assert.equal(links[1], STORE, name);
    assert.ok([...d.querySelectorAll('#download p')].some((p) => p.innerHTML.includes(STORE)), name);
  }
});

test('the install pages offer the .exe first, the Store second, and say what to do if Windows warns', () => {
  for (const name of ['install.html', 'install-it.html', 'install-zh.html']) {
    const d = doc(name);
    const links = [...d.querySelectorAll('#step-get .dl a')].map((a) => a.getAttribute('href'));
    assert.equal(links[0], EXE, name);
    assert.equal(links[1], STORE, name);
    assert.equal(d.querySelector('#step-get .dl a[data-platform="win"]').getAttribute('href'), EXE, name);
    assert.equal(d.querySelector('#step-get .dl a[data-platform="win-store"]').getAttribute('href'), STORE, name);
    assert.ok(d.querySelector('#step-get p.muted:last-of-type, #step-get p.muted').parentElement.innerHTML.includes(STORE), name);
  }
});
