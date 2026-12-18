// What is new, shown once at the first start after an update (whats_new.js).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { JSDOM } = require('jsdom');

const SRC = fs.readFileSync(path.join(__dirname, '..', 'whats_new.js'), 'utf8');
const PKG = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'package.json'), 'utf8'));

function page({ lang = 'it', seen = null } = {}) {
  const dom = new JSDOM('<!DOCTYPE html><body></body>', { runScripts: 'outside-only', url: 'http://localhost/' });
  const w = dom.window;
  w.localStorage.setItem('ade_lang', lang);
  if (seen) w.localStorage.setItem('gm-whats-new-seen', seen);
  const opened = [];
  w.electronAPI = { openExternal: (url) => { opened.push(url); } };
  vm.runInContext(SRC, dom.getInternalVMContext());
  const wn = w.GMWhatsNew;
  wn.NOTES['9.9.9'] = {
    it: ['Prima novità.', 'Seconda novità.'],
    en: ['First thing.', 'Second thing.'],
  };
  return { w, d: w.document, wn, opened };
}
const numbers = (v) => String(v).split('.').map(Number);
const newer = (a, b) => {
  const [x, y] = [numbers(a), numbers(b)];
  for (let i = 0; i < 3; i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0);
  return true;
};

test('after an update the notes of the new version are shown, once', async () => {
  const { w, d, wn } = page({ seen: '9.9.8' });
  const what = await wn.start({ getVersion: async () => '9.9.9', getAccounts: async () => [{ id: 1 }] });
  assert.equal(what, 'show');
  assert.equal(d.getElementById('whatsNewTitle').textContent, 'Novità in GigaMail 9.9.9');
  assert.deepEqual([...d.querySelectorAll('.wn-list li')].map((li) => li.textContent),
    ['Prima novità.', 'Seconda novità.']);
  assert.equal(w.localStorage.getItem('gm-whats-new-seen'), '9.9.9');

  wn.close();
  assert.equal(d.getElementById('whatsNewOverlay'), null);
  assert.equal(await wn.start({ getVersion: async () => '9.9.9', getAccounts: async () => [{ id: 1 }] }), 'none');
  assert.equal(d.getElementById('whatsNewOverlay'), null, 'the next start shows nothing');
});

test('a first install shows nothing and is not asked again after the first account', async () => {
  const { w, d, wn } = page();
  assert.equal(await wn.start({ getVersion: async () => '9.9.9', getAccounts: async () => [] }), 'mark');
  assert.equal(d.getElementById('whatsNewOverlay'), null);
  assert.equal(w.localStorage.getItem('gm-whats-new-seen'), '9.9.9');
  assert.equal(await wn.start({ getVersion: async () => '9.9.9', getAccounts: async () => [{ id: 1 }] }), 'none');
});

test('someone who updates from a version older than this window sees it', async () => {
  const { d, wn } = page();   // never marked, but already using GigaMail
  assert.equal(await wn.start({ getVersion: async () => '9.9.9', getAccounts: async () => [{ id: 1 }] }), 'show');
  assert.ok(d.getElementById('whatsNewOverlay'));
});

test('a version with no notes shows nothing, and is marked so the next one compares to it', async () => {
  const { w, d, wn } = page({ seen: '9.9.9' });
  assert.equal(await wn.start({ getVersion: async () => '9.9.10', getAccounts: async () => [{ id: 1 }] }), 'mark');
  assert.equal(d.getElementById('whatsNewOverlay'), null);
  assert.equal(w.localStorage.getItem('gm-whats-new-seen'), '9.9.10');
});

test('a backend not ready, or no version, leaves it for the next start', async () => {
  const { w, wn } = page({ seen: '9.9.8' });
  const down = async () => { throw new Error('backend starting'); };
  assert.equal(await wn.start({ getVersion: async () => '9.9.9', getAccounts: down }), 'none');
  assert.equal(await wn.start({ getVersion: down, getAccounts: async () => [{ id: 1 }] }), 'none');
  assert.equal(await wn.start({ getVersion: async () => '', getAccounts: async () => [{ id: 1 }] }), 'none');
  assert.equal(w.localStorage.getItem('gm-whats-new-seen'), '9.9.8', 'not marked: asked again');
});

