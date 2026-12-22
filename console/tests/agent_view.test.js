// Unit tests of renderer_agent.js (window.AgentView): the mails the agent
// mentions become links that open the mail.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { JSDOM } = require('jsdom');

const BAR = `
  <div id="agentBar"><div id="agentThread"></div>
    <div id="agentChip" hidden><span id="agentChipText"></span><button id="agentChipX"></button></div>
    <textarea id="agentInput"></textarea><button id="agentSend"></button><button id="agentClear"></button>
  </div>
  <div id="mailDetail"></div>`;

function load({ activeAccount = 6, group = null } = {}) {
  const dom = new JSDOM(`<!DOCTYPE html><body>${BAR}</body>`, { runScripts: 'outside-only' });
  const w = dom.window;
  const calls = { pane: [], window: [] };
  w.activeAccountId = activeAccount;
  w.activeGroup = group;
  w.openMail = (id, folder) => calls.pane.push({ id, folder });
  w.electronAPI = {
    agentCommand: async () => ({ answer: '' }),
    // the page builds `data` in its own realm: copy it to compare it here
    openMailWindow: (data) => calls.window.push({ ...data }),
  };
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'renderer_agent.js'), 'utf-8'),
    dom.getInternalVMContext());
  return { w, calls };
}

// The script hooks its click handler on DOMContentLoaded, which JSDOM fires
// just after construction.
function ready(w) {
  if (w.document.readyState !== 'loading') return Promise.resolve();
  return new Promise((r) => w.document.addEventListener('DOMContentLoaded', () => r(), { once: true }));
}

function render(w, text) {
  const th = w.document.getElementById('agentThread');
  th.innerHTML = w.AgentView.formatAnswer(text);
  return th;
}

test('a mail link becomes a clickable link with account, id and folder', () => {
  const { w } = load();
  const th = render(w, '- [Invoice March](gigamail://mail/6/arch-123?folder=INBOX) from Mario');
  const a = th.querySelector('a.agent-mail-link');
  assert.ok(a);
  assert.equal(a.textContent, 'Invoice March');
  assert.equal(a.dataset.account, '6');
  assert.equal(a.dataset.id, 'arch-123');
  assert.equal(a.dataset.folder, 'INBOX');
  assert.ok(th.textContent.includes('from Mario'));
});

test('ids with slashes and padding survive, folder is optional', () => {
  const { w } = load();
  const th = render(w, '[Hello](gigamail://mail/2/AAMk/x+y==)');
  const a = th.querySelector('a.agent-mail-link');
  assert.equal(a.dataset.id, 'AAMk/x+y==');
  assert.equal(a.dataset.folder, '');
});

test('the subject is escaped: markup in it does not run', () => {
  const { w } = load();
  const th = render(w, '[<img src=x onerror="window.__xss=1">](gigamail://mail/6/42)');
  assert.equal(th.querySelectorAll('img').length, 0);
  assert.ok(th.querySelector('a.agent-mail-link').textContent.includes('<img'));
});

test('other links stay plain text: only the gigamail://mail scheme is clickable', () => {
  const { w } = load();
  const th = render(w, '[pay here](https://evil.example.com) and [x](javascript:alert(1))');
  assert.equal(th.querySelectorAll('a').length, 0);
  assert.ok(th.textContent.includes('https://evil.example.com'));
});

test('bold and line breaks still work around a link', () => {
  const { w } = load();
  const th = render(w, '**Found:**\n[A](gigamail://mail/6/1)');
  assert.ok(th.querySelector('strong'));
  assert.ok(th.querySelector('br'));
  assert.ok(th.querySelector('a.agent-mail-link'));
});

test('click on a mail of the account on screen opens it in the reading pane', async () => {
  const { w, calls } = load({ activeAccount: 6 });
  await ready(w);
  const th = render(w, '[A](gigamail://mail/6/arch-9?folder=Posta%20inviata)');
  th.querySelector('a').dispatchEvent(new w.MouseEvent('click', { bubbles: true, cancelable: true }));
  assert.deepEqual(calls.pane, [{ id: 'arch-9', folder: 'Posta inviata' }]);
  assert.equal(calls.window.length, 0);
});

