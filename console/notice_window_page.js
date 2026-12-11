// notice_window_page.js — a message or a short survey from GigaMail, which
// may answer the anonymous daily ping (core/telemetry.py). Shown once: the
// person reads it, answers or not, and it is never shown again.
//
// What the server sent is text and stays text: every field goes in with
// textContent, nothing is rendered as HTML, nothing is run. A link is
// https only and opens when the person presses its button.
const API = window.GIGAMAIL_API || 'http://127.0.0.1:8002';
const $ = (id) => document.getElementById(id);
let notice = null;
let done = false;

function T(k, fallback) {
  const t = window.i18n && window.i18n.t ? window.i18n.t(k) : '';
  return (t && t !== k) ? t : fallback;
}
async function api(path, opts = {}) {
  const r = await fetch(`${API}${path}`, { headers: { 'Content-Type': 'application/json' }, ...opts });
  let data = null;
  try { data = await r.json(); } catch (_) { data = null; }
  if (!r.ok) throw new Error((data && (data.detail || data.error)) || `HTTP ${r.status}`);
  return data;
}
function say(text, cls = '') { $('status').textContent = text; $('status').className = `status ${cls}`; }
function closeWindow() { try { window.noticeWindowAPI.close(); } catch (_) { /* no bridge */ } }
function lang() {
  let l = 'it';
  try { l = localStorage.getItem('ade_lang') || 'it'; } catch (_) { /* default */ }
  return l === 'it' ? 'it' : 'en';   // the notices come in Italian and English
}
const isHttps = (url) => /^https:\/\/[^\s]+$/i.test(String(url || ''));

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text != null) node.textContent = String(text);
  return node;
}

function renderQuestion(q, index) {
  const box = el('div', 'question');
  box.appendChild(el('div', 'question-label', q.label));
  if (q.type === 'text') {
    const area = el('textarea');
    area.maxLength = 500;
    area.dataset.q = q.id;
    box.appendChild(area);
    return box;
  }
  for (const opt of q.options || []) {
    const row = el('label', 'option');
    const input = el('input');
    input.type = q.type === 'multi' ? 'checkbox' : 'radio';
    input.name = `q${index}`;
    input.value = opt.id;
    input.dataset.q = q.id;
    row.appendChild(input);
    row.appendChild(el('span', '', opt.label));
    box.appendChild(row);
  }
  return box;
}

function render(n) {
  notice = n;
  $('title').textContent = n.title || '';
  $('text').textContent = (n.kind === 'survey' ? n.intro : n.text) || '';
  const box = $('questions');
  box.textContent = '';
  if (n.kind === 'survey') {
    (n.questions || []).forEach((q, i) => box.appendChild(renderQuestion(q, i)));
    $('btnSend').hidden = false;
    $('footnote').hidden = false;
  } else {
    $('btnLater').textContent = T('close', 'Chiudi');
    if (isHttps(n.link)) $('btnLink').hidden = false;
  }
}

function answers() {
  const out = {};
  for (const q of (notice && notice.questions) || []) {
    const inputs = [...document.querySelectorAll('[data-q]')].filter((i) => i.dataset.q === q.id);
    if (q.type === 'text') {
      const text = (inputs[0] ? inputs[0].value : '').trim();
      if (text) out[q.id] = text;
    } else if (q.type === 'multi') {
      const picked = inputs.filter((i) => i.checked).map((i) => i.value);
      if (picked.length) out[q.id] = picked;
    } else {
      const one = inputs.find((i) => i.checked);
      if (one) out[q.id] = one.value;
    }
  }
  return out;
}

// Closed without answering ("Not now", the X, Esc): shown once all the same.
async function dismiss() {
  if (!done && notice) {
    done = true;
    try { await api(`/notice/${encodeURIComponent(notice.id)}/seen`, { method: 'POST' }); } catch (_) { /* next time */ }
  }
  closeWindow();
}

async function send() {
  const given = answers();
  if (!Object.keys(given).length) { say(T('nw_empty', 'Scegli o scrivi almeno una risposta, oppure premi Non ora.'), 'err'); return; }
  $('btnSend').disabled = true;
  try {
    done = true;
    const r = await api(`/notice/${encodeURIComponent(notice.id)}/answers`, { method: 'POST', body: JSON.stringify({ answers: given }) });
    say(r && r.sent ? T('nw_sent', 'Grazie: risposte inviate.') : T('nw_not_sent', 'Non sono riuscito a inviarle. Grazie lo stesso.'), r && r.sent ? 'ok' : 'err');
  } catch (e) {
    say(T('nw_not_sent', 'Non sono riuscito a inviarle. Grazie lo stesso.'), 'err');
  }
  const delay = (window.GM_CLOSE_DELAY != null) ? window.GM_CLOSE_DELAY : 1800;
  setTimeout(closeWindow, delay);
}

async function load(data) {
  const id = String((data && data.id) || '');
  try {
    const r = await api(`/notice?lang=${lang()}`);
    if (!r || !r.notice || r.notice.id !== id) throw new Error('gone');
    render(r.notice);
  } catch (_) {
    $('title').textContent = T('nw_gone', 'Questo messaggio non c\'è più.');
    $('btnLater').textContent = T('close', 'Chiudi');
  }
}

$('btnSend').addEventListener('click', send);
$('btnLater').addEventListener('click', dismiss);
$('btnClose').addEventListener('click', dismiss);
$('btnLink').addEventListener('click', () => {
  if (notice && isHttps(notice.link)) window.noticeWindowAPI.openLink(notice.link);
});
$('btnMin').addEventListener('click', () => window.noticeWindowAPI.minimize());
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') dismiss(); });
if (window.noticeWindowAPI && window.noticeWindowAPI.onLoad) window.noticeWindowAPI.onLoad(load);
if (typeof window !== 'undefined') window.GMNotice = { load, render, answers, send, dismiss };
