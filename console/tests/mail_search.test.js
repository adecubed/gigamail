// The search box of the mail list (renderer_mail.js): where it searches,
// and that only the latest search draws the list.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { JSDOM } = require('jsdom');

const tick = () => new Promise((r) => setTimeout(r, 5));

function load() {
  const dom = new JSDOM(`<!DOCTYPE html><body>
    <div id="currentFolderLabel"></div><div id="mailList"></div>
    <input id="mailSearch"><button id="btnSearchArchive"></button><button id="btnSearchMail"></button>
  </body>`, { runScripts: 'outside-only', url: 'http://localhost/' });
  const w = dom.window;
  const ctx = dom.getInternalVMContext();
  // what renderer_mail.js expects from renderer_utils.js and renderer.js
  vm.runInContext(`
    var drawn = [], calls = [], pending = [];
    var activeAccountId = 1, currentFolder = 'inbox', currentFolderLabel = 'inbox', priorityMode = false;
    function esc(v){ return String(v == null ? '' : v); }
    function T(k, it){ return it; }
    function fmtDate(){ return ''; }
    function cleanFolder(f){ return f || ''; }
    function byId(id){ return document.getElementById(id); }
    var binding = false;
    function on(id, ev, fn){ const el = byId(id); if (binding && el) el.addEventListener(ev, fn); }
    function setText(){}
    function setHidden(){}
    function setFolderTitle(){}
    function showToast(){}
    async function refreshCurrentFolder(){ drawn.push('folder'); }
    // each search answers when the test says so
    var api = { searchMail: (q, account, source) => {
      calls.push(source);
      return new Promise((resolve) => pending.push(resolve));
    } };
  `, ctx);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'icons.js'), 'utf-8'), ctx);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'mail_render.js'), 'utf-8'), ctx);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'renderer_mail.js'), 'utf-8'), ctx);
  // the list itself is not under test: only which results reach it
  vm.runInContext("renderMailList = function (list) { drawn.push(list.map((m) => m.id).join(',')); };", ctx);
  // bindMailEvents also binds buttons this page does not have, to handlers
  // of other files: each missing one becomes an empty function
  // (found with `on` switched off, so nothing is bound twice)
  for (let i = 0; i < 200; i += 1) {
    try { vm.runInContext('bindMailEvents();', ctx); break; } catch (e) {
      const m = /^(\w+) is not defined$/.exec(e.message || '');
      if (!m) throw e;
      vm.runInContext(`function ${m[1]}(){}`, ctx);
    }
  }
  vm.runInContext('binding = true; bindMailEvents();', ctx);
  const $ = (id) => w.document.getElementById(id);
  const get = (name) => vm.runInContext(name, ctx);
  return { w, $, get, search: (q) => { $('mailSearch').value = q; $('btnSearchMail').click(); } };
}

test('the box asks the mail server unless it was switched to the archive, and remembers', async () => {
  const h = load();
  h.search('offer');
  assert.deepEqual([...h.get('calls')], ['server']);
  assert.equal(h.$('btnSearchArchive').getAttribute('aria-pressed'), 'false');
  // switching with a search on screen runs it again, on the archive
  h.$('btnSearchArchive').click();
  assert.deepEqual([...h.get('calls')], ['server', 'archive']);
  assert.equal(h.$('btnSearchArchive').getAttribute('aria-pressed'), 'true');
  assert.equal(h.w.localStorage.getItem('gm-search-archive'), '1');
});

test('a slow answer of the server does not replace the archive results asked after it', async () => {
  const h = load();
  h.search('offer');                 // the server, slow
  h.$('btnSearchArchive').click();   // the archive, asked second
  const [server, archive] = h.get('pending');
  archive([{ id: 'arch-1' }]);
  await tick();
  server([{ id: '7' }]);             // arrives last
  await tick();
  assert.deepEqual([...h.get('drawn')], ['arch-1']);
});

test('a search still out when a folder is opened or the box is emptied draws nothing', async () => {
  const h = load();
  h.search('offer');
  h.get('dropPendingSearch')();      // as openFolder does
  h.get('pending')[0]([{ id: '7' }]);
  await tick();
  assert.deepEqual([...h.get('drawn')], []);
  h.search('offer');
  h.search('');                      // emptied: back to the folder
  h.get('pending')[1]([{ id: '8' }]);
  await tick();
  assert.deepEqual([...h.get('drawn')], ['folder']);
});