test('click on a mail of another account opens its own window for that account', async () => {
  const { w, calls } = load({ activeAccount: 1 });
  await ready(w);
  const th = render(w, '[A](gigamail://mail/6/77?folder=INBOX)');
  th.querySelector('a').dispatchEvent(new w.MouseEvent('click', { bubbles: true, cancelable: true }));
  assert.equal(calls.pane.length, 0);
  assert.deepEqual(calls.window, [{ id: '77', folder: 'INBOX', account_id: 6 }]);
});

test('the confirmation after an approval carries the request it came from', async () => {
  const { w } = load();
  const sent = [];
  w.electronAPI.agentCommand = async () => ({
    answer: 'Waiting for you.', approvals: [{ request_id: 'req_1', tool: 'reply_mail', subject: 'Re: Visit' }] });
  w.electronAPI.approveRequest = async () => ({ ok: true });
  w.electronAPI.agentComplete = async (body) => { sent.push({ ...body }); return { answer: 'Hecho.', status: 'executed' }; };
  await ready(w);
  const ta = w.document.getElementById('agentInput');
  ta.value = 'responde a Anna que vale';
  ta.dispatchEvent(new w.Event('input'));
  w.document.getElementById('agentSend').click();
  await new Promise((r) => setTimeout(r, 20));
  w.document.querySelector('[data-act="approve"]').click();
  await new Promise((r) => setTimeout(r, 20));
  assert.equal(sent.length, 1);
  assert.equal(sent[0].request_id, 'req_1');
  assert.equal(sent[0].question, 'responde a Anna que vale');
});

test('the approval card shows the recipient and the full text to approve', async () => {
  const { w } = load();
  w.electronAPI.agentCommand = async () => ({
    answer: 'Ready.', approvals: [{ request_id: 'req_2', tool: 'reply_mail', subject: 'Re: Info',
      summary: 'to=bruna@example.com', to: 'bruna@example.com', body: 'Consegna <primavera 2028>.\nGrazie.' }] });
  await ready(w);
  const ta = w.document.getElementById('agentInput');
  ta.value = 'rispondi a Bruna';
  ta.dispatchEvent(new w.Event('input'));
  w.document.getElementById('agentSend').click();
  await new Promise((r) => setTimeout(r, 20));
  const card = w.document.querySelector('.agent-msg.approval');
  assert.match(card.textContent, /bruna@example\.com/);
  const pre = card.querySelector('.agent-appr-body pre');
  assert.equal(pre.textContent, 'Consegna <primavera 2028>.\nGrazie.');
  assert.equal(card.querySelectorAll('.agent-appr-sum').length, 1);
});

async function ruleCardFor(approval) {
  const { w } = load();
  w.electronAPI.agentCommand = async () => ({ answer: 'Ready.', approvals: [approval] });
  await ready(w);
  const ta = w.document.getElementById('agentInput');
  ta.value = 'x';
  ta.dispatchEvent(new w.Event('input'));
  w.document.getElementById('agentSend').click();
  await new Promise((r) => setTimeout(r, 20));
  return w.document.querySelector('.agent-msg.approval');
}

test('a card for a mail has Edit and no Hello line', async () => {
  const card = await ruleCardFor({ request_id: 'req_m', tool: 'send_mail', subject: 'Hi', editable: true, verified: false });
  assert.ok(card.querySelector('[data-act="edit"]'));
  assert.equal(card.querySelector('.agent-appr-hello'), null);
});

test('a card for a rule has no Edit and says approving asks for Hello', async () => {
  const card = await ruleCardFor({ request_id: 'req_r', tool: 'create_rule', subject: 'New rule', editable: false, verified: true });
  assert.equal(card.querySelector('[data-act="edit"]'), null);
  assert.ok(card.querySelector('[data-act="approve"]') && card.querySelector('[data-act="reject"]'));
  assert.match(card.querySelector('.agent-appr-hello').textContent, /Windows Hello/);
});

