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
