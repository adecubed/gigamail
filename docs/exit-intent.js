// Desktop-only, once per browser, after leaving the top edge of the page.
// Keep the original exit_reason groups for historical reports. When a visitor
// points to a source of friction, detail is a fixed code, never visitor text.
import {analyticsConfig} from './business/analytics-config.js';
import {deviceInfo, track} from './business/analytics.js';

export const SEEN_KEY = 'gm_exit_seen';
export const MIN_MS = 2000;
export const TOP_PX = 10;

const TEXT = {
  en: {
    intro: 'A quick question from Jo',
    title: 'What stopped you from trying GigaMail?',
    note: 'One click is enough, and you can skip. Your answer helps us improve.',
    understand_product: 'I didn’t get what it does', install: 'Downloading or installing it',
    connect_inbox: 'Connecting my mailbox', connect_agent: 'Setting up my AI agent',
    no_agents: 'I don’t use AI agents', not_safe: 'I’m worried about email privacy',
    just_browsing: 'I was just browsing', other: 'Something else',
    will_try: 'I’d like to download it', skip: 'Skip', close: 'Close', thanks: 'Thanks for telling us!'
  },
  it: {
    intro: 'Una domanda da Jo',
    title: 'Cosa ti ha frenato dal provare GigaMail?',
    note: 'Basta un clic, puoi anche saltare. Il tuo commento ci aiuta a migliorare.',
    understand_product: 'Non ho capito a cosa serve', install: 'Scaricarlo o installarlo',
    connect_inbox: 'Collegare la mia casella', connect_agent: 'Configurare il mio agente AI',
    no_agents: 'Non uso agenti AI', not_safe: 'La privacy della mia posta',
    just_browsing: 'Stavo solo dando un’occhiata', other: 'Altro',
    will_try: 'Vorrei scaricarlo', skip: 'Salta', close: 'Chiudi', thanks: 'Grazie per avercelo detto!'
  },
  zh: {
    intro: 'Jo 想问个小问题',
    title: '是什么让你没有试用 GigaMail？',
    note: '点一下就好，也可以跳过。你的意见能帮我们改进。',
    understand_product: '没弄明白它能做什么', install: '下载或安装',
    connect_inbox: '连接我的邮箱', connect_agent: '设置我的 AI 智能体',
    no_agents: '我不用 AI 智能体', not_safe: '我担心邮箱隐私',
    just_browsing: '我只是随便看看', other: '其他原因',
    will_try: '我想下载', skip: '跳过', close: '关闭', thanks: '谢谢你的反馈！'
  },
};

export function homeDownloads(lang) {
  const l = (lang || 'en').slice(0, 2).toLowerCase();
  return (l === 'it' ? '/it.html' : l === 'zh' ? '/zh.html' : '/') + '#download';
}

export const REASONS = ['understand_product', 'install', 'connect_inbox', 'connect_agent',
  'no_agents', 'not_safe', 'just_browsing', 'other'];

const FRICTION = REASONS.slice(0, 4);
function payloadFor(reason) {
  if (FRICTION.includes(reason)) return {text: 'complicated', detail: reason};
  if (reason === 'just_browsing') return {text: 'other', detail: reason};
  return {text: reason};
}

export function textFor(lang) {
  return TEXT[(lang || 'en').slice(0, 2).toLowerCase()] || TEXT.en;
}

function seen(win) {
  try { return win.localStorage.getItem(SEEN_KEY) === '1'; } catch { return true; }
}
function markSeen(win) {
  try { win.localStorage.setItem(SEEN_KEY, '1'); } catch { /* at most once per page */ }
}

export function isExit(e) {
  return !e.relatedTarget && e.clientY <= TOP_PX;
}