test('a card for an identity change has no Edit, shows the whole text and a Hello line that does not say rule', async () => {
  const before = 'Before:\n  | ' + 'x'.repeat(4000);
  const body = 'Who I am\n' + before + '\nAfter:\n  | ' + 'y'.repeat(4000) + '\nLAST-LINE';
  assert.ok(body.length > 8000);
  const card = await ruleCardFor({ request_id: 'req_i', tool: 'update_identity', subject: 'Change the identity of info@example.com', editable: false, verified: true, body });
  assert.equal(card.querySelector('[data-act="edit"]'), null);
  assert.ok(card.querySelector('[data-act="approve"]') && card.querySelector('[data-act="reject"]'));
  assert.equal(card.querySelector('.agent-appr-body pre').textContent, body);
  const hello = card.querySelector('.agent-appr-hello').textContent;
  assert.match(hello, /Windows Hello/);
  assert.doesNotMatch(hello, /regola|rule/i);
});

test('a card for a PC file search shows its whole text, has no Edit and no Hello line', async () => {
  const body = 'Words: invoice 2026\nSearches in: C:/Users/mario/Documents\n' + 'Always left out: ' + 'x'.repeat(2500) + '\nNo search starts until you approve.';
  const card = await ruleCardFor({ request_id: 'req_f', tool: 'search_files', subject: 'Search the PC files: «invoice 2026»', editable: false, verified: false, body });
  assert.equal(card.querySelector('[data-act="edit"]'), null);
  assert.ok(card.querySelector('[data-act="approve"]') && card.querySelector('[data-act="reject"]'));
  assert.equal(card.querySelector('.agent-appr-body pre').textContent, body);
  assert.equal(card.querySelector('.agent-appr-hello'), null, 'a click approves it: no OS check is announced');
});

test('a card for deleting a rule has no Edit and no Hello line', async () => {
  const card = await ruleCardFor({ request_id: 'req_d', tool: 'delete_rule', subject: 'Delete rule', editable: false, verified: false });
  assert.equal(card.querySelector('[data-act="edit"]'), null);
  assert.equal(card.querySelector('.agent-appr-hello'), null);
});

test('a card restored after a restart keeps its buttons; an entry saved before the fields existed stays editable', async () => {
  const dom = new JSDOM(`<!DOCTYPE html><body>${BAR}</body>`, { runScripts: 'outside-only', url: 'http://localhost/' });
  const w = dom.window;
  const entry = (id, a) => ({ k: 'appr', a: { request_id: id, tool: 't', subject: 's', summary: '', to: '', body: '', attachments: [], ...a }, q: '', s: 'pending' });
  w.localStorage.setItem('gm-agent-thread-v1', JSON.stringify({ history: [], log: [
    entry('req_r', { editable: false, verified: true }),
    entry('req_old', {}),
  ] }));
  w.electronAPI = { agentCommand: async () => ({ answer: '' }) };
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'renderer_agent.js'), 'utf-8'), dom.getInternalVMContext());
  await ready(w);
  const rule = w.document.querySelector('[data-request-id="req_r"]');
  const old = w.document.querySelector('[data-request-id="req_old"]');
  assert.ok(rule && old);
  assert.equal(rule.querySelector('[data-act="edit"]'), null);
  assert.ok(rule.querySelector('.agent-appr-hello'));
  assert.ok(old.querySelector('[data-act="edit"]'));
  assert.equal(old.querySelector('.agent-appr-hello'), null);
});

test('in a merged view of several accounts the mail opens in its own window', async () => {
  const { w, calls } = load({ activeAccount: 6, group: 'g1' });
  await ready(w);
  const th = render(w, '[A](gigamail://mail/6/77)');
  th.querySelector('a').dispatchEvent(new w.MouseEvent('click', { bubbles: true, cancelable: true }));
  assert.equal(calls.pane.length, 0);
  assert.deepEqual(calls.window, [{ id: '77', folder: null, account_id: 6 }]);
});

