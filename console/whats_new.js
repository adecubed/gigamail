// whats_new.js — what the startup window says while GigaMail gets ready.
//
// The first start after an install or an update is the slow one: the window
// that waits for the backend (splash.html) uses that time to say what is
// new, or, on a first install, what GigaMail does. Shown once: start_notes.js
// decides when, in the main process. This file has the texts and is loaded by
// both, so it needs neither Node nor a page.
//
// - A version with no notes here shows nothing: write NOTES at each release
//   (at most MAX_LINES lines, one sentence each, in the three languages).
// - A line can depend on the system: { windows: '...', other: '...' }.
// - Nothing is sent anywhere: the links open only on a click.
const GMWhatsNew = (() => {
  const MAX_LINES = 5;
  const CHANGELOG_URL = 'https://github.com/adecubed/gigamail/blob/main/CHANGELOG.md';
  const STAR_URL = 'https://github.com/adecubed/gigamail';
  const CONTACT = 'founder@adecubed.com';

  const NOTES = {
    '0.6.11': {
      it: [
        'GigaMail ti avvisa delle nuove mail anche da chiuso: scegli per quali account in Automazioni.',
        {
          windows: 'Dalla notifica premi Rispondi: scrivi due parole o fai preparare la bozza. Parte solo se la approvi.',
          other: 'Il pulsante "Da leggere", accanto alle cartelle, mostra solo le mail non lette.',
        },
        'Il watcher si avvia con il computer; se non ti serve, lo spegni in Automazioni.',
        'Quando chiudi la finestra GigaMail libera molta memoria: resta acceso solo il watcher.',
        'L\'agente può salvare gli allegati di una mail in una cartella del PC, dopo il tuo ok.',
      ],
      en: [
        'GigaMail tells you about new mail even when it is closed: choose the accounts in Automations.',
        {
          windows: 'Press Reply on the notification: write a few words or ask for a draft. It goes only if you approve it.',
          other: 'The "To read" button, next to the folders, shows only unread mail.',
        },
        'The watcher starts with the computer; if you do not need it, turn it off in Automations.',
        'Closing the window frees a lot of memory: only the watcher keeps running.',
        'The agent can save a mail\'s attachments into a folder of your PC, after your OK.',
      ],
      zh: [
        '即使 GigaMail 已关闭，也会通知你有新邮件：在“自动化”中选择账户。',
        {
          windows: '在通知上点“回复”：写几个字，或让智能体起草。只有你批准后才会发送。',
          other: '文件夹旁边的“待读”按钮只显示未读邮件。',
        },
        '监视程序随电脑启动；不需要时可以在“自动化”中关闭。',
        '关闭窗口会释放大量内存：只有监视程序继续运行。',
        '经你同意后，智能体可以把邮件附件保存到电脑的文件夹中。',
      ],
    },
  };

  // A first install: "what is new" would mean nothing to someone who has
  // never seen GigaMail. The steps that connect a mailbox come after it.
  const WELCOME = {
    it: [
      'Tutte le tue caselle in un posto solo: Microsoft, Gmail e le altre.',
      'L\'agente legge, cerca e prepara le risposte.',
      'L\'agente non invia niente da solo: approvi tu ogni richiesta, o le regole automatiche che crei.',
      'Le tue mail non passano da server nostri: l\'archivio è sul tuo computer.',
    ],
    en: [
      'All your mailboxes in one place: Microsoft, Gmail and the others.',
      'The agent reads, searches and prepares the replies.',
      'The agent sends nothing by itself: you approve each request, or the automatic rules you create.',
      'Your mail does not go through servers of ours: the archive is on your computer.',
    ],
    zh: [
      '所有邮箱集中在一处：Microsoft、Gmail 及其他。',
      '智能体帮你阅读、搜索并准备回复。',
      '智能体不会自行发送：每个请求由你批准，或由你创建的自动规则处理。',
      '你的邮件不经过我们的服务器：存档保存在你的电脑上。',
    ],
  };

  const own = (o, k) => (Object.prototype.hasOwnProperty.call(o, k) ? o[k] : undefined);
  function pick(byLang, lang, windows) {
    if (!byLang) return [];
    return (own(byLang, lang) || byLang.en || [])
      .map((l) => (l && typeof l === 'object' ? (windows ? l.windows : l.other) : l))
      .filter((l) => typeof l === 'string' && l.trim())
      .slice(0, MAX_LINES);
  }
  /** The lines for a version, in a language (English when it has none). */
  const notesFor = (version, lang, windows) => pick(own(NOTES, String(version || '')), lang, windows);
  const welcomeFor = (lang) => pick(WELCOME, lang, false);

  return { NOTES, WELCOME, MAX_LINES, CHANGELOG_URL, STAR_URL, CONTACT, notesFor, welcomeFor };
})();
if (typeof window !== 'undefined') window.GMWhatsNew = GMWhatsNew;
if (typeof module !== 'undefined' && module.exports) module.exports = GMWhatsNew;
