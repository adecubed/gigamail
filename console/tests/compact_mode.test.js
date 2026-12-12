// Compact mode: main.js narrows the window to COMPACT_WIDTH, and the page
// must fit that width. The sidebar and the mail list alone are wider than
// it, so below a set width the reading pane goes and the list fills the
// rest; a click then opens the mail in its own window.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
const css = read('style_v2.css');
const main = read('main.js');
const mail = read('renderer_mail.js');

const compactWidth = Number(main.match(/const COMPACT_WIDTH = (\d+);/)[1]);
const rule = css.match(/@media \(max-width: (\d+)px\) \{([\s\S]*?)\n\}/);

test('a narrow-window rule exists, and the compact window falls under it', () => {
  assert.ok(rule, 'no max-width rule in style_v2.css');
  assert.ok(compactWidth <= Number(rule[1]), `compact window ${compactWidth}px, rule up to ${rule[1]}px`);
});

test('under it the reading pane is hidden and the list fills the width', () => {
  assert.match(rule[2], /\.detail-col \{ display:none; \}/);
  assert.match(rule[2], /\.mail-list-panel \{[^}]*flex:1/);
});

test('the sidebar and the list at their usual widths do not fit the compact window', () => {
  // the reason for the rule: if this ever stops being true, the rule can go
  const sidebar = Number(css.match(/\.sidebar \{[^}]*width:(\d+)px/)[1]);
  const list = Number(css.match(/\.mail-list-panel \{[^}]*width:(\d+)px/)[1]);
  assert.ok(sidebar + list > compactWidth);
});

test('a click opens the mail in its own window under the same width', () => {
  assert.match(mail, new RegExp(`matchMedia\\('\\(max-width: ${rule[1]}px\\)'\\)`));
  assert.match(mail, /COMPACT_MQ\?\.matches\) openMailWindow\(/);
});