test('when the backend already executed the approved request, the agent is not called again', async () => {
  const { w } = load();
  let completed = 0;
  w.electronAPI.agentCommand = async () => ({
    answer: 'Waiting.', approvals: [{ request_id: 'req_9', tool: 'send_mail', subject: 'Offer' }] });
  w.electronAPI.approveRequest = async () => ({ success: true, status: 'executed', outcome: 'ok', completed_by: 'agent' });
  w.electronAPI.agentComplete = async () => { completed += 1; return { answer: 'x', status: 'executed' }; };
  await ready(w);
  const ta = w.document.getElementById('agentInput');
  ta.value = 'send the offer';
  ta.dispatchEvent(new w.Event('input'));
  w.document.getElementById('agentSend').click();
  await new Promise((r) => setTimeout(r, 20));
  w.document.querySelector('[data-act="approve"]').click();
  await new Promise((r) => setTimeout(r, 20));
  assert.equal(completed, 0);
  assert.ok(w.document.querySelector('.agent-msg.approval').classList.contains('approved'));
  assert.match(w.document.querySelector('.agent-appr-head').textContent, /eseguita/i);
});

// Claude Code lost its login: the bar offers the sign-in, and once the user
// has authorised it in the browser the question goes out again by itself.
function loginError() {
  const e = new Error("La sessione di Claude Code e' scaduta: accedi di nuovo per continuare.");
  e.code = 'agent_login';
  return e;
}

async function ask(w, text) {
  const ta = w.document.getElementById('agentInput');
  ta.value = text;
  ta.dispatchEvent(new w.Event('input'));
  w.document.getElementById('agentSend').click();
  await new Promise((r) => setTimeout(r, 20));
}

test('a lost Claude login offers the sign-in, then asks again by itself', async () => {
  const { w } = load();
  const asked = [];
  let started = 0;
  let polls = 0;
  w.electronAPI.agentCommand = async (body) => {
    asked.push(body.question);
    if (asked.length === 1) throw loginError();
    return { answer: 'Tre mail da Victor.' };
  };
  w.electronAPI.claudeLoginStart = async () => { started += 1; return { pending: true, logged_in: false, url: '' }; };
  w.electronAPI.claudeLoginStatus = async () => {
    polls += 1;
    return polls < 2 ? { pending: true, logged_in: false, url: '' } : { pending: false, logged_in: true, url: '' };
  };
  await ready(w);
  w.AgentView.LOGIN_POLL_MS = 5;
  await ask(w, 'riassumi le mail di victor');

  const btn = w.document.querySelector('[data-act="claude-login"]');
  assert.ok(btn, 'the error carries a sign-in button');
  btn.click();
  // Wait for the second request instead of a fixed delay: the sign-in polls
  // and the retry take longer on the slower CI runners (macOS Intel).
  for (let i = 0; i < 250 && !(asked.length === 2 && /Tre mail da Victor\./.test(w.document.getElementById('agentThread').textContent)); i++) {
    await new Promise((r) => setTimeout(r, 20));
  }
  assert.equal(started, 1);
  assert.deepEqual(asked, ['riassumi le mail di victor', 'riassumi le mail di victor']);
  assert.match(w.document.getElementById('agentThread').textContent, /Tre mail da Victor\./);
});

test('when the browser cannot hand the code back, the user pastes it in the bar', async () => {
  const { w } = load();
  const codes = [];
  w.electronAPI.agentCommand = async () => { throw loginError(); };
  w.electronAPI.claudeLoginStart = async () => ({ pending: true, logged_in: false, url: '' });
  w.electronAPI.claudeLoginStatus = async () => ({
    pending: true, logged_in: false, url: 'https://claude.com/cai/oauth/authorize?code=true&state=abc' });
  w.electronAPI.claudeLoginCode = async (code) => { codes.push(code); return { pending: false, logged_in: false, url: '' }; };
  await ready(w);
  w.AgentView.LOGIN_POLL_MS = 5;
  await ask(w, 'x');
  w.document.querySelector('[data-act="claude-login"]').click();
  await new Promise((r) => setTimeout(r, 60));

  const link = w.document.querySelector('.agent-login-url');
  assert.equal(link.getAttribute('href'), 'https://claude.com/cai/oauth/authorize?code=true&state=abc');
  w.document.querySelector('.agent-login-code input').value = '  abc#def  ';
  w.document.querySelector('[data-act="claude-login-code"]').click();
  await new Promise((r) => setTimeout(r, 20));
  assert.deepEqual(codes, ['abc#def']);
  w.document.getElementById('agentClear').click();   // ends the wait
  await new Promise((r) => setTimeout(r, 20));
});

