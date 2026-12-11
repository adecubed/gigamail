// The window for a message or a survey from GigaMail (notice_window.html),
// which may answer the anonymous daily ping. What the server sent stays
// text, a link waits for a click and is https only, and the window can be
// closed without answering.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { JSDOM } = require('jsdom');

const MESSAGE = { id: 'msg-1', kind: 'message', title: 'Hello', text: 'Something new.', link: 'https://example.com/news' };
const SURVEY = {
  id: 'srv-1', kind: 'survey', title: 'A question', intro: 'Two minutes.',
  questions: [
    { id: 'q1', type: 'choice', label: 'Where do you use it?', options: [{ id: 'Claude', label: 'Claude' }, { id: 'Codex', label: 'Codex' }] },
    { id: 'q2', type: 'multi', label: 'Which mailboxes?', options: [{ id: 'ms', label: 'Microsoft' }, { id: 'imap', label: 'IMAP' }] },
    { id: 'q3', type: 'text', label: 'Anything else?' },
  ],
};

function open(notice, answer = { sent: true }) {
  const html = fs.readFileSync(path.join(__dirname, '..', 'notice_window.html'), 'utf-8')
    .replace(/<script src="[^"]+"><\/script>/g, '').replace(/<link[^>]+>/g, '');
  const dom = new JSDOM(html, { runScripts: 'outside-only', url: 'http://localhost/' });
  const w = dom.window;
  const calls = [];
  const opened = [];
  let loaded = null;
  w.fetch = async (url, opts = {}) => {
    const p = String(url).replace('http://127.0.0.1:8002', '');
    calls.push(`${opts.method || 'GET'} ${p}${opts.body ? ' ' + opts.body : ''}`);
    if (p.startsWith('/notice?')) return { ok: true, status: 200, json: async () => ({ notice }) };
    return { ok: true, status: 200, json: async () => (p.endsWith('/answers') ? answer : { ok: true }) };
  };
  w.GM_CLOSE_DELAY = 0;
  w.noticeWindowAPI = { onLoad: (cb) => { loaded = cb; }, close() { calls.push('close'); }, minimize() {}, openLink(u) { opened.push(u); } };
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'notice_window_page.js'), 'utf-8'), dom.getInternalVMContext());
  const tick = () => new Promise((r) => setTimeout(r, 20));
  return { w, d: w.document, calls, opened, load: async (data) => { await loaded(data); await tick(); }, tick };
}

test('a message shows its title and text, and its link opens only on a click', async () => {
  const { d, opened, load } = open(MESSAGE);
  await load({ id: 'msg-1' });
  assert.equal(d.getElementById('title').textContent, 'Hello');
  assert.equal(d.getElementById('text').textContent, 'Something new.');
  assert.equal(d.getElementById('btnSend').hidden, true);
  assert.equal(d.getElementById('btnLink').hidden, false);
  assert.deepEqual(opened, []);                    // nothing opens by itself
  d.getElementById('btnLink').click();
  assert.deepEqual(opened, ['https://example.com/news']);
});

test('a link that is not https has no button', async () => {
  for (const link of ['http://example.com', 'javascript:alert(1)', 'file:///C:/x.exe', 'gigamail://approve/req_1']) {
    const { d, opened, load } = open({ ...MESSAGE, link });
    await load({ id: 'msg-1' });
    assert.equal(d.getElementById('btnLink').hidden, true, link);
    d.getElementById('btnLink').click();
    assert.deepEqual(opened, [], link);
  }
});

test('HTML in what the server sent stays text', async () => {
  const evil = '<img src=x onerror="window.pwned=1"><script>window.pwned=1</script>';
  const { w, d, load } = open({
    ...SURVEY, title: evil, intro: evil,
    questions: [{ id: 'q1', type: 'choice', label: evil, options: [{ id: 'a', label: evil }, { id: 'b', label: 'B' }] }],
  });
  await load({ id: 'srv-1' });
  assert.equal(d.getElementById('title').textContent, evil);
  assert.equal(d.querySelectorAll('.content img, .content script').length, 0);
  assert.equal(d.querySelector('.question-label').textContent, evil);
  assert.equal(d.querySelector('.option span').textContent, evil);
  assert.equal(w.pwned, undefined);
});

test('a survey sends the answers chosen, only on Send, then closes', async () => {
  const { d, calls, load, tick } = open(SURVEY);
  await load({ id: 'srv-1' });
  assert.equal(d.getElementById('btnSend').hidden, false);
  assert.equal(d.getElementById('footnote').hidden, false);
  const inputs = [...d.querySelectorAll('input')];
  inputs.find((i) => i.value === 'Codex').checked = true;
  inputs.find((i) => i.value === 'ms').checked = true;
  inputs.find((i) => i.value === 'imap').checked = true;
  d.querySelector('textarea').value = '  More filters, please.  ';
  assert.ok(!calls.some((c) => c.startsWith('POST')));
  d.getElementById('btnSend').click();
  await tick();
  assert.ok(calls.includes('POST /notice/srv-1/answers ' + JSON.stringify({ answers: { q1: 'Codex', q2: ['ms', 'imap'], q3: 'More filters, please.' } })));
  assert.match(d.getElementById('status').textContent, /Grazie/);
  await tick();
  assert.ok(calls.includes('close'));
  assert.ok(!calls.some((c) => c.endsWith('/seen')));
});

test('Send with nothing answered sends nothing and says so', async () => {
  const { d, calls, load, tick } = open(SURVEY);
  await load({ id: 'srv-1' });
  d.getElementById('btnSend').click();
  await tick();
  assert.ok(!calls.some((c) => c.startsWith('POST')));
  assert.match(d.getElementById('status').textContent, /Non ora/);
});

test('Not now, the X and Esc close it unanswered: shown once, nothing sent', async () => {
  for (const how of ['btnLater', 'btnClose', 'Escape']) {
    const { w, d, calls, load, tick } = open(SURVEY);
    await load({ id: 'srv-1' });
    if (how === 'Escape') d.dispatchEvent(new w.KeyboardEvent('keydown', { key: 'Escape' }));
    else d.getElementById(how).click();
    await tick();
    assert.ok(calls.includes('POST /notice/srv-1/seen'), how);
    assert.ok(!calls.some((c) => c.includes('/answers')), how);
    assert.ok(calls.includes('close'), how);
  }
});

test('a notice that is gone says so instead of staying blank', async () => {
  const { d, load } = open(null);
  await load({ id: 'srv-1' });
  assert.match(d.getElementById('title').textContent, /non c'è più/);
  assert.equal(d.getElementById('btnSend').hidden, true);
});

test('the answers have no way to the agent: the window talks to the notice routes only', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'notice_window_page.js'), 'utf-8');
  const paths = [...src.matchAll(/api\(`([^`?$]+)/g)].map((m) => m[1]);
  assert.deepEqual([...new Set(paths)], ['/notice/', '/notice']);
  assert.doesNotMatch(src, /innerHTML|insertAdjacentHTML|outerHTML|document\.write|eval\(/);
});
