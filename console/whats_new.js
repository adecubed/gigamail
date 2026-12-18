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
        'Puoi allegare file a una richiesta nella barra dell\'agente.',
        'Nella finestra di risposta leggi la mail a cui rispondi e il resto della conversazione.',
        'La ricerca può cercare in tutto l\'archivio sul tuo PC, anche con più parole.',
        'Gli appuntamenti passati restano nel calendario, in qualunque mese.',
        'Una richiesta non scade più mentre la stai correggendo.',
      ],
      en: [
        'You can attach files to a request in the agent bar.',
        'The reply window shows the mail you are answering and the rest of the conversation.',
        'The search box can search the whole archive on your PC, with several words too.',
        'Past appointments stay in the calendar, whichever month you look at.',
        'A request no longer expires while you are correcting it.',
      ],
      zh: [
        '可以在智能体栏的请求中添加附件。',
        '回复窗口会显示你正在回复的邮件以及整个会话的其他邮件。',
        '搜索框可以搜索你电脑上的整个存档，也支持多个词。',
        '过去的日程会保留在日历中，任何月份都能看到。',
        '在你修改请求时，它不会再过期。',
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
