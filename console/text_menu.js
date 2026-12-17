// text_menu.js — the right-click menu of a text: Cut, Copy, Paste, Select
// all, and after them the entries a page adds for its own text (the mask
// entries of a mail being written). Built here, shown by main.js: the
// entries with a role are carried out by Electron on the focused field.
const MAX_EXTRAS = 6;

/** The page's own entries, as it sent them: only short ids and labels. */
function cleanExtras(extras) {
  const out = [];
  for (const e of Array.isArray(extras) ? extras : []) {
    const id = e && typeof e.id === 'string' ? e.id : '';
    const label = e && typeof e.label === 'string' ? e.label.trim().slice(0, 80) : '';
    if (!/^[a-z_]{1,32}$/.test(id) || !label) continue;
    out.push({ id, label, danger: !!e.danger });
    if (out.length >= MAX_EXTRAS) break;
  }
  return out;
}

/**
 * The menu template. `p`: editable, hasSelection, canCut, canCopy,
 * canPaste, extras. `mt` gives the labels, `onExtra(id)` is called for a
 * page entry. Empty when there is nothing to offer.
 */
function template(p, mt, onExtra) {
  const o = p || {};
  const extras = cleanExtras(o.extras);
  const items = [];
  if (o.editable || o.hasSelection) {
    if (o.editable) items.push({ role: 'cut', enabled: !!o.canCut, label: mt('menu_cut') });
    items.push({ role: 'copy', enabled: !!(o.canCopy || o.hasSelection), label: mt('menu_copy') });
    if (o.editable) {
      items.push({ role: 'paste', enabled: !!o.canPaste, label: mt('menu_paste') });
      items.push({ type: 'separator' });
      items.push({ role: 'selectAll', label: mt('menu_select_all') });
    }
  }
  if (extras.length) {
    if (items.length) items.push({ type: 'separator' });
    for (const e of extras) items.push({ label: e.label, click: () => onExtra && onExtra(e.id) });
  }
  return items;
}

module.exports = { template, cleanExtras, MAX_EXTRAS };
