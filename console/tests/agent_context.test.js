// The agent bar (renderer_agent.js) driven as the user drives it: which
// mail and which account a question goes out with, when the question came
// from a card of the board and when a request is sent again after a sign-in.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { JSDOM } = require('jsdom');

const tick = () => new Promise((r) => setTimeout(r, 5));

async function load() {
  const dom = new JSDOM(`<!DOCTYPE html><body>
    <div id="mailDetail"></div>
    <div id="agentBar"><div id="agentThread"></div>
      <div id="agentChip" hidden><span id="agentChipText"></span><button id="agentChipX"></button></div>
      <textarea id="agentInput"></textarea>
      <button id="agentSend"></button><button id="agentClear"></button></div>
  </body>`, { runScripts: 'outside-only', url: 'http://localhost/' });
  const w = dom.window;
  const sent = [];
  const api = {
    signedOut: false,
    sent,
    agentCommand: async (body) => {
      sent.push(body);
      if (api.signedOut) throw Object.assign(new Error('sign in'), { code: 'agent_login' });
      return { answer: 'ok', approvals: [] };
    },
    claudeLoginStart: async () => ({ logged_in: true }),
    claudeLoginStatus: async () => ({ logged_in: true }),
  };
  w.electronAPI = api;
  const ctx = dom.getInternalVMContext();
  vm.runInContext('var activeAccountId = 1;', ctx);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'renderer_agent.js'), 'utf-8'), ctx);
  const $ = (id) => w.document.getElementById(id);
  await tick();  // the bar binds its buttons once the document is ready
  return {
    w, api, $,
    // the pane shows another mail, as renderer_mail.openMail does
    openMail: async (id, subject) => {
      w._currentMailId = id;
      w._currentMailFolder = 'INBOX';
      $('mailDetail').innerHTML = '<div class="mail-detail-subject"></div>';
      $('mailDetail').firstChild.textContent = subject;
      await tick();
    },
    type: (text) => {
      $('agentInput').value = text;
      $('agentInput').dispatchEvent(new w.Event('input'));
    },
    send: async () => { $('agentSend').click(); await tick(); },
  };
}

test('a card\'s question keeps the card\'s mail when another mail is opened before sending', async () => {
  const { w, api, $, openMail, type, send } = await load();
  await openMail('m-a', 'Fattura');
  w.AgentBar.ask('Prepare the reply to "Preventivo"', { id: 'm-b', account_id: 2, subject: 'Preventivo' });
  assert.equal($('agentChipText').textContent, 'Preventivo');
  await openMail('m-c', 'Newsletter');
  assert.equal($('agentChipText').textContent, 'Preventivo');
  await send();
  assert.equal(api.sent[0].mail_id, 'm-b');
  assert.equal(api.sent[0].account_id, 2);
  // sent: the next question is about the mail in the pane again
  assert.equal($('agentChipText').textContent, 'Newsletter');
  type('and this one?');
  await send();
  assert.equal(api.sent[1].mail_id, 'm-c');
  assert.equal(api.sent[1].account_id, 1);
});

test('a plain to-do goes out with no mail, and an emptied box drops the pinned mail', async () => {
  const { w, api, $, openMail, type, send } = await load();
  await openMail('m-a', 'Fattura');
  w.AgentBar.ask('I have to pay the rent', null);
  assert.equal($('agentChip').hidden, true);
  await send();
  assert.equal(api.sent[0].mail_id, null);
  w.AgentBar.ask('Prepare the reply to "Preventivo"', { id: 'm-b', account_id: 2, subject: 'Preventivo' });
  type('');
  assert.equal($('agentChipText').textContent, 'Fattura');
  type('summarize this mail');
  await send();
  assert.equal(api.sent[1].mail_id, 'm-a');
  assert.equal(api.sent[1].account_id, 1);
});

