// whats_new.js — what changed, shown once at the first start after an update.
//
// An update installed itself and the console came back looking the same:
// nobody knew what was new unless they went to read the CHANGELOG. Now the
// first start on a new version shows a few lines, the ones that matter to
// someone using GigaMail, with a link to the whole list, where to write
// when something is wrong and where to leave a star.
//
// - Once per version: the version seen is kept in this console's storage.
// - Never on a first install: there the welcome steps do the talking.
// - A version with no notes here shows nothing: write NOTES at each release
//   (at most MAX_LINES lines, one sentence each, in the three languages).
// - Nothing is sent anywhere: the links open only on a click.
const GMWhatsNew = (() => {
  const SEEN_KEY = 'gm-whats-new-seen';
  const MAX_LINES = 5;
  const CHANGELOG_URL = 'https://github.com/adecubed/gigamail/blob/main/CHANGELOG.md';
  const STAR_URL = 'https://github.com/adecubed/gigamail';
  const CONTACT = 'founder@adecubed.com';

  const NOTES = {
    '0.6.11': {
      it: [
        'Il watcher parte con il computer e segue posta e automazioni; se non ti serve lo spegni in Automazioni.',
        'Il pulsante "Da leggere", accanto alle cartelle, mostra solo le mail non lette.',
        'Negli account Microsoft ci sono anche le sottocartelle, a ogni livello.',
        'Con l\'app chiusa lavora solo il watcher, che usa molta meno memoria di tutto GigaMail aperto.',
        'L\'agente nella console scrive con la tua identità e le tue regole, e regge le richieste lunghe.',
      ],
      en: [
        'The watcher starts with the computer and follows mail and automations; you can turn it off in Automations.',
        'The "To read" button, next to the folders, shows only unread mail.',
        'Microsoft accounts now list their subfolders, at every level.',
        'With the app closed only the watcher runs, and it uses far less memory than the whole of GigaMail open.',
        'The agent in the console writes with your identity and your rules, and copes with long requests.',
      ],
      zh: [
        '监视程序随电脑启动，处理邮件和自动化；不需要时可以在“自动化”中关闭。',
        '文件夹旁边的“待读”按钮只显示未读邮件。',
        'Microsoft 账户现在会列出各级子文件夹。',
        '应用关闭时只有监视程序在运行，占用的内存远少于打开整个 GigaMail。',
        '控制台里的智能体会按照你的身份和规则写邮件，处理较长请求的时间也更充裕。',
      ],
    },
  };

  function T(key, fallback) {
    const t = (typeof window !== 'undefined' && window.i18n && window.i18n.t) ? window.i18n.t(key) : '';
    return (t && t !== key) ? t : fallback;
  }
  function language() {
    let l = 'it';
    try { l = window.localStorage.getItem('ade_lang') || 'it'; } catch (_) { /* default */ }
    return ['it', 'en', 'zh'].includes(l) ? l : 'en';
  }
  function seen() {
    try { return window.localStorage.getItem(SEEN_KEY) || ''; } catch (_) { return ''; }
  }
  function markSeen(version) {
    try { window.localStorage.setItem(SEEN_KEY, String(version)); } catch (_) { /* shown again next time */ }
  }

  /** The lines for a version, in a language (English when it has none). */
  function notesFor(version, lang) {
    const byLang = NOTES[String(version || '')];
    if (!byLang) return [];
    const lines = byLang[lang] || byLang.en || [];
    return lines.filter((l) => typeof l === 'string' && l.trim()).slice(0, MAX_LINES);
  }

  /**
   * What to do at this start: 'show' the notes, only 'mark' the version as
   * seen, or 'none'. `seenVersion` is the last version this console showed
   * or marked; `hasAccounts` tells a first install (the welcome steps are
   * on screen) from someone who updated from a version older than this
   * window, who has never been marked and should see it.
   */
  function decide({ version, seenVersion, hasAccounts, lang }) {
    if (!version || seenVersion === version) return 'none';
    if (!seenVersion && !hasAccounts) return 'mark';
    return notesFor(version, lang).length ? 'show' : 'mark';
  }

  function open(url) {
    try { window.electronAPI.openExternal(url); } catch (_) { /* no bridge: nothing opens */ }
  }
  function node(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = String(text);
    return n;
  }
  function link(text, url) {
    const a = node('a', 'wn-link', text);
    a.href = '#';
    a.addEventListener('click', (e) => { e.preventDefault(); open(url); });
    return a;
  }
  // "before {x} after" with a link in place of {x}; all of it as text
  function sentence(template, linkNode) {
    const p = node('div', 'wn-line');
    const [before, after] = String(template).split('{x}');
    p.append(before || '', linkNode, after || '');
    return p;
  }

  function close() {
    const overlay = document.getElementById('whatsNewOverlay');
    if (overlay) overlay.remove();
  }

  /** Draws the window over the console. Returns false with nothing to say. */
  function show(version, lang) {
    const lines = notesFor(version, lang || language());
    if (!lines.length || document.getElementById('whatsNewOverlay')) return false;
    const overlay = node('div', 'overlay');
    overlay.id = 'whatsNewOverlay';
    const modal = node('div', 'modal');
    modal.style.maxWidth = '480px';
    modal.setAttribute('role', 'dialog');
    modal.setAttribute('aria-labelledby', 'whatsNewTitle');

    const head = node('div', 'modal-hdr');
    const title = node('span', 'modal-title', T('wn_title', 'Novità in GigaMail {v}').replace('{v}', version));
    title.id = 'whatsNewTitle';
    const x = node('button', 'icon-btn', '×');
    x.type = 'button';
    x.title = T('close', 'Chiudi');
    x.addEventListener('click', close);
    head.append(title, x);

    const body = node('div', 'modal-body');
    const list = node('ul', 'wn-list');
    lines.forEach((l) => list.append(node('li', '', l)));
    body.append(list);
    body.append(sentence(T('wn_more', 'Ci sono altre modifiche: {x}.'),
      link(T('wn_more_link', 'guardale tutte qui'), CHANGELOG_URL)));
    body.append(sentence(T('wn_contact', 'Qualcosa non ti convince? Scrivici a {x}.'),
      link(CONTACT, `mailto:${CONTACT}?subject=${encodeURIComponent('GigaMail ' + version)}`)));
    body.append(sentence(T('wn_star', 'Ti piace GigaMail? {x}.'),
      link(T('wn_star_link', 'Metti una stella su GitHub'), STAR_URL)));

    const foot = node('div', 'modal-ftr');
    const spacer = node('span', 'ob-spacer');
    const ok = node('button', 'compose-btn ob-cta-inline', T('wn_ok', 'Ho capito'));
    ok.type = 'button';
    ok.addEventListener('click', close);
    foot.append(spacer, ok);

    modal.append(head, body, foot);
    overlay.append(modal);
    overlay.addEventListener('click', (e) => { if (e.target === overlay) close(); });
    document.body.append(overlay);
    ok.focus();
    return true;
  }

  /**
   * The check at the start of the console. Marks the version before
   * drawing: a window that could not be drawn is not tried at every start.
   */
  async function start({ getVersion, getAccounts }) {
    let version = '';
    try { version = String((await getVersion()) || ''); } catch (_) { return 'none'; }
    const seenVersion = seen();
    if (!version || seenVersion === version) return 'none';
    let hasAccounts = false;
    try {
      const accounts = await getAccounts();
      hasAccounts = Array.isArray(accounts) && accounts.length > 0;
    } catch (_) { return 'none'; }   // backend not ready: asked again at the next start
    const lang = language();
    const what = decide({ version, seenVersion, hasAccounts, lang });
    if (what !== 'none') markSeen(version);
    if (what === 'show') show(version, lang);
    return what;
  }

  return { NOTES, MAX_LINES, SEEN_KEY, CHANGELOG_URL, STAR_URL, CONTACT, notesFor, decide, show, close, start };
})();
if (typeof window !== 'undefined') window.GMWhatsNew = GMWhatsNew;
if (typeof module !== 'undefined' && module.exports) module.exports = GMWhatsNew;
