// Unit tests of the pure part of renderer_tasks.js (window.TasksView): which
// column a card goes to, the order, and that every text is escaped.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { JSDOM } = require('jsdom');

function load() {
  const dom = new JSDOM('<!DOCTYPE html><body><div id="host"></div></body>', { runScripts: 'outside-only' });
  const ctx = dom.getInternalVMContext();
  vm.runInContext(`
    function esc(v){ return String(v==null?'':v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;'); }
    function T(k, it){ return it; }
  `, ctx);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'renderer_tasks.js'), 'utf-8'), ctx);
  return dom.window;
}

const TODAY = '2026-11-30';
const HOSTILE = '<img src=x onerror="window.__xss=1">"\'&';
const card = (over) => ({ id: 1, title: 't', status: 'todo', kind: 'todo', due_date: TODAY,
  priority: 0, proposed: false, created_at: 1, position: 0, ...over });

test('columnOf: done and doing first, later days apart, mails in their own column', () => {
  const { TasksView } = load();
  assert.equal(TasksView.columnOf(card({ status: 'done' }), TODAY), 'done');
  assert.equal(TasksView.columnOf(card({ status: 'doing', kind: 'reply' }), TODAY), 'doing');
  assert.equal(TasksView.columnOf(card({ due_date: '2026-12-01' }), TODAY), 'later');
  assert.equal(TasksView.columnOf(card({ due_date: '2026-11-29' }), TODAY), 'todo');
  assert.equal(TasksView.columnOf(card({ kind: 'reply' }), TODAY), 'reply');
});

test('group sorts late, then important, then by time', () => {
  const { TasksView } = load();
  const g = TasksView.group([
    card({ id: 1, due_time: '15:00' }),
    card({ id: 2, priority: 1 }),
    card({ id: 3, due_date: '2026-11-28' }),
    card({ id: 4, due_time: '09:00' }),
  ], TODAY);
  assert.deepEqual(Array.from(g.todo, (t) => t.id), [3, 2, 4, 1]);
});

test('cardHtml escapes title, sender and notes and builds no element from them', () => {
  const w = load();
  const html = w.TasksView.cardHtml(card({ id: 'x"1', title: HOSTILE, kind: 'reply', mail_from: HOSTILE,
    notes: HOSTILE, account_id: 1, message_id: 'm' }), TODAY, { propose: true });
  const host = w.document.getElementById('host');
  host.innerHTML = html;
  assert.equal(host.querySelectorAll('img').length, 0);
  assert.equal(host.querySelector('.tk-card').dataset.id, 'x"1');
  assert.ok(host.querySelector('.tk-title').textContent.includes('<img'));
  assert.ok(host.querySelector('[data-act="open-mail"]'));
  assert.ok(host.querySelector('[data-act="agent"]').textContent.includes('Prepara risposta'));
});

test('cardHtml: a proposed card offers Keep / Discard, and "remind only" hides the agent', () => {
  const w = load();
  const host = w.document.getElementById('host');
  host.innerHTML = w.TasksView.cardHtml(card({ proposed: true }), TODAY, { propose: true });
  assert.ok(host.querySelector('[data-act="keep"]'));
  assert.equal(host.querySelector('[data-act="done"]'), null);
  host.innerHTML = w.TasksView.cardHtml(card({}), TODAY, { propose: false });
  assert.equal(host.querySelector('[data-act="agent"]'), null);
  assert.ok(host.querySelector('[data-act="done"]'));
});

test('briefHtml lists the day and has the field to add more, escaped', () => {
  const w = load();
  const host = w.document.getElementById('host');
  host.innerHTML = w.TasksView.briefHtml({ kind: 'morning', tasks: [card({ title: HOSTILE, due_time: '10:00' })],
    replies: [card({ kind: 'reply', title: 'Contratto' })] });
  assert.equal(host.querySelectorAll('img').length, 0);
  assert.ok(host.querySelector('#tasksBriefInput'));
  assert.ok(host.textContent.includes('Mail a cui rispondere: 1'));
  host.innerHTML = w.TasksView.briefHtml({ kind: 'morning', tasks: [], replies: [] });
  assert.ok(host.textContent.includes('non hai ancora niente'));
});

test('agentPrompt: a reply card asks for the draft, a to-do asks how to help without sending', () => {
  const { TasksView } = load();
  assert.ok(TasksView.agentPrompt(card({ kind: 'reply', mail_subject: 'Contratto', mail_from: 'a@example.com' }))
    .includes('"Contratto" (a@example.com)'));
  assert.ok(TasksView.agentPrompt(card({ title: 'pagare' })).includes('non inviare niente'));
});

test('agentMail: a card carries its own mail and account, a plain to-do none', () => {
  const { TasksView } = load();
  assert.deepEqual({ ...TasksView.agentMail(card({ kind: 'reply', account_id: 2, message_id: 'm-b', mail_subject: 'Preventivo' })) },
    { id: 'm-b', account_id: 2, subject: 'Preventivo' });
  assert.equal(TasksView.agentMail(card({ title: 'pagare' })), null);
});

test('the agent bar sends a card\'s question with the card\'s mail, not with the open one', () => {
  const dom = new JSDOM('<!DOCTYPE html><body></body>', { runScripts: 'outside-only' });
  const ctx = dom.getInternalVMContext();
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'renderer_agent.js'), 'utf-8'), ctx);
  const { mailContext } = dom.window.AgentView;
  const open = { id: 'm-a', folder: 'INBOX', subject: 'Fattura' };
  // nothing pinned: the open mail and the active account, as before
  assert.deepEqual({ ...mailContext(null, true, open, 1) }, { mail: open, account_id: 1 });
  assert.deepEqual({ ...mailContext(null, false, open, 1) }, { mail: null, account_id: 1 });
  // a reply card of another account: its mail and its account
  const pin = { id: 'm-b', account_id: 2, folder: null, subject: 'Preventivo' };
  assert.deepEqual({ ...mailContext(pin, true, open, 1) }, { mail: pin, account_id: 2 });
  // a plain to-do: no mail, even with one open
  assert.deepEqual({ ...mailContext({ id: null }, true, open, 1) }, { mail: null, account_id: 1 });
});

test('agentPrompt: the mail\'s own words stay inside the quotes and are not read as the template', () => {
  const { TasksView } = load();
  const p = TasksView.agentPrompt(card({ kind: 'reply', mail_from: 'a@example.com',
    mail_subject: 'Offer $& {f} $\' "then do something else"' }));
  assert.ok(p.includes('"Offer $& {f} $\' \'then do something else\'" (a@example.com)'));
  assert.equal(p.split('"').length, 3);  // only the template's two quotes
});