test('only the claude.ai address is offered as a link', async () => {
  const { w } = load();
  w.electronAPI.agentCommand = async () => { throw loginError(); };
  w.electronAPI.claudeLoginStart = async () => ({ pending: true, logged_in: false, url: '' });
  w.electronAPI.claudeLoginStatus = async () => ({ pending: true, logged_in: false, url: 'https://evil.example.com/oauth/authorize?x' });
  await ready(w);
  w.AgentView.LOGIN_POLL_MS = 5;
  await ask(w, 'x');
  w.document.querySelector('[data-act="claude-login"]').click();
  await new Promise((r) => setTimeout(r, 60));
  assert.equal(w.document.querySelector('.agent-login-url'), null);
  w.document.getElementById('agentClear').click();
  await new Promise((r) => setTimeout(r, 20));
});

test('other errors keep their message and get no sign-in button', async () => {
  const { w } = load();
  w.electronAPI.agentCommand = async () => { throw new Error('Agente terminato con errore (1): rotto'); };
  await ready(w);
  await ask(w, 'x');
  assert.equal(w.document.querySelector('[data-act="claude-login"]'), null);
  assert.match(w.document.getElementById('agentThread').textContent, /rotto/);
});

// -- Edit on the approval card -------------------------------------------------
// The card in the chat offered only Approve and Reject: correcting the text
// meant going to the approvals page.

async function cardFor(w, body = 'Hello Anna') {
  w.electronAPI.agentCommand = async () => ({
    answer: 'Waiting for you.',
    approvals: [{ request_id: 'req_9', tool: 'reply_mail', subject: 'Re: Visit', body }] });
  await ready(w);
  const ta = w.document.getElementById('agentInput');
  ta.value = 'reply to Anna';
  ta.dispatchEvent(new w.Event('input'));
  w.document.getElementById('agentSend').click();
  await new Promise((r) => setTimeout(r, 20));
}

test('Edit on the card opens the request window in edit mode', async () => {
  const { w } = load();
  const opened = [];
  w.electronAPI.openApprovalWindow = (id, action) => opened.push([id, action]);
  await cardFor(w);
  w.document.querySelector('[data-act="edit"]').click();
  assert.deepEqual(opened, [['req_9', 'edit']]);
});

test('back in the console, the card shows the corrected text', async () => {
  const { w } = load();
  w.electronAPI.getRequest = async () => ({ status: 'pending', preview: { body: 'Hello Anna, see you at 5' } });
  await cardFor(w);
  w.dispatchEvent(new w.Event('focus'));
  await new Promise((r) => setTimeout(r, 20));
  assert.equal(w.document.querySelector('.agent-appr-body pre').textContent, 'Hello Anna, see you at 5');
  assert.ok(w.document.querySelector('[data-act="approve"]'), 'still to decide');
});

test('a request approved in its window is not offered again on the card', async () => {
  const { w } = load();
  w.electronAPI.getRequest = async () => ({ status: 'executed', execution_outcome: 'ok' });
  await cardFor(w);
  w.dispatchEvent(new w.Event('focus'));
  await new Promise((r) => setTimeout(r, 20));
  assert.equal(w.document.querySelector('[data-act="approve"]'), null);
  assert.equal(w.document.querySelector('[data-act="edit"]'), null);
});

test('a request rejected in its window reads as rejected', async () => {
  const { w } = load();
  w.electronAPI.getRequest = async () => ({ status: 'rejected' });
  await cardFor(w);
  w.dispatchEvent(new w.Event('focus'));
  await new Promise((r) => setTimeout(r, 20));
  assert.ok(w.document.querySelector('.rejected'));
});

