// Jo’s optional question on the website (docs/exit-intent.js): on a computer,
// leaving through the top edge asks once why; an answer counts one
// exit_reason event, dismissing unanswered counts one exit_closed, phones never see it.
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('path');
const { JSDOM } = require('jsdom');

const MODULE = 'file://' + path.join(__dirname, '..', '..', 'docs', 'exit-intent.js');
const CONFIG = { eventsEndpoint: 'https://counter.example.com/event', site: 'gigamail', productionHosts: ['gigamail.ai'] };
const WINDOWS = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)';
const IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)';

function page(ua = WINDOWS, lang = 'en') {
  const dom = new JSDOM(`<!doctype html><html lang="${lang}"><body><h1>GigaMail</h1></body></html>`,
    { url: 'https://gigamail.ai/' });
  const win = dom.window;
  Object.defineProperty(win.navigator, 'userAgent', { value: ua });
  Object.defineProperty(win.navigator, 'maxTouchPoints', { value: ua === IPHONE ? 5 : 0 });
  const sent = [];
  win.fetch = (u, opts) => { sent.push(JSON.parse(opts.body)); return Promise.resolve(); };
  return { win, doc: win.document, sent };
}

function leave(win, doc, y = -2) {
  doc.dispatchEvent(new win.MouseEvent('mouseout', { clientY: y, relatedTarget: null, bubbles: true }));
}

async function load() { return import(MODULE); }

test('leaving through the top edge after a while asks once', async () => {
  const { install } = await load();
  const { win, doc } = page();
  let t = 0;
  assert.equal(install(doc, win, CONFIG, () => t), true);
  leave(win, doc);
  assert.equal(doc.querySelector('.xi'), null, 'not to someone who just arrived');
  t = 2500;
  leave(win, doc, 300);
  assert.equal(doc.querySelector('.xi'), null, 'not when the pointer stays low');
  leave(win, doc, 11);
  assert.equal(doc.querySelector('.xi'), null, 'not below the top band');
  leave(win, doc, 8);   // a fast exit last seen just below the edge
  const box = doc.querySelector('.xi');
  assert.ok(box);
  assert.equal(box.querySelector('h2').textContent, 'What stopped you from trying GigaMail?');
  assert.deepEqual([...box.querySelectorAll('.xi-opts .xi-o')].map(b => b.dataset.reason),
    ['understand_product', 'install', 'connect_inbox', 'connect_agent', 'no_agents', 'not_safe', 'just_browsing', 'other']);
  assert.ok(box.querySelector('img[src="/shots/jo-exit.webp"]'));
  assert.equal(doc.activeElement, box.querySelector('.xi-x'));
  box.querySelector('.xi-x').click();
  assert.equal(doc.querySelector('.xi'), null);
  leave(win, doc);
  assert.equal(doc.querySelector('.xi'), null, 'never twice on the same page');
  assert.equal(win.localStorage.getItem('gm_exit_seen'), '1');
});

test('a browser that has seen it does not see it again', async () => {
  const { install } = await load();
  const { win, doc } = page();
  win.localStorage.setItem('gm_exit_seen', '1');
  assert.equal(install(doc, win, CONFIG, () => 0), false);
});

test('phones never get it', async () => {
  const { install } = await load();
  const { win, doc } = page(IPHONE);
  assert.equal(install(doc, win, CONFIG, () => 0), false);
});

test('an answer counts one event; closing counts none', async () => {
  const { install } = await load();
  const { win, doc, sent } = page();
  let t = 0;
  install(doc, win, CONFIG, () => t);
  t = 9000;
  leave(win, doc);
  doc.querySelector('[data-reason="not_safe"]').click();
  assert.deepEqual(sent, [{ type: 'exit_shown', site: 'gigamail' },
    { type: 'exit_reason', site: 'gigamail', text: 'not_safe' }]);
  assert.equal(doc.querySelector('.xi-thanks').hidden, false);
  doc.dispatchEvent(new win.KeyboardEvent('keydown', { key: 'Escape' }));
  assert.deepEqual(sent.map(e => e.type), ['exit_shown', 'exit_reason'], 'closing after an answer counts no exit_closed');
});

