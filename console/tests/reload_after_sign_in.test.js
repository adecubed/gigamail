// After a Microsoft sign-in the console shows the mail of the account that
// signed in (renderer.js, renderer_accounts.js). The sign-in worked and the
// list stayed as it was: the mail was only loaded at the first check after
// the start, and that one had already been done, for another account.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { JSDOM } = require('jsdom');

const read = (f) => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');

// The real renderer.js and renderer_accounts.js; what they call in the other
// files is replaced by stand-ins that write down the call.
function load(answer) {
  const dom = new JSDOM(`<!DOCTYPE html><body>
    <select id="accountSelect"></select>
    <div id="loginOverlay"></div><div id="loginStep1"></div><div id="loginStep2"></div>
    <button id="btnCompleteLogin"></button><div id="mailDetail"></div></body>`,
  { runScripts: 'outside-only', url: 'http://localhost/' });
  const ctx = dom.getInternalVMContext();
  ctx.answer = answer;
  vm.runInContext(`
    var calls = [];
    // The backend is not there: bootstrap() waits, and the test drives the rest.
    window.fetch = () => new Promise(() => {});
    var backendActive = 2;
    window.ademail = {
      getStatus: async () => ({ logged_in: true }),
      getAccounts: async () => [2, 3].map(id => ({ id, email: id + '@example.com', active: id === backendActive })),
      completeLogin: async () => { if (answer.success) backendActive = 3; return answer; },
    };
    var byId = (id) => document.getElementById(id);
    var on = (id, ev, fn) => byId(id)?.addEventListener(ev, fn);
    var setHidden = (id, h) => byId(id)?.classList.toggle('hidden', h);
    var esc = (s) => String(s), setText = () => {}, showToast = () => {}, T = (k, f) => f;
    var bindMailEvents = () => {}, bindComposeEvents = () => {}, bindCalendarEvents = () => {};
    var renderCustomFolders = () => {}, updateVoiceContext = () => {};
    var setFolderActive = (id) => calls.push('folder ' + id), setFolderTitle = () => {};
    var leaveGroup = () => { activeGroup = null; };
    var loadMailFolders = async () => {};
    var refreshCurrentFolder = async () => { calls.push('mail ' + activeAccountId + ' ' + currentFolder); };
    var loadEvents = async () => { calls.push('events'); };
    var resetMailDetail = () => { byId('mailDetail').textContent = ''; };
    console.log = () => {};
  `, ctx);
  for (const f of ['ms_login_view.js', 'accounts_view.js', 'renderer.js', 'renderer_accounts.js']) {
    if (fs.existsSync(path.join(__dirname, '..', f))) vm.runInContext(read(f), ctx);
  }
  const run = (code) => vm.runInContext(code, ctx);
  run('bindStaticEvents()');
  return { dom, run };
}

async function pressEntered(run) {
  run(`byId('btnCompleteLogin').click()`);
  for (let i = 0; i < 50 && run(`byId('btnCompleteLogin').disabled`); i += 1) {
    await new Promise(r => setTimeout(r, 0));
  }
  assert.equal(run(`byId('btnCompleteLogin').disabled`), false);
}

test('a completed sign-in loads the mail and the calendar of that account', async () => {
  const { dom, run } = load({ success: true });
  await run('checkAuth()');   // the start, on the other account
  assert.equal(run('calls.join()'), 'mail 2 inbox,events');
  run(`calls.length = 0; currentFolder = 'sent'; currentFolderLabel = 'sent'; activeGroup = { account_ids: [2, 3] }`);

  await pressEntered(run);
  assert.equal(run('calls.join()'), 'folder btnShowInbox,mail 3 inbox,events');
  assert.equal(run('activeGroup'), null);
  dom.window.close();
});

test('mail that does not load right after the sign-in is asked for again', async () => {
  const { dom, run } = load({ success: true });
  await run('checkAuth()');
  run(`byId('mailDetail').textContent = 'a mail of the other account';
       var works = refreshCurrentFolder; console.error = () => {};
       refreshCurrentFolder = async () => { throw new Error('no answer'); }`);
  await pressEntered(run);
  // Nothing loaded, and the other account's mail is not left open either.
  assert.equal(run(`byId('mailDetail').textContent`), '');
  run(`refreshCurrentFolder = works; calls.length = 0`);
  await run('checkAuth()');   // the check every 30 seconds
  assert.equal(run('calls.join()'), 'mail 3 inbox,events');
  dom.window.close();
});

test('a sign-in not completed yet leaves the view as it is', async () => {
  const { dom, run } = load({ success: false, reason: 'pending' });
  await run('checkAuth()');
  assert.equal(run('calls.join()'), 'mail 2 inbox,events');
  run(`calls.length = 0; currentFolder = 'sent'`);
  await pressEntered(run);
  assert.equal(run('calls.join()'), '');
  assert.equal(run('currentFolder'), 'sent');
  dom.window.close();
});

test('a mail opened elsewhere while the sign-in still loads stays open', async () => {
  const { dom, run } = load({ success: true });
  await run('checkAuth()');
  run(`refreshCurrentFolder = async () => {
         byId('mailDetail').textContent = 'a mail opened meanwhile'; return null; }`);
  await pressEntered(run);
  assert.equal(run(`byId('mailDetail').textContent`), 'a mail opened meanwhile');
  dom.window.close();
});

test('a search still out is dropped with the account it was made on', async () => {
  const { dom, run } = load({ success: true });
  run(`var dropped = 0, dropPendingSearch = () => { dropped += 1; }; forgetShownMail()`);
  assert.equal(run('dropped'), 1);
  dom.window.close();
});