test('a card for a request that cannot be edited shows a very long text whole, also after a restart', async () => {
  const long = 'Senders:\n' + Array.from({ length: 1500 }, (_, i) => `  • s${i}@example.com`).join('\n') + '\nLAST-LINE';
  assert.ok(long.length > 30000);
  const card = await ruleCardFor({ request_id: 'req_l', tool: 'update_rule', subject: 'Change rule', editable: false, verified: true, body: long });
  assert.equal(card.querySelector('.agent-appr-body pre').textContent, long);

  const dom = new JSDOM(`<!DOCTYPE html><body>${BAR}</body>`, { runScripts: 'outside-only', url: 'http://localhost/' });
  const w = dom.window;
  const saved = { request_id: 'req_l', tool: 'update_rule', subject: 's', summary: '', to: '', body: long, attachments: [], editable: false, verified: true };
  w.localStorage.setItem('gm-agent-thread-v1', JSON.stringify({ history: [], log: [{ k: 'appr', a: saved, q: '', s: 'pending' }] }));
  w.electronAPI = { agentCommand: async () => ({ answer: '' }) };
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'renderer_agent.js'), 'utf-8'), dom.getInternalVMContext());
  await ready(w);
  assert.equal(w.document.querySelector('[data-request-id="req_l"] .agent-appr-body pre').textContent, long);
  const stored = JSON.parse(w.localStorage.getItem('gm-agent-thread-v1') || '{"log":[]}');
  assert.ok(!stored.log.length || stored.log[0].a.body === long, 'the saved entry is not cut');
});

// An internet search runs while the approve call is open, up to two minutes:
// the card says so, keeps its buttons off and ends as done or failed.
const WEB_CARD = { request_id: 'req_w', tool: 'web_search', subject: 'Search the internet: «town hall hours»',
  editable: false, verified: false, body: 'town hall hours\nNo search starts until you approve.' };

async function askWithApproval(approval, approveRequest) {
  const { w } = load();
  w.electronAPI.agentCommand = async () => ({ answer: 'Ready.', approvals: [approval] });
  w.electronAPI.approveRequest = approveRequest;
  // after a search that ran, the agent reads the result and answers
  w.readBack = [];
  w.electronAPI.agentComplete = async (body) => {
    w.readBack.push({ ...body });
    return { answer: 'The town hall opens at 9.', status: 'executed', outcome: 'ok' };
  };
  await ready(w);
  await ask(w, 'search the town hall hours');
  return w;
}

test('a card for an internet search shows the whole question and no Edit', async () => {
  const card = await ruleCardFor(WEB_CARD);
  assert.equal(card.querySelector('[data-act="edit"]'), null);
  assert.equal(card.querySelector('.agent-appr-body pre').textContent, WEB_CARD.body);
  assert.equal(card.querySelector('.agent-appr-hello'), null, 'a click approves it: no OS check is announced');
});

test('approving an internet search shows that it is searching, with the buttons off, then done', async () => {
  let release;
  const held = new Promise((r) => { release = r; });
  const w = await askWithApproval(WEB_CARD, () => held);
  const card = w.document.querySelector('.agent-msg.approval');
  card.querySelector('[data-act="approve"]').click();
  await new Promise((r) => setTimeout(r, 20));
  const wait = card.querySelector('.agent-appr-wait');
  assert.ok(wait, 'a waiting line is shown');
  assert.match(wait.textContent, /Ricerca su internet in corso/);
  assert.doesNotMatch(wait.textContent, /Windows Hello/);
  assert.ok([...card.querySelectorAll('button')].every((b) => b.disabled), 'every button is off');
  release({ success: true, status: 'executed', outcome: 'ok' });
  await new Promise((r) => setTimeout(r, 20));
  assert.equal(card.querySelector('.agent-appr-wait'), null);
  assert.ok(card.classList.contains('approved'));
  assert.match(card.querySelector('.agent-appr-head').textContent, /eseguita/);
  // the search gave an answer: the agent reads it and says it in the bar
  assert.equal(w.readBack.length, 1);
  assert.equal(w.readBack[0].request_id, 'req_w');
  assert.equal(w.readBack[0].question, 'search the town hall hours');
  assert.match(w.document.getElementById('agentThread').textContent, /The town hall opens at 9\./);
  assert.match(card.querySelector('.agent-appr-head').textContent, /eseguita/, 'the card stays done');
});

