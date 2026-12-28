// Unit test della parte pura di renderer_accounts.js (window.AccountsView).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { JSDOM } = require('jsdom');

function load() {
  const dom = new JSDOM('<!DOCTYPE html><body><select id="accountSelect"></select></body>', { runScripts: 'outside-only' });
  const ctx = dom.getInternalVMContext();
  vm.runInContext(`
    function esc(v){ return String(v==null?'':v).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;'); }
    function T(k, it){ return it; }
    function byId(id){ return document.getElementById(id); }
  `, ctx);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'renderer_accounts.js'), 'utf-8'), ctx);
  return dom.window;
}

const HOSTILE = '<img src=x onerror="window.__xss=1">"\'&';

test('optionsHtml: nome/tipo escapati, attivo selezionato, valore integro', () => {
  const w = load();
  const html = w.AccountsView.optionsHtml([
    { id: 1, name: HOSTILE, type: 'imap', active: false },
    { id: 2, name: 'Lavoro', type: 'microsoft"', active: true },
  ]);
  assert.ok(!/<img/.test(html));
  const sel = w.document.getElementById('accountSelect');
  sel.innerHTML = html;
  assert.equal(sel.options.length, 2);
  assert.equal(sel.value, '2', 'l\'account attivo e\' selezionato');
  assert.ok(sel.options[0].textContent.includes('<img src=x'), 'nome ostile come testo');
  assert.equal(sel.options[1].textContent, 'Lavoro (microsoft")');
  assert.equal(sel.querySelectorAll('img').length, 0);
});

test('optionsHtml: lista vuota → opzione "Nessun account" con value vuoto', () => {
  const w = load();
  for (const v of [[], null, undefined]) {
    const sel = w.document.getElementById('accountSelect');
    sel.innerHTML = w.AccountsView.optionsHtml(v);
    assert.equal(sel.options.length, 1);
    assert.equal(sel.value, '');
    assert.equal(sel.options[0].textContent, 'Nessun account');
  }
});

test('activeOf: marcato attivo, altrimenti il primo, altrimenti null', () => {
  const w = load();
  const a = w.AccountsView.activeOf;
  assert.equal(a([{ id: 1 }, { id: 2, active: true }]).id, 2);
  assert.equal(a([{ id: 1 }, { id: 2 }]).id, 1);
  assert.equal(a([]), null);
  assert.equal(a(null), null);
});

test('customPorts: a custom provider sends the typed ports (Proton Bridge 1143/1025)', () => {
  const w = load();
  const p = w.AccountsView.customPorts;
  assert.deepEqual({ ...p('custom', '1143', '1025') }, { imapPort: 1143, smtpPort: 1025 });
  assert.deepEqual({ ...p('custom', ' 993 ', 465) }, { imapPort: 993, smtpPort: 465 });
});

test('customPorts: presets and invalid fields send no port', () => {
  const w = load();
  const p = w.AccountsView.customPorts;
  assert.deepEqual({ ...p('gmail', '1143', '1025') }, { imapPort: null, smtpPort: null });
  for (const bad of ['', null, undefined, 'abc', '0', '70000', '12.5', '-1']) {
    assert.deepEqual({ ...p('custom', bad, bad) }, { imapPort: null, smtpPort: null }, String(bad));
  }
});

// ── connecting a mailbox: the provider from the address, notes ──

const PROVIDERS = [
  { key: 'yahoo', domains: ['yahoo.com', 'yahoo.it'] },
  { key: 'icloud', domains: ['icloud.com', 'me.com'] },
  { key: 'outlook', domains: [] },
  { key: 'custom', domains: [] },
];

test('providerForEmail: the domain picks the provider, whatever the case', () => {
  const w = load();
  assert.equal(w.AccountsView.providerForEmail('Anna.Bianchi@Yahoo.IT ', PROVIDERS), 'yahoo');
  assert.equal(w.AccountsView.providerForEmail('mario.rossi@me.com', PROVIDERS), 'icloud');
});

test('providerForEmail: an unknown domain or a half-typed address picks nothing', () => {
  const w = load();
  for (const email of ['mario.rossi@example.com', 'mario.rossi', 'mario@', '@yahoo.it', '', null, 'a@b@yahoo.it']) {
    assert.equal(w.AccountsView.providerForEmail(email, PROVIDERS), null, String(email));
  }
  assert.equal(w.AccountsView.providerForEmail('anna@yahoo.it', null), null);
});

test('notesText: what the backend changed to connect, as one text', () => {
  const w = load();
  assert.equal(w.AccountsView.notesText({ notes: ['Port 993 did not answer, using 143.', '', 'Second.'] }),
    'Port 993 did not answer, using 143. Second.');
  assert.equal(w.AccountsView.notesText({ success: true }), '');
  assert.equal(w.AccountsView.notesText(null), '');
});

