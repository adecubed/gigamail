// The "To read" tab of the mail list (unread_filter.js): where it applies,
// what it asks the backend, and that the list loader really uses it.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { JSDOM } = require('jsdom');

const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');

function load(extra = '') {
  const dom = new JSDOM('<!DOCTYPE html><body><div class="tab" id="btnUnreadOnly"></div></body>',
    { runScripts: 'outside-only' });
  const ctx = dom.getInternalVMContext();
  vm.runInContext(read('unread_filter.js') + extra, ctx);
  return { dom, ctx, run: (code) => vm.runInContext(code, ctx) };
}

test('applies to the inbox and to personal folders only', () => {
  const { run } = load();
  assert.equal(run(`UnreadFilter.applies('inbox')`), true);
  assert.equal(run(`UnreadFilter.applies('custom:Quotes')`), true);
  for (const f of ['sent', 'drafts', 'spam', 'deleted']) {
    assert.equal(run(`UnreadFilter.applies('${f}')`), false, f);
  }
});

test('names the folder as the backend wants it', () => {
  const { run } = load();
  assert.equal(run(`UnreadFilter.folderParam('inbox')`), 'inbox');
  assert.equal(run(`UnreadFilter.folderParam('custom:Quotes/2026')`), 'Quotes/2026');
});

test('the tab is pressed only where the filter is on, and hidden where it cannot be', () => {
  const { run, dom } = load();
  const tab = dom.window.document.getElementById('btnUnreadOnly');
  run(`UnreadFilter.syncTab(document.getElementById('btnUnreadOnly'), true, 'inbox')`);
  assert.equal(tab.hidden, false);
  assert.equal(tab.classList.contains('active'), true);
  assert.equal(tab.getAttribute('aria-pressed'), 'true');
  run(`UnreadFilter.syncTab(document.getElementById('btnUnreadOnly'), true, 'sent')`);
  assert.equal(tab.hidden, true);
  assert.equal(tab.classList.contains('active'), false);
  run(`UnreadFilter.syncTab(document.getElementById('btnUnreadOnly'), false, 'custom:Quotes')`);
  assert.equal(tab.hidden, false);
  assert.equal(tab.getAttribute('aria-pressed'), 'false');
});

// The loader itself, cut out of renderer_utils.js: with the tab on it asks
// for the unread of the folder, otherwise for the folder as before.
function loader() {
  const src = read('renderer_utils.js');
  const start = src.indexOf('const MAIL_PAGE');
  const end = src.indexOf('function getCurrentMailFetcher');
  assert.ok(start > 0 && end > start, 'mailFetcherFor not found in renderer_utils.js');
  return load(`
    var calls = [];
    var unreadOnly = false, currentFolder = 'inbox', priorityMode = false;
    var api = new Proxy({}, { get: (_, name) => (...args) => { calls.push([name, ...args]); return []; } });
    ${src.slice(start, end)}
  `);
}

test('with the tab on, the inbox list asks the backend for unread mail only', () => {
  const { run } = loader();
  run(`unreadOnly = true; mailFetcherFor(7)();`);
  assert.deepEqual(JSON.parse(run(`JSON.stringify(calls)`)),
    [['getUnreadMail', 'inbox', 30, 3650, 7]]);
});

test('a personal folder is filtered the same way', () => {
  const { run } = loader();
  run(`unreadOnly = true; currentFolder = 'custom:Quotes'; mailFetcherFor(7)();`);
  assert.deepEqual(JSON.parse(run(`JSON.stringify(calls)`))[0].slice(0, 2), ['getUnreadMail', 'Quotes']);
});

test('sent mail keeps its full list even with the tab on', () => {
  const { run } = loader();
  run(`unreadOnly = true; currentFolder = 'sent'; mailFetcherFor(7)();`);
  assert.equal(JSON.parse(run(`JSON.stringify(calls)`))[0][0], 'getSentMail');
});

test('with the tab off nothing changes', () => {
  const { run } = loader();
  run(`mailFetcherFor(7)();`);
  assert.equal(JSON.parse(run(`JSON.stringify(calls)`))[0][0], 'getMail');
});

test('the tab is on the page, with its script before the code that uses it', () => {
  const html = read('index_v2.html');
  assert.ok(html.includes('id="btnUnreadOnly"'));
  assert.ok(html.indexOf('unread_filter.js') > 0);
  assert.ok(html.indexOf('unread_filter.js') < html.indexOf('renderer_utils.js'));
  assert.match(read('preload.js'), /getUnreadMail:[^]*?\/mail\/unread\?top=\$\{top\}&days=\$\{days\}&folder=/);
  for (const key of ['to_read:', 'to_read_title:', 'no_unread:']) {
    assert.equal(read('i18n.js').split(key).length - 1, 3, `${key} in three languages`);
  }
});
