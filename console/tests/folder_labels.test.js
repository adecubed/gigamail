// Subfolders in the console's folder lists (renderer_utils.js).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const src = fs.readFileSync(path.join(__dirname, '..', 'renderer_utils.js'), 'utf-8');

// The three pure functions, taken from the file as they are written.
function load() {
  const pick = (name) => {
    const start = src.indexOf(`function ${name}(`);
    assert.ok(start >= 0, `${name} not found`);
    const end = src.indexOf('\n}\n', start);
    return src.slice(start, end + 3);
  };
  const ctx = vm.createContext({});
  vm.runInContext(['normalizeFolderName', 'folderLabel', 'normalizeFolderToken', 'isBuiltInFolder'].map(pick).join('\n'), ctx);
  return ctx;
}

test('a top-level folder is called by its name', () => {
  const { folderLabel } = load();
  assert.equal(folderLabel({ id: 'p', displayName: 'Progetti', depth: 0, path: 'Progetti' }), 'Progetti');
  assert.equal(folderLabel({ id: 'INBOX.Clienti', displayName: 'Clienti' }), 'Clienti');   // IMAP: no depth, no path
});

test('a subfolder is called by the names above it too', () => {
  const { folderLabel } = load();
  assert.equal(folderLabel({ id: 'r', displayName: 'Via Roma 10', depth: 2, path: 'Inbox / Clienti / Via Roma 10' }),
    'Inbox / Clienti / Via Roma 10');
  assert.equal(folderLabel({ id: 'r', displayName: 'Via Roma 10', depth: 1 }), 'Via Roma 10');   // no path: the name
});

test('a subfolder is the user\'s own folder, whatever it is called', () => {
  const { isBuiltInFolder } = load();
  assert.equal(isBuiltInFolder({ id: 'in', displayName: 'Inbox', depth: 0 }), true);
  assert.equal(isBuiltInFolder({ id: 'a', displayName: 'Archive', depth: 0 }), true);
  assert.equal(isBuiltInFolder({ id: 'x', displayName: 'Archive', depth: 1, path: 'Inbox / Archive' }), false);
  assert.equal(isBuiltInFolder({ id: 'y', displayName: 'Sent', depth: 2, path: 'Inbox / Clienti / Sent' }), false);
});

test('both folder lists of the console use the full label', () => {
  assert.equal(src.split('const label = folderLabel(folder) || id;').length - 1, 2);
});

// ── unread badges: no request for a folder that says it has none ─────

function loadCounts(folders, mailByFolder, listNow) {
  const pick = (name, asyncFn = false) => {
    const head = `${asyncFn ? 'async ' : ''}function ${name}(`;
    const start = src.indexOf(head);
    assert.ok(start >= 0, `${name} not found`);
    return src.slice(start, src.indexOf('\n}\n', start) + 3);
  };
  const asked = { mail: [], lists: 0 };
  const ctx = vm.createContext({
    console: { error() {} },
    activeAccountId: 7,
    mailFolderCache: folders,
    customFolderCountsRequestId: 0,
    customFolderNewCounts: new Map(),
    renderCustomFolders() {},
    isRecentUnreadMail: (m) => !m.isRead,
    api: {
      getFolderMail: async (id) => { asked.mail.push(id); return mailByFolder[id] || []; },
      getMailFolders: async () => { asked.lists += 1; return listNow || folders; },
    },
  });
  vm.runInContext([
    pick('normalizeFolderName'), pick('normalizeFolderToken'), pick('isBuiltInFolder'), pick('getCustomFolders'),
    pick('folderSaysNoUnread'), pick('refreshCustomFolderNewCounts', true),
    'globalThis.counts = () => customFolderNewCounts;',
  ].join('\n'), ctx);
  return { ctx, asked };
}

const sub = (id, unread) => ({ id, displayName: id, depth: 1, path: `Inbox / ${id}`, unreadItemCount: unread });

test('a hundred subfolders with nothing unread ask for no mail at all', async () => {
  const folders = Array.from({ length: 100 }, (_, i) => sub(`f${i}`, 0));
  const { ctx, asked } = loadCounts(folders, {});
  await ctx.refreshCustomFolderNewCounts({ fresh: true });
  assert.deepEqual(asked, { mail: [], lists: 0 });
  assert.equal(ctx.counts().size, 100);
  assert.equal(ctx.counts().get('f42'), 0);
});

test('only the folders that say they hold unread mail are asked', async () => {
  const folders = Array.from({ length: 100 }, (_, i) => sub(`f${i}`, [3, 17, 58, 99].includes(i) ? 2 : 0));
  const { ctx, asked } = loadCounts(folders, { f17: [{ isRead: false }, { isRead: true }] });
  await ctx.refreshCustomFolderNewCounts({ fresh: true });
  assert.deepEqual(asked.mail.sort(), ['f17', 'f3', 'f58', 'f99']);
  assert.equal(ctx.counts().get('f17'), 1);
});

test('a folder that does not say how many unread it holds is asked as before', async () => {
  const folders = [{ id: 'INBOX.Clienti', displayName: 'Clienti' }, { id: 'INBOX.Fornitori', displayName: 'Fornitori' }];
  const { ctx, asked } = loadCounts(folders, { 'INBOX.Clienti': [{ isRead: false }] });
  await ctx.refreshCustomFolderNewCounts();
  assert.deepEqual(asked.mail.sort(), ['INBOX.Clienti', 'INBOX.Fornitori']);
  assert.equal(asked.lists, 0);                    // and no folder list is asked for it
  assert.equal(ctx.counts().get('INBOX.Clienti'), 1);
});

test('a refresh later on asks the list again, so a new unread mail is not missed', async () => {
  const before = [sub('a', 0), sub('b', 0)];
  const now = [sub('a', 0), sub('b', 1)];           // a mail arrived in b since the list was loaded
  const { ctx, asked } = loadCounts(before, { b: [{ isRead: false }] }, now);
  await ctx.refreshCustomFolderNewCounts();
  assert.equal(asked.lists, 1);
  assert.deepEqual(asked.mail, ['b']);
  assert.equal(ctx.counts().get('b'), 1);
});

test('a folder list that cannot be asked again leaves the old one in use', async () => {
  const { ctx, asked } = loadCounts([sub('a', 2)], { a: [{ isRead: false }] });
  ctx.api.getMailFolders = async () => { throw new Error('offline'); };
  await ctx.refreshCustomFolderNewCounts();
  assert.deepEqual(asked.mail, ['a']);
  assert.equal(ctx.counts().get('a'), 1);
});