test('both forms offer every provider the backend knows', () => {
  const html = fs.readFileSync(path.join(__dirname, '..', 'index_v2.html'), 'utf-8');
  const py = fs.readFileSync(path.join(__dirname, '..', '..', 'src', 'gigamail', 'http_api', 'accounts.py'), 'utf-8');
  const block = py.slice(py.indexOf('IMAP_PROVIDERS = {'), py.indexOf('def provider_for_email'));
  const keys = [...block.matchAll(/^ {4}"([a-z_]+)":\s+\{"name"/gm)].map(m => m[1]);
  assert.ok(keys.length >= 10, `providers found in accounts.py: ${keys}`);
  for (const id of ['imapProvider', 'obImapProvider']) {
    const select = html.slice(html.indexOf(`id="${id}"`), html.indexOf('</select>', html.indexOf(`id="${id}"`)));
    for (const key of [...keys, 'custom']) assert.ok(select.includes(`value="${key}"`), `${id}: ${key}`);
  }
});

// ── the add-account form: what it sends, and who picks the provider ──

test('customHosts: a known provider sends no server, whatever the hidden fields hold', () => {
  const w = load();
  assert.deepEqual({ ...w.AccountsView.customHosts('yahoo', 'imap.example.com', 'smtp.example.com') },
    { imapHost: null, smtpHost: null });
  assert.deepEqual({ ...w.AccountsView.customHosts('custom', ' imap.example.com ', 'smtp.example.com') },
    { imapHost: 'imap.example.com', smtpHost: 'smtp.example.com' });
  assert.deepEqual({ ...w.AccountsView.customHosts('custom', '', null) }, { imapHost: null, smtpHost: null });
});

function form(providersAnswer) {
  const dom = new JSDOM(`<!DOCTYPE html><body><select id="accountSelect"></select>
    <input id="imapName" value="Work"><input id="imapEmail" value="anna@yahoo.it">
    <input id="imapPassword" value="secret">
    <select id="imapProvider"><option value="aruba">Aruba</option><option value="yahoo">Yahoo</option>
      <option value="gmail">Gmail</option><option value="custom">Custom</option></select>
    <input id="imapHost" value="imap.example.com"><input id="imapPort" value="143">
    <input id="smtpHost" value="smtp.example.com"><input id="smtpPort" value="587">
    <div id="imapStatus"></div></body>`, { runScripts: 'outside-only' });
  const ctx = dom.getInternalVMContext();
  vm.runInContext(`
    function esc(v){ return String(v==null?'':v); }
    function T(k, it){ return it; }
    function byId(id){ return document.getElementById(id); }
    function setHidden(){}
    async function refreshCurrentFolder(){}
    var activeAccountId = null, activeGroup = null, mailFolderCache = [];
    var sent = [];
    var api = {
      addImapAccount: (...args) => { sent.push(args); return Promise.resolve({ success: false, detail: 'stop here' }); },
      getProviders: () => window.__providers(),
    };
  `, ctx);
  dom.window.__providers = providersAnswer;
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'renderer_accounts.js'), 'utf-8'), ctx);
  return { w: dom.window, run: (code) => vm.runInContext(code, ctx) };
}

test('servers typed for a custom provider are not sent once a known one is selected', async () => {
  const { w, run } = form(() => Promise.resolve(PROVIDERS));
  w.document.getElementById('imapProvider').value = 'yahoo';
  await run('saveImapAccount()');
  const [, email, , provider, imapHost, imapPort, smtpHost, smtpPort] = JSON.parse(run('JSON.stringify(sent[0])'));
  assert.equal(email, 'anna@yahoo.it');
  assert.equal(provider, 'yahoo');
  // the Yahoo address and password must go to Yahoo, not to the server typed before
  assert.deepEqual([imapHost, imapPort, smtpHost, smtpPort], [null, null, null, null]);
});

test('a custom provider still sends its servers and ports', async () => {
  const { w, run } = form(() => Promise.resolve(PROVIDERS));
  w.document.getElementById('imapProvider').value = 'custom';
  await run('saveImapAccount()');
  assert.deepEqual(JSON.parse(run('JSON.stringify(sent[0])')).slice(3),
    ['custom', 'imap.example.com', 143, 'smtp.example.com', 587]);
});

test('the address picks the provider when the user has not chosen one', async () => {
  const { w, run } = form(() => Promise.resolve(PROVIDERS));
  await run(`pickProviderFromEmail('imapEmail', 'imapProvider')`);
  assert.equal(w.document.getElementById('imapProvider').value, 'yahoo');
});

test('a provider chosen while the list was loading is not overwritten', async () => {
  let answer;
  const { w, run } = form(() => new Promise((resolve) => { answer = resolve; }));
  const select = w.document.getElementById('imapProvider');
  const picking = run(`pickProviderFromEmail('imapEmail', 'imapProvider')`);
  // the list is still on its way: the user picks Gmail by hand
  select.value = 'gmail';
  select.dataset.byUser = '1';
  answer(PROVIDERS);
  await picking;
  assert.equal(select.value, 'gmail');
});