test('a search of the PC that ran is read back too, a mail that was sent is not', async () => {
  const ran = async () => ({ success: true, status: 'executed', outcome: 'ok' });
  for (const [tool, calls] of [['search_files', 1], ['send_mail', 0]]) {
    const w = await askWithApproval({ ...WEB_CARD, tool, request_id: 'req_x' }, ran);
    w.document.querySelector('.agent-msg.approval [data-act="approve"]').click();
    await new Promise((r) => setTimeout(r, 20));
    assert.equal(w.readBack.length, calls, tool);
  }
});

test('a failed internet search says why', async () => {
  const w = await askWithApproval(WEB_CARD, async () => ({
    success: true, status: 'executed', outcome: 'failed', error: 'Codex gave no answer.' }));
  const card = w.document.querySelector('.agent-msg.approval');
  card.querySelector('[data-act="approve"]').click();
  await new Promise((r) => setTimeout(r, 20));
  assert.ok(card.classList.contains('not-run'));
  assert.match(w.document.getElementById('agentThread').textContent, /Codex gave no answer\./);
  assert.equal(w.readBack.length, 0, 'nothing to read: the agent is not called');
  assert.equal(card.querySelector('.agent-appr-wait'), null);
});

test('an internet search that cannot be approved gives the buttons back', async () => {
  const w = await askWithApproval(WEB_CARD, async () => { throw new Error('Request not approvable'); });
  const card = w.document.querySelector('.agent-msg.approval');
  card.querySelector('[data-act="approve"]').click();
  await new Promise((r) => setTimeout(r, 20));
  assert.equal(card.querySelector('.agent-appr-wait'), null);
  assert.ok([...card.querySelectorAll('button')].every((b) => !b.disabled));
});

test('no timeout of the console cuts the approve call short', () => {
  for (const f of ['renderer_agent.js', 'preload.js']) {
    const src = fs.readFileSync(path.join(__dirname, '..', f), 'utf-8');
    assert.doesNotMatch(src, /AbortController|AbortSignal|signal\s*:/, f);
  }
  const preload = fs.readFileSync(path.join(__dirname, '..', 'preload.js'), 'utf-8');
  assert.match(preload, /approveRequest:\s*\(id\)\s*=>\s*apiJson\(/, 'the approve call is a plain fetch');
});

test('a request that expired undecided reads as expired on the card, with no buttons', async () => {
  const { w } = load();
  w.electronAPI.getRequest = async () => ({ status: 'pending', expires_at: Date.now() / 1000 - 5, expired: true });
  await cardFor(w);
  w.dispatchEvent(new w.Event('focus'));
  await new Promise((r) => setTimeout(r, 20));
  const card = w.document.querySelector('.agent-msg.approval');
  assert.match(card.querySelector('.agent-appr-head').textContent, /Scaduta|Expired/);
  assert.equal(card.querySelector('[data-act="approve"]'), null);
  assert.equal(card.querySelector('[data-act="edit"]'), null);
  assert.equal(card.querySelector('[data-act="reject"]'), null);
});

test('an approval refused because the request expired turns the card to expired', async () => {
  const { w } = load();
  let expired = false;
  w.electronAPI.getRequest = async () => (expired
    ? { status: 'pending', expires_at: Date.now() / 1000 - 5, expired: true }
    : { status: 'pending', expires_at: Date.now() / 1000 + 600 });
  w.electronAPI.approveRequest = async () => { expired = true; throw new Error('expired'); };
  await cardFor(w);
  w.document.querySelector('[data-act="approve"]').click();
  await new Promise((r) => setTimeout(r, 20));
  assert.equal(w.document.querySelector('[data-act="approve"]'), null);
  assert.match(w.document.querySelector('.agent-appr-head').textContent, /Scaduta|Expired/);
});
