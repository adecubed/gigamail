// What the startup window says at the first start after an install or an
// update (whats_new.js, start_notes.js, splash.js).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const vm = require('node:vm');
const { JSDOM } = require('jsdom');

const ROOT = path.join(__dirname, '..');
const read = (f) => fs.readFileSync(path.join(ROOT, f), 'utf8').replace(/\r\n/g, '\n');
const PKG = JSON.parse(read('package.json'));
const wn = require('../whats_new');
const startNotes = require('../start_notes');
const appPaths = require('../app_paths');

const NEW = '9.9.9';
wn.NOTES[NEW] = {
  it: [['Prima', 'novità.'], { windows: ['Solo', 'Windows.'], other: ['Altri', 'sistemi.'] }],
  en: [['First', 'thing.'], { windows: ['Windows', 'only.'], other: ['Other', 'systems.'] }],
};
const shipped = () => Object.entries(wn.NOTES).filter(([v]) => v !== NEW);
const tmp = (t) => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'gm-notes-'));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  return dir;
};

// ── when ────────────────────────────────────────────────────────────────
test('an update shows what is new, a first install the welcome', () => {
  const d = (o) => startNotes.decide({ version: NEW, seen: '', accounts: 0, ...o });
  assert.equal(d({ seen: '9.9.8', accounts: 1 }), 'update');
  assert.equal(d({ accounts: 1 }), 'update', 'updated from a version that kept no record');
  assert.equal(d({ seen: '9.9.8' }), 'update', 'no mailbox left, but not a first install');
  assert.equal(d({}), 'welcome');
  assert.equal(d({ version: '1.2.3' }), 'welcome', 'the welcome needs no notes');
  assert.equal(d({ version: '1.2.3', accounts: 1 }), 'mark', 'no notes: nothing to show');
  assert.equal(d({ seen: NEW, accounts: 1 }), 'none');
  assert.equal(d({ accounts: null }), 'none', 'accounts not readable: asked at the next start');
  assert.equal(d({ version: '' }), 'none');
});

test('shown once per version, across starts', (t) => {
  const dataRoot = path.join(tmp(t), 'data');
  const start = (version) => startNotes.forThisStart({ dataRoot, mailRoot: path.join(dataRoot, 'mail'), version, Database: null });
  assert.equal(start(NEW), 'welcome');
  assert.equal(start(NEW), 'welcome', 'not shown yet, not marked yet');
  assert.equal(startNotes.markSeen(dataRoot, NEW), true);
  assert.equal(start(NEW), '');
  assert.equal(start('9.9.10'), '', 'a version with no notes');
  assert.equal(startNotes.readSeen(dataRoot), '9.9.10', 'and it is remembered');
  fs.writeFileSync(startNotes.seenFile(dataRoot), 'not json');
  assert.equal(startNotes.readSeen(dataRoot), '');
});

test('the accounts are counted read-only, and a file that cannot be read is not a first install', (t) => {
  const dataRoot = tmp(t);
  const calls = [];
  const db = (get) => function Database(file, options) {
    calls.push(options);
    return { prepare: () => ({ get }), close: () => calls.push('closed') };
  };
  assert.equal(startNotes.countAccounts(path.join(dataRoot, 'mail'), db(() => ({ n: 2 }))), 0, 'no file: no account');
  assert.deepEqual(calls, []);
  // where the backend keeps it: core/data_paths.data_root(), core/accounts.DB_PATH
  fs.mkdirSync(path.join(dataRoot, 'mail'));
  fs.writeFileSync(path.join(dataRoot, 'mail', '.accounts.db'), '');
  assert.equal(startNotes.countAccounts(path.join(dataRoot, 'mail'), db(() => ({ n: 2 }))), 2);
  assert.deepEqual(calls, [{ readonly: true, fileMustExist: true }, 'closed']);
  const broken = db(() => { throw new Error('locked'); });
  assert.equal(startNotes.countAccounts(path.join(dataRoot, 'mail'), broken), null);
  assert.equal(startNotes.forThisStart({ dataRoot, mailRoot: path.join(dataRoot, 'mail'), version: NEW, Database: broken }), '');
  assert.equal(startNotes.readSeen(dataRoot), '', 'asked again at the next start');
});