test('friction stages retain the legacy reason with a closed choice as detail', async () => {
  const { install } = await load();
  for (const reason of ['understand_product', 'install', 'connect_inbox', 'connect_agent']) {
    const { win, doc, sent } = page(WINDOWS, 'it');
    let t = 0;
    install(doc, win, CONFIG, () => t);
    t = 9000;
    leave(win, doc);
    assert.equal(doc.querySelector('h2').textContent, 'Cosa ti ha frenato dal provare GigaMail?');
    assert.equal(doc.querySelector('.xi input'), null, 'no open text input');
    const btn = doc.querySelector(`[data-reason="${reason}"]`);
    btn.click();
    btn.click();
    assert.deepEqual(sent, [{ type: 'exit_shown', site: 'gigamail' },
      { type: 'exit_reason', site: 'gigamail', text: 'complicated', detail: reason }]);
    win.close();
  }
});

test('Just browsing and Other are separate in Chinese and send no visitor text', async () => {
  const { install } = await load();
  for (const reason of ['just_browsing', 'other']) {
    const { win, doc, sent } = page(WINDOWS, 'zh-Hans');
    let t = 0;
    install(doc, win, CONFIG, () => t);
    t = 9000;
    leave(win, doc);
    assert.equal(doc.querySelector('h2').textContent, '是什么让你没有试用 GigaMail？');
    doc.querySelector(`[data-reason="${reason}"]`).click();
    assert.deepEqual(sent[1], { type: 'exit_reason', site: 'gigamail', text: 'other',
      ...(reason === 'just_browsing' ? { detail: 'just_browsing' } : {}) });
    win.close();
  }
});

test('keyboard focus stays in the popup and returns to the previous control', async () => {
  const { install } = await load();
  const { win, doc, sent } = page();
  const previous = doc.createElement('button');
  doc.body.append(previous);
  previous.focus();
  let t = 0;
  install(doc, win, CONFIG, () => t);
  t = 9000;
  leave(win, doc);
  assert.equal(doc.activeElement, doc.querySelector('.xi-x'));
  doc.dispatchEvent(new win.KeyboardEvent('keydown', { key: 'Tab', shiftKey: true }));
  assert.equal(doc.activeElement, doc.querySelector('.xi-skip'));
  doc.dispatchEvent(new win.KeyboardEvent('keydown', { key: 'Tab' }));
  assert.equal(doc.activeElement, doc.querySelector('.xi-x'));
  doc.querySelector('.xi-skip').click();
  assert.equal(doc.activeElement, previous);
  assert.deepEqual(sent.map(e => e.type), ['exit_shown', 'exit_closed']);
  win.close();
});

test('×, Escape and a click outside close it and count one exit_closed', async () => {
  const { install } = await load();
  for (const how of ['x', 'escape', 'outside']) {
    const { win, doc, sent } = page();
    let t = 0;
    install(doc, win, CONFIG, () => t);
    t = 9000;
    leave(win, doc);
    if (how === 'x') doc.querySelector('.xi-x').click();
    else if (how === 'escape') doc.dispatchEvent(new win.KeyboardEvent('keydown', { key: 'Escape' }));
    else doc.querySelector('.xi-back').dispatchEvent(new win.MouseEvent('click', { bubbles: true }));
    assert.equal(doc.querySelector('.xi'), null, how);
    assert.deepEqual(sent.map(e => e.type), ['exit_shown', 'exit_closed'], how);
  }
});

test('Downloading GigaMail counts the answer and clicks the main download button', async () => {
  const { install } = await load();
  const { win, doc, sent } = page();
  doc.body.insertAdjacentHTML('beforeend', '<a class="cta" href="#download">Download</a>');
  let clicked = 0;
  doc.querySelector('a.cta').addEventListener('click', (e) => { e.preventDefault(); clicked += 1; });
  let t = 0;
  install(doc, win, CONFIG, () => t);
  t = 9000;
  leave(win, doc);
  doc.querySelector('[data-reason="will_try"]').click();
  assert.deepEqual(sent.map(e => e.type), ['exit_shown', 'exit_reason']);
  assert.equal(sent[1].text, 'will_try');
  assert.equal(clicked, 1);
  assert.equal(doc.querySelector('.xi'), null);
});

test('without a main download button, Downloading GigaMail goes to the home downloads', async () => {
  const { homeDownloads } = await load();
  assert.equal(homeDownloads('en'), '/#download');
  assert.equal(homeDownloads('it'), '/it.html#download');
  assert.equal(homeDownloads('zh-Hans'), '/zh.html#download');
  assert.equal(homeDownloads(''), '/#download');
});
