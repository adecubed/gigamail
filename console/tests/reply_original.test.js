// The reply window shows the mail being answered under the text of the
// reply (reply_window_page.js, "ORIGINAL MAIL").
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { JSDOM } = require('jsdom');

const SRC = fs.readFileSync(path.join(__dirname, '..', 'reply_window_page.js'), 'utf8');
const HTML = fs.readFileSync(path.join(__dirname, '..', 'reply_window.html'), 'utf8')
  .replace(/<script src="[^"]+"><\/script>/g, '').replace(/<link[^>]+>/g, '');

function page() {
  const a = SRC.indexOf('// ── ORIGINAL MAIL ──');
  const b = SRC.indexOf('// ── ORIGINAL MAIL END ──');
  assert.ok(a >= 0 && b > a);
  const dom = new JSDOM(HTML, { runScripts: 'outside-only', url: 'http://localhost/' });
  const w = dom.window;
  w.T = (_k, fallback) => fallback;
  w.API = 'http://backend';
  vm.runInContext(SRC.slice(a, b), dom.getInternalVMContext());
  return { w, d: w.document };
}

const MAIL = {
  sender: 'mario.rossi@example.com', subject: 'Re: Visit', id: 'm1',
  body_text: 'Good morning,\ncan we meet on Thursday?\n\n> On Monday you wrote:\n> the flat is free',
};

test('a reply shows the mail being answered, whole and with its quoted thread', () => {
  const { w, d } = page();
  assert.equal(d.getElementById('origBox').hidden, true, 'nothing before the mail is loaded');
  w.showOriginal(MAIL);
  assert.equal(d.getElementById('origBox').hidden, false);
  assert.equal(d.getElementById('origTitle').textContent, 'Mail a cui rispondi · mario.rossi@example.com');
  assert.equal(d.getElementById('origBody').textContent, MAIL.body_text);
});

test('the mail is shown as text: its markup is never run or drawn', () => {
  const { w, d } = page();
  w.showOriginal({ ...MAIL, body_text: 'Hi <img src=x onerror="alert(1)"> <b>there</b>' });
  assert.equal(d.getElementById('origBody').children.length, 0);
  assert.match(d.getElementById('origBody').textContent, /<img src=x/);
});

test('a forward, or a mail with no text, shows no original', () => {
  const { w, d } = page();
  w.showOriginal({ ...MAIL, mode: 'forward' });
  assert.equal(d.getElementById('origBox').hidden, true);
  w.showOriginal({ sender: 'mario.rossi@example.com', body_text: '   ' });
  assert.equal(d.getElementById('origBox').hidden, true);
  w.showOriginal({ sender: 'mario.rossi@example.com', bodyPreview: 'short preview' });
  assert.equal(d.getElementById('origBody').textContent, 'short preview');
});

test('the whole text sent for reading wins over the short one kept for the agent', () => {
  const { w, d } = page();
  w.showOriginal({ ...MAIL, body_text: 'Good morning, can we…', original_text: 'Good morning,\ncan we meet on Thursday at ten?' });
  assert.equal(d.getElementById('origBody').textContent, 'Good morning,\ncan we meet on Thursday at ten?');
});

test('both mail views hand the reply window the text to read', () => {
  const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
  assert.match(read('renderer_mail.js'), /original_text: window\._currentMailReadText/);
  assert.match(read('renderer_compose.js'), /original_text: window\._currentMailReadText/);
  assert.match(read('mail_window_page.js'), /original_text: /);
});

test('the original can be folded, and the next reply remembers it', () => {
  const first = page();
  first.w.showOriginal(MAIL);
  const toggle = first.d.getElementById('origToggle');
  toggle.click();
  assert.ok(first.d.getElementById('origBox').classList.contains('closed'));
  assert.equal(toggle.getAttribute('aria-expanded'), 'false');
  assert.equal(first.w.localStorage.getItem('gm-reply-orig-closed'), '1');
  toggle.click();
  assert.ok(!first.d.getElementById('origBox').classList.contains('closed'));
  toggle.click();

  const next = page();
  next.w.localStorage.setItem('gm-reply-orig-closed', '1');
  next.w.showOriginal(MAIL);
  assert.ok(next.d.getElementById('origBox').classList.contains('closed'));
  assert.equal(next.d.getElementById('origBox').hidden, false, 'folded, not gone');
});

// ── the other mails of the conversation ──

const CONVERSATION = [
  { id: 'arch-2', own: true, from: 'office@example.com', date: '2026-03-02T11:00:00+00:00',
    text: 'Yes, at ten.\nSee you there.' },
  { id: 'arch-1', own: false, from: 'mario.rossi@example.com', from_name: 'Mario Rossi',
    date: '2026-03-02T10:00:00+00:00', text: 'Can I see the flat?' },
];

function serving(w, reply) {
  const asked = [];
  w.fetch = async (url) => { asked.push(String(url)); return reply(String(url)); };
  return asked;
}