export function build(doc, t, answer) {
  const back = doc.createElement('div');
  back.className = 'xi-back';
  back.innerHTML = '<div class="xi" role="dialog" aria-modal="true" aria-labelledby="xi-title" aria-describedby="xi-note">'
    + '<button type="button" class="xi-x">×</button>'
    + '<header class="xi-header"><div class="xi-jo"><img src="/shots/jo-exit.webp" alt="" width="210" height="330"></div>'
    + '<div class="xi-bubble"><p class="xi-intro"></p><h2 class="h" id="xi-title"></h2>'
    + '<p class="xi-note" id="xi-note"></p></div></header>'
    + '<div class="xi-opts"></div><footer class="xi-footer"><button type="button" class="xi-download"></button>'
    + '<button type="button" class="xi-skip"></button></footer>'
    + '<p class="xi-thanks" role="status" hidden></p></div>';
  back.querySelector('h2').textContent = t.title;
  back.querySelector('.xi-intro').textContent = t.intro;
  back.querySelector('.xi-note').textContent = t.note;
  back.querySelector('.xi-x').setAttribute('aria-label', t.close);
  back.querySelector('.xi-skip').textContent = t.skip;
  const download = back.querySelector('.xi-download');
  download.textContent = t.will_try;
  download.dataset.reason = 'will_try';
  download.addEventListener('click', () => answer('will_try'));
  const opts = back.querySelector('.xi-opts');
  for (const key of REASONS) {
    const b = doc.createElement('button');
    b.type = 'button';
    b.className = 'xi-o';
    b.dataset.reason = key;
    b.textContent = t[key];
    b.addEventListener('click', () => answer(key));
    opts.append(b);
  }
  return back;
}

export function install(doc = document, win = window, config = analyticsConfig, now = Date.now) {
  if (deviceInfo(win.navigator).device !== 'desktop' || seen(win)) return false;
  const t = textFor(doc.documentElement.lang);
  const start = now();
  let back = null;
  let previousFocus = null;
  let answered = false;
  const close = () => {
    if (!back) return;
    back.remove();
    back = null;
    doc.removeEventListener('keydown', onKey);
    if (previousFocus?.isConnected) previousFocus.focus();
  };
  const dismiss = () => {
    if (!back) return;
    if (!answered) track('exit_closed', {}, config, win);
    close();
  };
  const onKey = (e) => {
    if (e.key === 'Escape') { e.preventDefault(); dismiss(); return; }
    if (e.key !== 'Tab' || !back) return;
    const buttons = [...back.querySelectorAll('button')].filter(b => !b.closest('[hidden]'));
    const first = buttons[0];
    const last = buttons[buttons.length - 1];
    if (!back.contains(doc.activeElement) || (e.shiftKey && doc.activeElement === first) ||
        (!e.shiftKey && doc.activeElement === last)) {
      e.preventDefault();
      (e.shiftKey ? last : first).focus();
    }
  };
  const answer = (reason) => {
    if (answered) return;
    answered = true;
    track('exit_reason', payloadFor(reason), config, win);
    if (reason === 'will_try') {
      close();
      const cta = doc.querySelector('a.cta');
      if (cta) cta.click(); else win.location.href = homeDownloads(doc.documentElement.lang);
      return;
    }
    back.querySelector('.xi-opts').hidden = true;
    back.querySelector('.xi-footer').hidden = true;
    const thanks = back.querySelector('.xi-thanks');
    thanks.hidden = false;
    thanks.textContent = t.thanks;
    back.querySelector('.xi-x').focus();
    win.setTimeout(close, 1600);
  };
  const onOut = (e) => {
    if (!isExit(e) || now() - start < MIN_MS) return;
    doc.removeEventListener('mouseout', onOut);
    markSeen(win);
    previousFocus = doc.activeElement;
    back = build(doc, t, answer);
    back.addEventListener('click', (ev) => { if (ev.target === back) dismiss(); });
    back.querySelector('.xi-x').addEventListener('click', dismiss);
    back.querySelector('.xi-skip').addEventListener('click', dismiss);
    doc.addEventListener('keydown', onKey);
    doc.body.append(back);
    back.querySelector('.xi-x').focus();
    track('exit_shown', {}, config, win);
  };
  doc.addEventListener('mouseout', onOut);
  return true;
}