test('the notes follow the language, with English when a language has none', () => {
  const { wn } = page();
  assert.deepEqual([...wn.notesFor('9.9.9', 'en')], ['First thing.', 'Second thing.']);
  assert.deepEqual([...wn.notesFor('9.9.9', 'zh')], ['First thing.', 'Second thing.']);
  assert.deepEqual([...wn.notesFor('1.2.3', 'it')], []);
  wn.NOTES['9.9.9'].it = ['1', '2', '3', '4', '5', '6', '7'];
  assert.equal(wn.notesFor('9.9.9', 'it').length, 5, 'never more than five lines');
});

test('the three links open outside the console, only on a click', async () => {
  const { d, wn, opened } = page({ seen: '9.9.8' });
  await wn.start({ getVersion: async () => '9.9.9', getAccounts: async () => [{ id: 1 }] });
  assert.deepEqual(opened, [], 'nothing opens by itself');
  const links = [...d.querySelectorAll('.wn-link')];
  assert.deepEqual(links.map((a) => a.textContent),
    ['guardale tutte qui', 'founder@adecubed.com', 'Metti una stella su GitHub']);
  links.forEach((a) => a.click());
  assert.deepEqual(opened, [
    'https://github.com/adecubed/gigamail/blob/main/CHANGELOG.md',
    'mailto:founder@adecubed.com?subject=GigaMail%209.9.9',
    'https://github.com/adecubed/gigamail',
  ]);
  assert.match(d.querySelector('.modal-body').textContent, /Ci sono altre modifiche: guardale tutte qui\./);
});

test('the window is built as text and closes from its button, its X and outside it', async () => {
  const { d, wn } = page({ seen: '9.9.8' });
  wn.NOTES['9.9.9'].it = ['<img src=x onerror="alert(1)"> <b>bold</b>'];
  for (const how of ['.modal-ftr button', '.modal-hdr button', '#whatsNewOverlay']) {
    assert.equal(wn.show('9.9.9', 'it'), true);
    assert.equal(d.querySelectorAll('.wn-list img, .wn-list b').length, 0);
    assert.equal(wn.show('9.9.9', 'it'), false, 'never two at once');
    d.querySelector(how).click();
    assert.equal(d.getElementById('whatsNewOverlay'), null, how);
  }
});

test('the notes shipped are short and come in the three languages', () => {
  const { wn } = page();
  delete wn.NOTES['9.9.9'];
  for (const [version, byLang] of Object.entries(wn.NOTES)) {
    assert.match(version, /^\d+\.\d+\.\d+$/);
    const lines = Object.values(byLang);
    if (!lines.length) continue;   // a release with nothing to show
    assert.deepEqual(Object.keys(byLang).sort(), ['en', 'it', 'zh'], version);
    const n = byLang.en.length;
    assert.ok(n >= 1 && n <= wn.MAX_LINES, `${version}: one to five lines`);
    for (const list of lines) {
      assert.equal(list.length, n, `${version}: the same lines in every language`);
      for (const line of list) assert.ok(line.trim() && line.length <= 110 && !line.includes('\n'), `${version}: one short line: ${line}`);
    }
  }
});

test('the version being built, or the next one, has its notes written', () => {
  // A release whose notes were forgotten would show nothing, silently. An
  // entry is needed for the version in package.json or a later one; a
  // release with nothing to show says so with an empty entry ({}).
  const { wn } = page();
  delete wn.NOTES['9.9.9'];
  assert.ok(Object.keys(wn.NOTES).some((v) => newer(v, PKG.version)),
    `whats_new.js has no notes for ${PKG.version} or later`);
});

test('the console asks at its start and hands the version over the bridge', () => {
  const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
  assert.match(read('index_v2.html'), /<script src="whats_new\.js"\s+defer><\/script>/);
  assert.match(read('renderer.js'), /GMWhatsNew\.start\(\{/);
  assert.match(read('preload.js'), /getAppVersion:\s+\(\) => ipcRenderer\.invoke\('app-version'\)/);
  assert.match(read('main.js'), /ipcMain\.handle\('app-version', \(\) => app\.getVersion\(\)\)/);
});