test('the other mails of the conversation are listed under the mail, folded', async () => {
  const { w, d } = page();
  const asked = serving(w, () => ({ ok: true, json: async () => ({ messages: CONVERSATION }) }));
  w.showOriginal(MAIL);
  assert.equal(d.getElementById('convBox').hidden, true, 'nothing until the archive answers');
  await w.loadConversation({ ...MAIL, folder: 'INBOX', account_id: 3 });

  assert.deepEqual(asked, ['http://backend/mail/m1/conversation?account_id=3&folder=INBOX']);
  assert.equal(d.getElementById('convBox').hidden, false);
  assert.equal(d.getElementById('convHead').textContent, 'Altre 2 mail in questa conversazione');
  const items = [...d.querySelectorAll('#convList details')];
  assert.equal(items.length, 2);
  assert.ok(items.every(i => !i.open), 'each mail opens on a click');
  assert.match(items[0].querySelector('summary').textContent, /^Tu · .+ — Yes, at ten\. See you there\.$/);
  assert.match(items[1].querySelector('summary').textContent, /^Mario Rossi · /);
  assert.equal(items[0].querySelector('.conv-text').textContent, 'Yes, at ten.\nSee you there.');
  assert.equal(d.getElementById('origBody').textContent, MAIL.body_text, 'the mail itself stays as it was');
});

test('a mail of the conversation is drawn as text, never as markup', async () => {
  const { w, d } = page();
  serving(w, () => ({ ok: true, json: async () => ({ messages: [
    { own: false, from_name: '<b>Mario</b>', date: 'not a date', text: 'Hi <img src=x onerror="alert(1)">' },
    { own: false, from: 'mario.rossi@example.com', text: '   ' },
  ] }) }));
  await w.loadConversation(MAIL);
  const list = d.getElementById('convList');
  assert.equal(list.querySelectorAll('img').length, 0);
  assert.equal(list.querySelectorAll('details').length, 1, 'a mail with no text is not listed');
  assert.equal(d.getElementById('convHead').textContent, "Un'altra mail in questa conversazione");
  assert.match(list.querySelector('summary').textContent, /^<b>Mario<\/b> — Hi <img/);
});

test('no conversation, a failed lookup or a forward: the reply window stays as it was', async () => {
  const { w, d } = page();
  let asked = serving(w, () => ({ ok: true, json: async () => ({ messages: [] }) }));
  await w.loadConversation(MAIL);
  assert.equal(d.getElementById('convBox').hidden, true);

  serving(w, () => ({ ok: false, json: async () => ({}) }));
  await w.loadConversation(MAIL);
  assert.equal(d.getElementById('convBox').hidden, true);

  serving(w, () => { throw new Error('backend down'); });
  await w.loadConversation(MAIL);
  assert.equal(d.getElementById('convBox').hidden, true);

  asked = serving(w, () => ({ ok: true, json: async () => ({ messages: CONVERSATION }) }));
  await w.loadConversation({ ...MAIL, mode: 'forward' });
  await w.loadConversation({ sender: 'mario.rossi@example.com' });
  assert.deepEqual(asked, [], 'a forward and a new mail ask nothing');
  assert.equal(d.getElementById('convBox').hidden, true);
});

test('an answer that comes late does not replace the conversation of the mail now open', async () => {
  const { w, d } = page();
  let release;
  serving(w, (url) => url.includes('/m1/')
    ? new Promise(resolve => { release = () => resolve({ ok: true, json: async () => ({ messages: CONVERSATION }) }); })
    : { ok: true, json: async () => ({ messages: [CONVERSATION[1]] }) });
  const slow = w.loadConversation(MAIL);
  await w.loadConversation({ ...MAIL, id: 'm2' });
  release();
  await slow;
  assert.equal(d.querySelectorAll('#convList details').length, 1);
});

test('folding the pane folds the conversation with the mail', async () => {
  const { w, d } = page();
  serving(w, () => ({ ok: true, json: async () => ({ messages: CONVERSATION }) }));
  w.showOriginal(MAIL);
  await w.loadConversation(MAIL);
  const scroller = d.getElementById('origBody').parentElement;
  assert.ok(scroller.classList.contains('orig-scroll'));
  assert.ok(scroller.contains(d.getElementById('convBox')));
  assert.match(HTML, /\.orig\.closed \.orig-scroll\{display:none;\}/);
});

test('the reply window asks for the conversation without waiting for it', () => {
  const apply = SRC.match(/^async function applyMailData\(data\) \{[\s\S]*?^\}/m)[0];
  assert.match(apply, /^\s*loadConversation\(data\);/m);
  assert.doesNotMatch(apply, /await loadConversation/);
});

test('the reply window loads the original before the masks rewrite the text for the agent', () => {
  const apply = SRC.match(/^async function applyMailData\(data\) \{[\s\S]*?^\}/m)[0];
  assert.ok(apply.indexOf('showOriginal(data)') > 0);
  assert.ok(apply.indexOf('showOriginal(data)') < apply.indexOf('applyMaskToBody()'));
});
