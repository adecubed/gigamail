// A mail list that arrives after the user went elsewhere is not drawn
// (renderer_utils.js). A slow mailbox answered after the switch to another
// account, and its mail was shown there under that account's id.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { performance } = require('node:perf_hooks');

const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8').replace(/\r\n/g, '\n');
function cut(src, from, to) {
  const start = src.indexOf(from);
  const end = src.indexOf(to, start);
  assert.ok(start >= 0 && end > start, `${from} not found`);
  return src.slice(start, end);
}

function load() {
  const utils = read('renderer_utils.js');
  const ctx = vm.createContext({ performance, console: { log() {}, error() {} } });
  vm.runInContext(`
    var activeAccountId = 1, activeGroup = null, currentFolder = 'inbox', currentFolderLabel = 'inbox';
    var unreadOnly = false, priorityMode = false;
    var pending = [], drawn = [], folders = [];
    // Each list answers when the test says so.
    var getCurrentMailFetcher = () => () => new Promise((ok, no) =>
      pending.push({ account: activeAccountId, folder: currentFolder, ok, no }));
    var renderMailList = (mails) => drawn.push(activeAccountId + ':' + mails.map(m => m.id).join());
    var renderMailListStatus = () => drawn.push(activeAccountId + ':error');
    var renderLocalDrafts = async () => {}, refreshCustomFolderNewCounts = async () => {};
    var setText = () => {}, T = (k, f) => f, byId = () => null, renderCustomFolders = () => {};
    var renderFolderOptions = (list) => folders.push(activeAccountId + ':' + list.join());
    var api = { getMailFolders: () => new Promise((ok) => pending.push({ ok })) };
  `, ctx);
  vm.runInContext(cut(utils, '// What the mail list is about', '\nasync function openFolder('), ctx);
  vm.runInContext(cut(utils, 'async function loadMailFolders(', '\nasync function openCreateFolderPanel('), ctx);
  return (code) => vm.runInContext(code, ctx);
}
const tick = () => new Promise((r) => setTimeout(r, 0));

test('the late list of an account just left does not replace the one on screen', async () => {
  const run = load();
  run('activeAccountId = 2; var late = refreshCurrentFolder()');
  run('activeAccountId = 1; refreshCurrentFolder()');
  run(`pending[1].ok([{ id: 'a1' }])`);
  await tick();
  run(`pending[0].ok([{ id: 'b1' }])`);
  assert.equal(await run('late'), null);
  assert.equal(run('drawn.join(" ")'), '1:a1');
  assert.equal(run('pending.length'), 2);   // nothing asked again
});

test('nor when it arrives before the list of the new account, nor its error', async () => {
  const run = load();
  run('activeAccountId = 2; refreshCurrentFolder(); refreshCurrentFolder()');
  run('activeAccountId = 1; refreshCurrentFolder()');
  run(`pending[0].ok([{ id: 'b1' }]); pending[1].no(new Error('no answer'))`);
  await tick();
  assert.equal(run('drawn.join(" ")'), '');
  run(`pending[2].ok([{ id: 'a1' }])`);
  await tick();
  assert.equal(run('drawn.join(" ")'), '1:a1');
});

test('the late list of another folder, or of the other filter, is not drawn', async () => {
  const run = load();
  run(`currentFolder = 'sent'; refreshCurrentFolder(); currentFolder = 'inbox'; refreshCurrentFolder();
       unreadOnly = true; refreshCurrentFolder()`);
  run(`pending[2].ok([{ id: 'unread' }]); pending[0].ok([{ id: 'sent' }]); pending[1].ok([{ id: 'all' }])`);
  await tick();
  assert.equal(run('drawn.join(" ")'), '1:unread');
});

test('of two loads of the same list the older one never wins, and a slow one still shows', async () => {
  const run = load();
  run('refreshCurrentFolder(); refreshCurrentFolder(); refreshCurrentFolder()');
  run(`pending[0].ok([{ id: 'first' }])`);
  await tick();
  run(`pending[2].ok([{ id: 'third' }])`);
  await tick();
  run(`pending[1].ok([{ id: 'second' }])`);
  await tick();
  assert.equal(run('drawn.join(" ")'), '1:first 1:third');
});

test('an account changed with no list asked for gets its own list', async () => {
  const run = load();
  run('refreshCurrentFolder(); activeAccountId = 2');   // a mail opened from a notice
  run(`pending[0].ok([{ id: 'a1' }])`);
  await tick();
  assert.equal(run('pending[1].account'), 2);
  run(`pending[1].ok([{ id: 'b1' }])`);
  await tick();
  assert.equal(run('drawn.join(" ")'), '2:b1');
});

test('opening a mail of a merged view does not throw its list away', async () => {
  const run = load();
  run('activeGroup = { account_ids: [1, 2] }; refreshCurrentFolder(); activeAccountId = 2');
  run(`pending[0].ok([{ id: 'mixed' }])`);
  await tick();
  assert.equal(run('drawn.join(" ")'), '2:mixed');
});

test('the late folders of an account just left are not listed', async () => {
  const run = load();
  run('activeAccountId = 2; loadMailFolders(); activeAccountId = 1; loadMailFolders()');
  run(`pending[1].ok(['a-folder']); pending[0].ok(['b-folder'])`);
  await tick();
  assert.equal(run('folders.join(" ")'), '1:a-folder');
});
