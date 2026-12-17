// The right-click menu of a text (text_menu.js) and its use in the new
// mail window, where the mask entries used to be the whole menu.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { JSDOM } = require('jsdom');

const M = require('../text_menu');
const mt = (k) => k;
const shape = (items) => items.map((i) => i.role || i.type || i.label);

test('an editable text gets Cut, Copy, Paste and Select all', () => {
  const items = M.template({ editable: true, hasSelection: true, canCut: true, canCopy: true, canPaste: true }, mt);
  assert.deepEqual(shape(items), ['cut', 'copy', 'paste', 'separator', 'selectAll']);
  assert.ok(items.every((i) => i.enabled !== false));
});

test('with nothing selected Cut and Copy are off, Paste stays on', () => {
  const items = M.template({ editable: true, hasSelection: false, canPaste: true }, mt);
  const by = Object.fromEntries(items.filter((i) => i.role).map((i) => [i.role, i.enabled]));
  assert.equal(by.cut, false);
  assert.equal(by.copy, false);
  assert.equal(by.paste, true);
});

test('a selection in a text that cannot be edited offers only Copy; nothing selected, no menu', () => {
  assert.deepEqual(shape(M.template({ editable: false, hasSelection: true }, mt)), ['copy']);
  assert.deepEqual(M.template({ editable: false, hasSelection: false }, mt), []);
});

test('the entries of the page come after the classic ones and report their id', () => {
  const chosen = [];
  const items = M.template({ editable: true, canPaste: true,
    extras: [{ id: 'sel', label: 'Mask selection' }, { id: 'all', label: 'Mask all' }] }, mt, (id) => chosen.push(id));
  assert.deepEqual(shape(items), ['cut', 'copy', 'paste', 'separator', 'selectAll', 'separator', 'Mask selection', 'Mask all']);
  items.at(-1).click();
  assert.deepEqual(chosen, ['all']);
});

test('what a page sends as its entries is checked: short ids, a label, a few at most', () => {
  const many = Array.from({ length: 20 }, () => ({ id: 'sel', label: 'x' }));
  assert.equal(M.cleanExtras(many).length, M.MAX_EXTRAS);
  assert.deepEqual(M.cleanExtras([{ id: 'Bad Id!', label: 'x' }, { id: 'ok', label: '' }, null, { id: 'ok', label: ' fine ' }]),
    [{ id: 'ok', label: 'fine', danger: false }]);
  assert.deepEqual(M.cleanExtras('nope'), []);
});

// ── the new mail window ──
function composePage(bridge) {
  const src = fs.readFileSync(path.join(__dirname, '..', 'new_mail_window_page.js'), 'utf8');
  const a = src.indexOf('// ── RIGHT-CLICK MENU ──');
  const b = src.indexOf('// ── RIGHT-CLICK MENU END ──');
  assert.ok(a >= 0 && b > a);
  const dom = new JSDOM('<textarea id="mailBody"></textarea>', { runScripts: 'outside-only', url: 'http://localhost/' });
  const w = dom.window;
  const calls = [];
  w.T = (_k, fallback) => fallback;
  w.maskMapping = { '[NAME_1]': 'Mario Rossi' };
  w.maskSelection = () => calls.push('sel');
  w.maskAll = () => calls.push('all');
  w.unmaskPlaceholder = (ph) => calls.push(`unmask ${ph}`);
  w.deleteRuleByValue = (value, ph) => calls.push(`delrule ${value} ${ph}`);
  w.showMaskCtxMenu = (x, y, menu) => calls.push(`own menu ${menu.items.map((i) => i.id).join(',')}`);
  if (bridge) w.newMailWindowAPI = { textMenu: bridge };
  vm.runInContext(src.slice(a, b), dom.getInternalVMContext());
  const ta = w.document.getElementById('mailBody');
  ta.addEventListener('contextmenu', w.onBodyContextMenu);
  const rightClick = async () => {
    const ev = new w.MouseEvent('contextmenu', { bubbles: true, cancelable: true });
    ta.dispatchEvent(ev);
    await new Promise((r) => setTimeout(r, 10));
    return ev;
  };
  return { w, ta, calls, rightClick };
}

test('new mail: the right click asks for the classic menu with the mask entries after it', async () => {
  const asked = [];
  const { ta, calls, rightClick } = composePage(async (data) => { asked.push(data); return null; });
  ta.value = 'Hello Mario Rossi';
  ta.setSelectionRange(6, 17);
  const ev = await rightClick();
  assert.equal(ev.defaultPrevented, true);
  assert.equal(asked.length, 1);
  assert.equal(asked[0].hasSelection, true);
  assert.deepEqual([...asked[0].extras].map((e) => e.id), ['sel', 'all']);
  assert.deepEqual(calls, [], 'Cut, Copy and Paste are carried out by the menu itself');
});

test('new mail: a mask entry chosen in the menu still masks', async () => {
  const { ta, calls, rightClick } = composePage(async () => 'all');
  ta.value = 'Hello';
  await rightClick();
  assert.deepEqual(calls, ['all']);
});

test('new mail: on a masked placeholder the entries are the two that undo it', async () => {
  const asked = [];
  const { ta, calls, rightClick } = composePage(async (data) => { asked.push(data); return 'unmask'; });
  ta.value = 'Hello [NAME_1]';
  ta.setSelectionRange(6, 14);
  await rightClick();
  assert.deepEqual([...asked[0].extras].map((e) => e.id), ['unmask', 'delrule']);
  assert.deepEqual(calls, ['unmask [NAME_1]']);
});

test('new mail: without the bridge the mask entries are shown as before', async () => {
  const { ta, calls, rightClick } = composePage(null);
  ta.value = 'Hello';
  await rightClick();
  assert.deepEqual(calls, ['own menu sel,all']);
});