test('a request sent again after the sign-in keeps its own mail and account', async () => {
  const { w, api, $, send } = await load();
  api.signedOut = true;
  w.AgentBar.ask('question A', { id: 'm-a', account_id: 2, subject: 'A' });
  await send();
  w.AgentBar.ask('question B', { id: 'm-b', account_id: 3, subject: 'B' });
  await send();
  const logins = $('agentThread').querySelectorAll('[data-act="claude-login"]');
  assert.equal(logins.length, 2);
  api.signedOut = false;
  logins[0].click();  // the sign-in of question A
  await tick();
  await tick();
  const again = api.sent[api.sent.length - 1];
  assert.equal(api.sent.length, 3);
  assert.equal(again.question, 'question A');
  assert.equal(again.mail_id, 'm-a');
  assert.equal(again.account_id, 2);
});

test('the bar follows the board: it moves under it, and a question typed there has no mail', async () => {
  const dom = new JSDOM(`<!DOCTYPE html><body>
    <div class="view active" id="view-mail"><div id="detailCol"><div id="mailDetail"></div>
      <div id="agentBar"><div id="agentThread"></div>
        <div id="agentChip" hidden><span id="agentChipText"></span><button id="agentChipX"></button></div>
        <textarea id="agentInput"></textarea>
        <button id="agentSend"></button><button id="agentClear"></button></div></div></div>
    <div class="view" id="view-tasks"><div class="auto-wrap">
      <input id="tasksQuickInput"/><div id="tasksBoard"></div>
      <div id="tasksLaterWrap" hidden><div id="tasksLater"></div></div></div></div>
  </body>`, { runScripts: 'outside-only', url: 'http://localhost/' });
  const w = dom.window;
  const sent = [];
  w.electronAPI = { agentCommand: async (body) => { sent.push(body); return { answer: 'ok', approvals: [] }; } };
  const fetched = [];
  w.fetch = async (url) => { fetched.push(String(url)); return { ok: true, json: async () => ({ tasks: [], settings: {} }) }; };
  const ctx = dom.getInternalVMContext();
  vm.runInContext(`var activeAccountId = 1;
    function byId(id){ return document.getElementById(id); }
    function esc(v){ return String(v == null ? '' : v); }
    function T(k, it){ return it; }`, ctx);
  for (const f of ['renderer_agent.js', 'renderer_tasks.js']) {
    vm.runInContext(fs.readFileSync(path.join(__dirname, '..', f), 'utf-8'), ctx);
  }
  const $ = (id) => w.document.getElementById(id);
  const show = async (id) => {
    w.document.querySelectorAll('.view').forEach((v) => v.classList.toggle('active', v.id === id));
    await tick();
  };
  const ask = async (text) => {
    $('agentInput').value = text;
    $('agentInput').dispatchEvent(new w.Event('input'));
    $('agentSend').click();
    await tick();
  };
  await tick();
  w._currentMailId = 'm-a';
  $('mailDetail').innerHTML = '<div class="mail-detail-subject">Fattura</div>';
  await tick();
  assert.equal($('agentBar').parentElement.id, 'detailCol');
  assert.equal($('agentChip').hidden, false);

  await show('view-tasks');
  assert.equal($('agentBar').parentElement, $('view-tasks').querySelector('.auto-wrap'));
  assert.equal($('agentChip').hidden, true);  // the mail in the pane is not in front
  await ask('what is left for today?');
  assert.equal(sent[0].mail_id, null);
  // the agent may have written a card: the board reads its cards again
  assert.ok(fetched.some((u) => u.endsWith('/tasks?opened=1')));

  await show('view-mail');
  assert.equal($('agentBar').parentElement.id, 'detailCol');
  assert.equal($('agentBar').nextElementSibling, null);  // back under the mail
  assert.equal($('agentThread').children.length > 0, true);  // with its thread
  await ask('and this mail?');
  assert.equal(sent[1].mail_id, 'm-a');
  w.close();
});
