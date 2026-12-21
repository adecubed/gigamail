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
      <div class="agent-input">
      <div id="agentChip" hidden><span id="agentChipText"></span><button id="agentChipX"></button></div>
      <div id="agentFiles" hidden></div>
      <button id="agentAttach"></button>
      <textarea id="agentInput"></textarea>
      <button id="agentSend"></button><button id="agentClear"></button></div></div>
  </body>`, { runScripts: 'outside-only', url: 'http://localhost/' });
  const w = dom.window;
  const sent = [];
  const api = {
    signedOut: false,
    sent,
    picked: [],
    pickFiles: async () => api.picked,
    pathForFile: (f) => f.path || '',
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

test('a card\'s button sends its question at once, with the card\'s mail', async () => {
  const { w, api, $, openMail } = await load();
  await openMail('m-a', 'Offerta');
  w.AgentBar.askNow('Prepare the reply to "Preventivo"', { id: 'm-b', account_id: 2, subject: 'Preventivo' });
  await tick();
  assert.equal(api.sent.length, 1, 'no Enter needed');
  assert.equal(api.sent[0].question, 'Prepare the reply to "Preventivo"');
  assert.equal(api.sent[0].mail_id, 'm-b');
  assert.equal(api.sent[0].account_id, 2);
  assert.equal($('agentInput').value, '', 'the box is free again');
  assert.match($('agentThread').textContent, /Prepare the reply to "Preventivo"/);

  w.AgentBar.askNow('I have to pay the rent', null);
  await tick();
  assert.equal(api.sent[1].mail_id, null, 'a plain to-do goes out with no mail');
});

test('a card\'s button pressed while the agent is working leaves the question in the box', async () => {
  const { w, api, $ } = await load();
  let release;
  api.agentCommand = (body) => { api.sent.push(body); return new Promise((r) => { release = () => r({ answer: 'ok', approvals: [] }); }); };
  w.AgentBar.askNow('first', null);
  await tick();
  w.AgentBar.askNow('second', null);
  await tick();
  assert.equal(api.sent.length, 1);
  assert.equal($('agentInput').value, 'second', 'kept for the user to send');
  release();
  await tick();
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

// ── files attached to a question ───────────────────────────────────────────

async function attach(h, paths) {
  h.api.picked = paths;
  h.$('agentAttach').click();
  await tick();
}

test('files picked with the paperclip go out with the question, once', async () => {
  const h = await load();
  await attach(h, ['C:\\Docs\\plan-a.pdf', 'C:\\Docs\\plan-b.pdf']);
  await attach(h, ['C:\\Docs\\plan-b.pdf']);   // picked twice: one chip
  const names = [...h.$('agentFiles').querySelectorAll('.agent-file-name')].map((n) => n.textContent);
  assert.deepEqual(names, ['plan-a.pdf', 'plan-b.pdf']);
  assert.equal(h.$('agentFiles').hidden, false);
  h.type('send the two plans to mario.rossi@example.com');
  await h.send();
  assert.deepEqual([...h.api.sent[0].files], ['C:\\Docs\\plan-a.pdf', 'C:\\Docs\\plan-b.pdf']);
  // the question shows what went with it, and the box is empty again
  assert.match(h.$('agentThread').querySelector('.agent-msg.user').textContent, /plan-a\.pdf, plan-b\.pdf/);
  assert.equal(h.$('agentFiles').hidden, true);
  h.type('and now?');
  await h.send();
  assert.deepEqual([...h.api.sent[1].files], []);
  // the history of the next request has the names, never the paths
  assert.match(h.api.sent[1].history[0].text, /\[Files attached to that request: plan-a\.pdf, plan-b\.pdf\]/);
  assert.doesNotMatch(JSON.stringify(h.api.sent[1]), /Docs/);
  assert.doesNotMatch(h.w.localStorage.getItem('gm-agent-thread-v1'), /Docs/);
});

test('a chip\'s × takes that file off the question', async () => {
  const h = await load();
  await attach(h, ['C:\\Docs\\plan-a.pdf', 'C:\\Docs\\plan-b.pdf']);
  h.$('agentFiles').querySelector('[data-file="0"]').click();
  h.type('send it');
  await h.send();
  assert.deepEqual([...h.api.sent[0].files], ['C:\\Docs\\plan-b.pdf']);
});

test('a file dropped on the box is attached by its path; one with no path is not', async () => {
  const h = await load();
  const box = h.$('agentInput').closest('.agent-input');
  const drop = (types, list) => {
    const ev = new h.w.Event('drop', { bubbles: true, cancelable: true });
    ev.dataTransfer = { types, files: list };
    box.dispatchEvent(ev);
    return ev;
  };
  assert.equal(drop(['Files'], [{ path: 'C:\\Docs\\plan-a.pdf' }, { path: '' }]).defaultPrevented, true);
  // text dragged in is not a file: the box takes it as text, as before
  assert.equal(drop(['text/plain'], []).defaultPrevented, false);
  h.type('send it');
  await h.send();
  assert.deepEqual([...h.api.sent[0].files], ['C:\\Docs\\plan-a.pdf']);
  assert.ok(h.$('agentThread').querySelector('.agent-msg.note'));
});

test('a request sent again after the sign-in keeps its own files', async () => {
  const h = await load();
  h.api.signedOut = true;
  await attach(h, ['C:\\Docs\\plan-a.pdf']);
  h.type('send the plan');
  await h.send();
  await attach(h, ['C:\\Docs\\other.pdf']);   // for the next question, not this one
  h.api.signedOut = false;
  h.$('agentThread').querySelector('[data-act="claude-login"]').click();
  await tick();
  await tick();
  const again = h.api.sent[h.api.sent.length - 1];
  assert.equal(again.question, 'send the plan');
  assert.deepEqual([...again.files], ['C:\\Docs\\plan-a.pdf']);
  assert.equal(h.$('agentFiles').querySelectorAll('.agent-file').length, 1);
});

test('mergeFiles stops at twenty files and says so', async () => {
  const h = await load();
  const many = Array.from({ length: 25 }, (_v, i) => `C:\\Docs\\f${i}.pdf`);
  const r = h.w.AgentView.mergeFiles([], many);
  assert.equal(r.files.length, 20);
  assert.equal(r.dropped, true);
  assert.equal(h.w.AgentView.mergeFiles(['a'], ['a', '', null]).dropped, false);
});

test('a question goes out with the mails of the conversation still waiting for approval', async () => {
  const { api, $, type, send } = await load();
  const answer = api.agentCommand;
  api.agentCommand = async (body) => {
    await answer(body);
    return api.sent.length === 1
      ? { answer: 'A mail is waiting.', approvals: [{ request_id: 'req_0a1b2c3d4e', tool: 'send_mail',
        subject: 'Visit', to: 'mario.rossi@example.com', body: 'At 16:00.' }] }
      : { answer: 'ok', approvals: [] };
  };
  api.rejectRequest = async () => ({ status: 'rejected' });
  type('write to Mario about the visit');
  await send();
  assert.deepEqual([...api.sent[0].waiting], [], 'nothing waiting at the first question');
  type('make it 17:00');
  await send();
  assert.deepEqual([...api.sent[1].waiting], ['req_0a1b2c3d4e']);

  // decided: no longer offered to the agent as the mail to correct
  $('agentThread').querySelector('[data-act="reject"]').click();
  await tick();
  type('thanks');
  await send();
  assert.deepEqual([...api.sent[2].waiting], []);
});

test('the card of a mail the agent prepared shows what the checks found, as text', async () => {
  const { api, $, type, send } = await load();
  const answer = api.agentCommand;
  api.agentCommand = async (body) => {
    await answer(body);
    return { answer: 'A mail is waiting.', approvals: [{ request_id: 'req_0a1b2c3d4e', tool: 'send_mail',
      subject: 'Price', to: 'mario.rossi@example.com', body: 'It costs € 1.200.',
      warnings: ['Figures I cannot find: € 1.200.', '<img src=x onerror="alert(1)"> second'] }] };
  };
  type('write the price to Mario');
  await send();
  const warns = [...$('agentThread').querySelectorAll('.agent-appr-warn')];
  assert.deepEqual(warns.map((w) => w.textContent),
    ['Figures I cannot find: € 1.200.', '<img src=x onerror="alert(1)"> second']);
  assert.equal($('agentThread').querySelectorAll('.agent-appr-warn img').length, 0);
  // above the buttons, so it is read before approving
  const card = warns[0].parentElement;
  const kids = [...card.children];
  assert.ok(kids.indexOf(warns[0]) < kids.indexOf(card.querySelector('.agent-appr-actions')));
});

test('a card with no warning shows none', async () => {
  const { api, $, type, send } = await load();
  const answer = api.agentCommand;
  api.agentCommand = async (body) => {
    await answer(body);
    return { answer: 'A mail is waiting.', approvals: [{ request_id: 'req_0a1b2c3d4f', tool: 'send_mail',
      subject: 'Hello', to: 'mario.rossi@example.com', body: 'Thank you.' }] };
  };
  type('thank Mario');
  await send();
  assert.equal($('agentThread').querySelectorAll('.agent-appr-warn').length, 0);
  assert.equal($('agentThread').querySelectorAll('.agent-appr-actions button').length, 3);
});
