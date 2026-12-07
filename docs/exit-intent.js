// "Why you leaving?": on a computer, when the pointer leaves the page
// through the top edge (towards the tabs or the close button), a small
// question asks why, once per browser. A click on an answer counts one
// anonymous 'exit_reason' event; closing it counts nothing. Phones get
// nothing: there is no reliable sign that someone is about to leave.
import {analyticsConfig} from './business/analytics-config.js';
import {deviceInfo, track} from './business/analytics.js';

export const SEEN_KEY = 'gm_exit_seen';
export const MIN_MS = 8000;   // no question to someone who just arrived
export const MAX_TEXT = 200;

const TEXT = {
  en: {title: 'Why you leaving?', complicated: 'Looks too complicated', no_agents: "I don't use AI agents",
    not_safe: "Not sure it's safe", other: 'Other', placeholder: 'Tell us in a few words', send: 'Send',
    close: 'Close', thanks: 'Thanks, we read every answer.'},
  it: {title: 'Perché te ne vai?', complicated: 'Sembra troppo complicato', no_agents: 'Non uso agenti AI',
    not_safe: 'Non sono sicuro che sia sicuro', other: 'Altro', placeholder: 'Dicci in poche parole', send: 'Invia',
    close: 'Chiudi', thanks: 'Grazie, leggiamo ogni risposta.'},
  zh: {title: '为什么要走？', complicated: '看起来太复杂', no_agents: '我不用 AI 智能体',
    not_safe: '不确定是否安全', other: '其他', placeholder: '简单说说原因', send: '发送',
    close: '关闭', thanks: '谢谢，每条回答我们都会看。'},
};
export const REASONS = ['complicated', 'no_agents', 'not_safe'];

export function textFor(lang) {
  return TEXT[(lang || 'en').slice(0, 2).toLowerCase()] || TEXT.en;
}

function seen(win) {
  try { return win.localStorage.getItem(SEEN_KEY) === '1'; } catch { return true; }
}
function markSeen(win) {
  try { win.localStorage.setItem(SEEN_KEY, '1'); } catch { /* storage off: shown at most once per page */ }
}

// Leaving through the top edge, with the pointer outside the page.
export function isExit(e) {
  return !e.relatedTarget && e.clientY <= 0;
}

export function build(doc, t, answer) {
  const back = doc.createElement('div');
  back.className = 'xi-back';
  back.innerHTML = '<div class="xi" role="dialog" aria-modal="true">'
    + '<button type="button" class="xi-x">×</button>'
    + '<img src="/shots/leaving.webp" alt="" width="330" height="220">'
    + '<h2 class="h"></h2><div class="xi-opts"></div>'
    + '<form class="xi-other" hidden><input maxlength="' + MAX_TEXT + '"><button type="submit" class="xi-o"></button></form>'
    + '<p class="xi-thanks" hidden></p></div>';
  const box = back.querySelector('.xi');
  box.setAttribute('aria-label', t.title);
  back.querySelector('h2').textContent = t.title;
  back.querySelector('.xi-x').setAttribute('aria-label', t.close);
  const opts = back.querySelector('.xi-opts');
  const form = back.querySelector('.xi-other');
  const input = form.querySelector('input');
  input.placeholder = t.placeholder;
  input.setAttribute('aria-label', t.other);
  form.querySelector('button').textContent = t.send;
  for (const key of [...REASONS, 'other']) {
    const b = doc.createElement('button');
    b.type = 'button';
    b.className = 'xi-o';
    b.dataset.reason = key;
    b.textContent = t[key];
    b.addEventListener('click', () => {
      if (key !== 'other') { answer(key); return; }
      form.hidden = false;
      b.hidden = true;
      input.focus();
    });
    opts.append(b);
  }
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const words = input.value.trim().slice(0, MAX_TEXT);
    if (words) answer('other', words);
  });
  return back;
}

export function install(doc = document, win = window, config = analyticsConfig, now = Date.now) {
  if (deviceInfo(win.navigator).device !== 'desktop' || seen(win)) return false;
  const t = textFor(doc.documentElement.lang);
  const start = now();
  let back = null;
  const close = () => {
    if (!back) return;
    back.remove();
    back = null;
    doc.removeEventListener('keydown', onKey);
  };
  const onKey = (e) => { if (e.key === 'Escape') close(); };
  const answer = (reason, words) => {
    track('exit_reason', words ? {text: reason, detail: words} : {text: reason}, config, win);
    back.querySelector('.xi-opts').hidden = true;
    back.querySelector('.xi-other').hidden = true;
    const thanks = back.querySelector('.xi-thanks');
    thanks.textContent = t.thanks;
    thanks.hidden = false;
    win.setTimeout(close, 1600);
  };
  const onOut = (e) => {
    if (!isExit(e) || now() - start < MIN_MS) return;
    doc.removeEventListener('mouseout', onOut);
    markSeen(win);
    back = build(doc, t, answer);
    back.addEventListener('click', (ev) => { if (ev.target === back) close(); });
    back.querySelector('.xi-x').addEventListener('click', close);
    doc.addEventListener('keydown', onKey);
    doc.body.append(back);
  };
  doc.addEventListener('mouseout', onOut);
  return true;
}
