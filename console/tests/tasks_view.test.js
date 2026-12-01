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

test('moveOptions: tomorrow, and next Monday unless that is tomorrow', () => {
  const { TasksView } = load();
  const opts = (day) => [...TasksView.moveOptions(day)].map((o) => `${o.key} ${o.date}`);
  assert.deepEqual(opts('2026-11-30'), ['tomorrow 2026-12-01', 'monday 2026-12-07']);  // a Monday
  assert.deepEqual(opts('2026-12-04'), ['tomorrow 2026-12-05', 'monday 2026-12-07']);  // a Friday
  assert.deepEqual(opts('2026-12-06'), ['tomorrow 2026-12-07']);                       // a Sunday
  assert.deepEqual(opts('2026-12-31'), ['tomorrow 2027-01-01', 'monday 2027-01-04']);
});

test('cardHtml: an open card can be moved, a done or a proposed one cannot', () => {
  const w = load();
  const host = w.document.getElementById('host');
  const has = (over) => {
    host.innerHTML = w.TasksView.cardHtml(card(over), TODAY, {});
    return !!host.querySelector('[data-act="move"]');
  };
  assert.equal(has({}), true);
  assert.equal(has({ kind: 'reply' }), true);
  assert.equal(has({ status: 'done' }), false);
  assert.equal(has({ proposed: true }), false);
});

test('Move on a card: the day chosen is saved, and a card in progress leaves its column', async () => {
  const dom = new JSDOM(`<!DOCTYPE html><body>
    <div class="view active" id="view-tasks"><input id="tasksQuickInput"/>
      <div id="tasksBoard"><div id="tasksCol-todo"></div><div id="tasksCol-doing"></div>
        <div id="tasksCol-reply"></div><div id="tasksCol-done"></div></div>
      <div id="tasksLaterWrap" hidden><div id="tasksLater"><div id="tasksCol-later"></div></div></div></div>
  </body>`, { runScripts: 'outside-only', url: 'http://localhost/' });
  const w = dom.window;
  const patches = [];
  let tasks = [];
  w.fetch = async (url, opts) => {
    if (opts && opts.method === 'PATCH') patches.push({ url: String(url), body: JSON.parse(opts.body) });
    return { ok: true, json: async () => ({ tasks, settings: {} }) };
  };
  const ctx = dom.getInternalVMContext();
  vm.runInContext(`function byId(id){ return document.getElementById(id); }
    function esc(v){ return String(v == null ? '' : v); }
    function T(k, it){ return it; }`, ctx);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'renderer_tasks.js'), 'utf-8'), ctx);
  const wait = () => new Promise((r) => setTimeout(r, 5));
  const day = w.TasksView.todayIso();
  const [tomorrow] = w.TasksView.moveOptions(day);
  tasks = [card({ id: 7, due_date: day }), card({ id: 8, due_date: day, status: 'doing' })];
  await w.TasksBoard.reload();
  const cardEl = (id) => w.document.querySelector(`.tk-card[data-id="${id}"]`);

  // the button opens the choices under the card, a second click closes them
  cardEl(7).querySelector('[data-act="move"]').click();
  assert.ok(cardEl(7).querySelector('.tk-move'));
  cardEl(7).querySelector('[data-act="move"]').click();
  assert.equal(cardEl(7).querySelector('.tk-move'), null);

  cardEl(7).querySelector('[data-act="move"]').click();
  cardEl(7).querySelector('[data-act="move-to"]').click();
  await wait();
  assert.deepEqual(patches[0], { url: 'http://127.0.0.1:8002/tasks/7', body: { due_date: tomorrow.date } });

  // another day from the date field, on a card in progress
  cardEl(8).querySelector('[data-act="move"]').click();
  const field = cardEl(8).querySelector('.tk-move-day');
  field.value = '2099-01-15';
  field.dispatchEvent(new w.Event('change', { bubbles: true }));
  await wait();
  assert.deepEqual(patches[1].body, { due_date: '2099-01-15', status: 'todo' });

  // an emptied date field saves nothing
  cardEl(8).querySelector('[data-act="move"]').click();
  const empty = cardEl(8).querySelector('.tk-move-day');
  empty.value = '';
  empty.dispatchEvent(new w.Event('change', { bubbles: true }));
  await wait();
  assert.equal(patches.length, 2);
});