test('someone with a mailbox who updates sees what is new, not the welcome', (t) => {
  const dataRoot = tmp(t);
  const Database = function Database() { return { prepare: () => ({ get: () => ({ n: 4 }) }), close: () => {} }; };
  fs.mkdirSync(path.join(dataRoot, 'mail'));
  fs.writeFileSync(path.join(dataRoot, 'mail', '.accounts.db'), '');
  assert.equal(startNotes.forThisStart({ dataRoot, mailRoot: path.join(dataRoot, 'mail'), version: NEW, Database }), 'update');
});

test('the mail folder moves with its variable, as for the backend', () => {
  assert.equal(appPaths.mailRoot({ GIGAMAIL_ROOT: 'R' }), path.join('R', 'mail'));
  assert.equal(appPaths.mailRoot({ GIGAMAIL_ROOT: 'R', ADE_MAIL_DATA_DIR: 'old' }), 'old');
  assert.equal(appPaths.mailRoot({ GIGAMAIL_DATA_DIR: 'new', ADE_MAIL_DATA_DIR: 'old' }), 'new');
  assert.match(read('main.js'), /forThisStart\(\{ dataRoot: appPaths\.dataRoot\(\), mailRoot: appPaths\.mailRoot\(\)/);
});

// ── the window ──────────────────────────────────────────────────────────
function splash(query, { lang = null } = {}) {
  const html = read('splash.html').replace(/<script[^>]*><\/script>/g, '');
  const dom = new JSDOM(html, { runScripts: 'outside-only', url: `http://localhost/splash.html?${query}` });
  const w = dom.window;
  if (lang) w.localStorage.setItem('ade_lang', lang);
  const state = { opened: 0, written: 0 };
  const ready = new Promise((resolve) => { state.ready = resolve; });
  w.startAPI = { ready: () => ready, open: () => { state.opened += 1; }, write: () => { state.written += 1; } };
  w.GMWhatsNew = wn;
  vm.runInContext(read('splash.js'), dom.getInternalVMContext());
  return { w, d: w.document, state, $: (id) => w.document.getElementById(id) };
}
const pairs = (d) => [...d.querySelectorAll('#lines li')].map((li) => [li.querySelector('b').textContent, li.lastChild.textContent]);

test('after an update: the notes, and a button that works once GigaMail is ready', async () => {
  const { d, state, $ } = splash(`lang=en&notes=update&v=${NEW}&os=win32`, { lang: 'it' });
  assert.equal($('title').textContent, 'Novità in GigaMail 9.9.9', 'the language chosen in the console');
  assert.deepEqual(pairs(d), [['Prima', 'novità.'], ['Solo', 'Windows.']], 'a title and a line each');

  assert.equal($('open').textContent, 'Apri GigaMail');
  assert.equal($('open').disabled, true);
  $('open').click();
  assert.equal(state.opened, 0, 'not before it is ready');
  state.ready(true);
  await new Promise((r) => setTimeout(r, 0));
  assert.equal($('msg').textContent, 'GigaMail è pronto.');
  assert.equal(state.opened, 0, 'it does not go away by itself');
  $('open').click();
  $('open').click();
  assert.equal(state.opened, 1);
});

test('the first start says at once that it is slower, and only this time', async () => {
  const said = {
    it: [/dopo un aggiornamento.*solo questa volta/, /dopo l'installazione.*solo questa volta/],
    en: [/after an update.*only this time/, /after the install.*only this time/],
    zh: [/更新后.*仅此一次/, /安装后.*仅此一次/],
  };
  for (const [lang, [update, welcome]] of Object.entries(said)) {
    const { state, $ } = splash(`lang=${lang}&notes=update&v=${NEW}&os=win32`);
    assert.match($('sub').textContent, update);
    state.ready(true);
    await new Promise((r) => setTimeout(r, 0));
    assert.equal($('sub').textContent, '', 'gone once it is ready');
    assert.match(splash(`lang=${lang}&notes=welcome&v=${NEW}&os=linux`).$('sub').textContent, welcome);
  }
  assert.equal(splash('lang=it').$('sub').textContent, '', 'not on any other start');
});

test('a backend that does not answer in time: the console can be opened, and nothing says it is ready', async () => {
  for (const [lang, ready] of [['it', 'pronto'], ['en', 'is ready'], ['zh', '已就绪']]) {
    const { d, state, $ } = splash(`lang=${lang}&notes=update&v=${NEW}&os=win32`);
    const waiting = $('msg').textContent;
    state.ready(false);
    await new Promise((r) => setTimeout(r, 0));
    assert.ok(!$('msg').textContent.includes(ready), lang);
    assert.notEqual($('msg').textContent, waiting);
    assert.ok($('sub').textContent, 'it says the console can be opened all the same');
    assert.equal(d.body.classList.contains('ready'), false);
    $('open').click();
    assert.equal(state.opened, 1);
  }
});

test('a first install: what GigaMail does, in the language of the system', () => {
  const { d, $ } = splash(`lang=zh&notes=welcome&v=${NEW}&os=linux`);
  assert.equal($('title').textContent, '欢迎使用 GigaMail');
  assert.deepEqual(pairs(d), wn.WELCOME.zh);
  assert.equal(d.querySelectorAll('#links a').length, 0);
});

test('any other start: the small window, with no notes', () => {
  for (const q of ['lang=it', 'lang=it&notes=constructor']) {
    const { d, $ } = splash(q);
    assert.equal($('notes').hidden, true);
    assert.equal(d.body.classList.contains('with-notes'), false);
    assert.equal($('msg').textContent, 'GigaMail si sta avviando…');
  }
  assert.equal(splash('lang=constructor').$('msg').textContent, 'GigaMail is getting ready…');
});

test('the notes are drawn as text, and the web links go to the system browser', (t) => {
  const it = wn.NOTES[NEW].it;
  t.after(() => { wn.NOTES[NEW].it = it; });
  wn.NOTES[NEW].it = [['<img src=x onerror="alert(1)">', '<i>text</i>']];
  const { d } = splash(`lang=it&notes=update&v=${NEW}&os=win32`);
  assert.equal(d.querySelectorAll('#lines img, #lines i').length, 0);
  const links = [...d.querySelectorAll('#links a')];
  const web = links.filter((a) => a.target === '_blank');   // refused as a window, opened outside (hardenWindow)
  assert.deepEqual(web.map((a) => a.href), [
    'https://github.com/adecubed/gigamail/blob/main/CHANGELOG.md',
    'https://github.com/adecubed/gigamail',
  ]);
  assert.deepEqual(links.map((a) => a.textContent), ['Altro', 'Scrivici', 'Metti una stella su GitHub']);
  assert.deepEqual(links.map((a) => a.className), ['', '', 'star']);
  const why = d.querySelector('#links .star + .why');
  assert.equal(why.textContent, '(aiuta altri a trovare GigaMail)', 'what a star is for, beside the link and not part of it');
  assert.equal(splash(`lang=en&notes=update&v=${NEW}&os=win32`).d.querySelector('.why').textContent, '(helps others find GigaMail)');
  assert.equal(splash(`lang=zh&notes=update&v=${NEW}&os=win32`).d.querySelector('.why').textContent, '（让更多人发现 GigaMail）');
});

test('"Write to us" writes with GigaMail, not with the mail program of the system', async () => {
  for (const [lang, soon] of [['it', /appena GigaMail è pronto/], ['en', /as soon as GigaMail is ready/], ['zh', /就绪后/]]) {
    const { d, state, $ } = splash(`lang=${lang}&notes=update&v=${NEW}&os=win32`);
    assert.equal(d.querySelectorAll('a[href^="mailto:"]').length, 0);
    const write = d.querySelectorAll('#links a')[1];
    write.click();
    assert.equal(state.written, 1);
    assert.match($('sub').textContent, soon, 'a click while it starts gets an answer');
    state.ready(true);
    await new Promise((r) => setTimeout(r, 0));
    write.click();
    assert.equal(state.written, 2);
    assert.equal($('sub').textContent, '');
    assert.equal(state.opened, 0, 'the notes stay');
  }
  assert.match(read('preload_splash.js'), /write: +\(\) => ipcRenderer\.send\('start-notes-write'\)/);
  // The page only asks: the address is the main process's. One window at a
  // time, and only once the backend has answered or its wait has run out.
  const main = read('main.js');
  const at = main.indexOf("ipcMain.on('start-notes-write'");
  assert.ok(at > 0);
  const handler = main.slice(at, main.indexOf('\n});', at));
  assert.match(handler, /if \(!fromSplash\(event\)\) return;\n\s*await notesReady;/);
  assert.match(handler, /writeWindow\.focus\(\)/);
  assert.match(handler, /openNewMailWindow\(\{ to: whatsNew\.CONTACT, subject: `GigaMail \$\{app\.getVersion\(\)\}` \}\)/);
});

// ── the texts ───────────────────────────────────────────────────────────
test('the notes follow the language and the system', () => {
  assert.deepEqual(wn.notesFor(NEW, 'en', true), [['First', 'thing.'], ['Windows', 'only.']]);
  assert.deepEqual(wn.notesFor(NEW, 'zh', false), [['First', 'thing.'], ['Other', 'systems.']], 'English when a language has none');
  assert.deepEqual(wn.notesFor('1.2.3', 'it', true), []);
  assert.deepEqual(wn.notesFor('constructor', 'it', true), []);
});

test('the texts shipped are short and come in the three languages', () => {
  const sets = [...shipped(), ['welcome', wn.WELCOME]];
  for (const [name, byLang] of sets) {
    if (name !== 'welcome') assert.match(name, /^\d+\.\d+\.\d+$/);
    if (!Object.keys(byLang).length) continue;   // a release with nothing to show
    assert.deepEqual(Object.keys(byLang).sort(), ['en', 'it', 'zh'], name);
    const n = byLang.en.length;
    assert.ok(n >= 1 && n <= wn.MAX_LINES, `${name}: one to MAX_LINES notes`);
    for (const list of Object.values(byLang)) {
      assert.equal(list.length, n, `${name}: the same lines in every language`);
      for (const entry of list) {
        // each fits on one line of its column
        for (const note of Array.isArray(entry) ? [entry] : [entry.windows, entry.other]) {
          assert.equal(note.length, 2, `${name}: a title and a line`);
          assert.ok(note[0].trim() && note[0].length <= 30, `${name}: a short title: ${note[0]}`);
          assert.ok(note[1].trim() && note[1].length <= 54 && !note[1].includes('\n'), `${name}: one short line: ${note[1]}`);
        }
      }
    }
  }
});

test('the version being built, or the next one, has its notes written', () => {
  // A release whose notes were forgotten would show nothing, silently. An
  // entry is needed for the version in package.json or a later one; a
  // release with nothing to show says so with an empty entry ({}).
  const numbers = (v) => String(v).split('.').map(Number);
  const notOlder = (a, b) => {
    const [x, y] = [numbers(a), numbers(b)];
    for (let i = 0; i < 3; i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0);
    return true;
  };
  assert.ok(shipped().some(([v]) => notOlder(v, PKG.version)), `whats_new.js has no notes for ${PKG.version} or later`);
});

// ── the main process ────────────────────────────────────────────────────
test('the main process: notes only on a plain start, marked once on screen, console on the click', () => {
  const main = read('main.js');
  assert.match(main, /if \(!pendingUrl\) splashNotes = startNotes\.forThisStart\(/);
  assert.match(main, /if \(splashNotes\) showSplash\(\);\n\s*else if \(!opensOnlyARequest\) setTimeout\(showSplash, SPLASH_DELAY_MS\)/);
  assert.match(main, /splashWindow\.show\(\);\n\s*if \(splashNotes\) startNotes\.markSeen\(/);
  assert.match(main, /else if \(!url && splashNotes && splashAlive\(\)\)/);
  // the button is answered only from that window, and only once ready
  assert.match(main, /ipcMain\.on\('start-notes-open', \(event\) => \{ if \(fromSplash\(event\) && consoleReady\) openFromNotes\(\); \}\)/);
  assert.match(main, /tellNotesReady\(backendReady\)/, 'the wait that ran out is not a yes');
  // a page that breaks does not leave the console closed
  assert.match(main, /once\('did-fail-load', giveUp\)/);
  assert.match(main, /once\('render-process-gone', giveUp\)/);
  assert.doesNotMatch(read('index_v2.html'), /whats_new\.js/, 'not shown a second time over the console');
});
