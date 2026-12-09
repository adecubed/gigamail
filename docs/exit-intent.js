// "Why you leaving?": on a computer, when the pointer leaves the page
// through the top edge (towards the tabs or the close button), a small
// question asks why, once per browser. A click on an answer counts one
// anonymous 'exit_reason' event. Showing it counts one 'exit_shown', closing
// it without an answer one 'exit_closed'; neither carries anything else. "Downloading
// GigaMail" also starts the download, through the page's main button. Phones get
// nothing: there is no reliable sign that someone is about to leave.
import {analyticsConfig} from './business/analytics-config.js';
import {deviceInfo, track} from './business/analytics.js';

export const SEEN_KEY = 'gm_exit_seen';
export const MIN_MS = 2000;   // no question to someone who just arrived
export const TOP_PX = 10;     // a fast exit can be last seen a few pixels below the edge
export const MAX_TEXT = 200;

const TEXT = {
  en: {title: 'Why you leaving?!', note: "We're a young open-source project: your feedback helps us.",
    complicated: "Too complicated. I'm out.", no_agents: 'AI agents? In this economy?',
    not_safe: 'Give an AI my inbox? lol no.', will_try: 'Cool meme. Downloading GigaMail.', other: 'Other',
    placeholder: 'Other? Write it here...', send: 'Send', close: 'Close', thanks: "Noted. We'll cry about it later."},
  it: {title: 'Perché te ne vai?!', note: 'Siamo un progetto open source giovane: il tuo feedback ci aiuta.',
    complicated: 'Troppo complicato, ciao.', no_agents: 'Agenti AI? Anche no.',
    not_safe: "Dare la mia posta a un'AI? Ma figurati.", will_try: 'Bel meme. Scarico GigaMail.', other: 'Altro',
    placeholder: 'Altro? Scrivilo qui...', send: 'Invia', close: 'Chiudi', thanks: 'Ricevuto. Piangeremo dopo.'},
  zh: {title: '为什么要走？！', note: '我们是一个年轻的开源项目，你的反馈对我们有帮助。',
    complicated: '太复杂了，溜了。', no_agents: 'AI 智能体？不需要。',
    not_safe: '把邮箱交给 AI？算了吧。', will_try: '表情包不错，我下载 GigaMail。', other: '其他',
    placeholder: '其他？写在这里……', send: '发送', close: '关闭', thanks: '收到。我们待会儿再哭。'},
};
// Pages without a main download button send "Downloading GigaMail" to the
// download section of the home in the page's language.
export function homeDownloads(lang) {
  const l = (lang || 'en').slice(0, 2).toLowerCase();
  return (l === 'it' ? '/it.html' : l === 'zh' ? '/zh.html' : '/') + '#download';
}
export const REASONS = ['complicated', 'no_agents', 'not_safe', 'will_try'];

export function textFor(lang) {
  return TEXT[(lang || 'en').slice(0, 2).toLowerCase()] || TEXT.en;
}

function seen(win) {
  try { return win.localStorage.getItem(SEEN_KEY) === '1'; } catch { return true; }
}
function markSeen(win) {
  try { win.localStorage.setItem(SEEN_KEY, '1'); } catch { /* storage off: shown at most once per page */ }
}

// Leaving the window (no element to go to) through the top edge, or within
// TOP_PX of it: a fast pointer is often last seen just below the edge.
export function isExit(e) {
  return !e.relatedTarget && e.clientY <= TOP_PX;
}

export function build(doc, t, answer) {
  const back = doc.createElement('div');
  back.className = 'xi-back';
  back.innerHTML = '<div class="xi" role="dialog" aria-modal="true">'
    + '<button type="button" class="xi-x">×</button>'
    + '<img src="/shots/leaving.webp" alt="" width="330" height="220">'
    + '<h2 class="h"></h2><div class="xi-opts"></div>'
    + '<form class="xi-other"><input maxlength="' + MAX_TEXT + '"><button type="submit" class="xi-o"></button></form>'
    + '<p class="xi-thanks" hidden></p><p class="xi-note"></p></div>';
  const box = back.querySelector('.xi');
  box.setAttribute('aria-label', t.title);
  back.querySelector('h2').textContent = t.title;
  back.querySelector('.xi-note').textContent = t.note;
  back.querySelector('.xi-x').setAttribute('aria-label', t.close);
  const opts = back.querySelector('.xi-opts');
  const form = back.querySelector('.xi-other');
  const input = form.querySelector('input');
  input.placeholder = t.placeholder;
  input.setAttribute('aria-label', t.other);
  form.querySelector('button').textContent = t.send;
  // Other is a box to write in, always open under the answers.
  for (const key of REASONS) {
    const b = doc.createElement('button');
    b.type = 'button';
    b.className = 'xi-o';
    b.dataset.reason = key;
    b.textContent = t[key];
    b.addEventListener('click', () => answer(key));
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
  let answered = false;
  // Closed by the visitor (×, Escape, a click outside) before any answer.
  const dismiss = () => {
    if (!back) return;
    if (!answered) track('exit_closed', {}, config, win);
    close();
  };
  const onKey = (e) => { if (e.key === 'Escape') dismiss(); };
  const answer = (reason, words) => {
    answered = true;
    track('exit_reason', words ? {text: reason, detail: words} : {text: reason}, config, win);
    if (reason === 'will_try') {
      // Straight to the download: the page's main button already points at
      // this visitor's installer and counts the click like any other.
      close();
      const cta = doc.querySelector('a.cta');
      if (cta) cta.click(); else win.location.href = homeDownloads(doc.documentElement.lang);
      return;
    }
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
    back.addEventListener('click', (ev) => { if (ev.target === back) dismiss(); });
    back.querySelector('.xi-x').addEventListener('click', dismiss);
    doc.addEventListener('keydown', onKey);
    doc.body.append(back);
    track('exit_shown', {}, config, win);
  };
  doc.addEventListener('mouseout', onOut);
  return true;
}
