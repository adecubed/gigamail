// whats_new.js — what the startup window says while GigaMail gets ready.
//
// The first start after an install or an update is the slow one: the window
// that waits for the backend (splash.html) uses that time to say what is
// new, or, on a first install, what GigaMail does. Shown once: start_notes.js
// decides when, in the main process. This file has the texts and is loaded by
// both, so it needs neither Node nor a page.
//
// - A version with no notes here shows nothing: write NOTES at each release
//   (at most MAX_LINES of them, in the three languages), each a
//   [title, one short line] pair. They fill two columns.
// - A note can depend on the system: { windows: [...], other: [...] }.
// - Nothing is sent anywhere: the links open only on a click.
const GMWhatsNew = (() => {
  const MAX_LINES = 8;
  const CHANGELOG_URL = 'https://github.com/adecubed/gigamail/blob/main/CHANGELOG.md';
  const STAR_URL = 'https://github.com/adecubed/gigamail';
  const CONTACT = 'founder@adecubed.com';

  const NOTES = {
    '0.6.11': {
      it: [
        ['Da leggere', 'Un pulsante mostra solo le mail non lette.'],
        ['Avvisi anche da chiuso', 'Nuove mail: scegli gli account in Automazioni.'],
        {
          windows: ['Rispondi dalla notifica', 'Scrivi due parole o fai preparare la bozza.'],
          other: ['Appuntamenti passati', 'Restano nel calendario, mese per mese.'],
        },
        ['Conversazione completa', 'La vedi mentre scrivi la risposta.'],
        ['Allegati e agente', 'Dagli i file, o fagli salvare quelli di una mail.'],
        ['Ricerca nell\'archivio', 'Tutta la tua posta, subito, dal tuo PC.'],
        ['OpenBot', 'Avvia GigaMail da lì: lo colleghi nelle impostazioni.'],
        ['18 provider in più', 'Yahoo, iCloud, Alice, TIM, PEC Aruba e altri.'],
      ],
      en: [
        ['To read', 'One button shows only the unread mail.'],
        ['Alerts even when closed', 'New mail: choose the accounts in Automations.'],
        {
          windows: ['Reply from the notification', 'Write a few words or ask for a draft.'],
          other: ['Past appointments', 'They stay in the calendar, month by month.'],
        },
        ['The whole conversation', 'You see it while you write the reply.'],
        ['Attachments and the agent', 'Give it files, or have it save those of a mail.'],
        ['Archive search', 'All your mail, at once, from your PC.'],
        ['OpenBot', 'Start GigaMail from there: connect it in Settings.'],
        ['18 more providers', 'Yahoo, iCloud, Alice, TIM, PEC Aruba and others.'],
      ],
      zh: [
        ['待读', '一个按钮，只显示未读邮件。'],
        ['关闭后也有提醒', '新邮件：在“自动化”中选择账户。'],
        {
          windows: ['从通知直接回复', '写几个字，或让智能体起草。'],
          other: ['过去的约会', '按月保留在日历中。'],
        },
        ['完整的对话', '写回复时就能看到。'],
        ['附件与智能体', '把文件交给它，或让它保存邮件的附件。'],
        ['存档搜索', '在你的电脑上立即搜索全部邮件。'],
        ['OpenBot', '从那里启动 GigaMail：在设置中连接。'],
        ['新增 18 家服务商', 'Yahoo、iCloud、Alice、TIM、PEC Aruba 等。'],
      ],
    },
  };

  // A first install: "what is new" would mean nothing to someone who has
  // never seen GigaMail. The steps that connect a mailbox come after it.
  const WELCOME = {
    it: [
      ['Tutte le tue caselle', 'Microsoft 365, Gmail, iCloud, PEC e ogni IMAP.'],
      ['Il tuo agente', 'Claude Code, Codex o Antigravity, dentro la posta.'],
      ['Decidi tu', 'Invia solo con il tuo ok, o con regole create da te.'],
      ['Risposte come le tue', 'Con il tuo tono, i tuoi listini e documenti.'],
      ['Regole automatiche', 'Bozze o risposte da sole, con limiti e scadenza.'],
      ['Archivio sul tuo PC', 'Mail e allegati, anche se il server li cancella.'],
      ['Calendario e Zoom', 'Propone solo orari liberi e prepara la riunione.'],
      ['Dati sensibili', 'Puoi nascondere IBAN e codici fiscali all\'agente.'],
    ],
    en: [
      ['All your mailboxes', 'Microsoft 365, Gmail, iCloud and any IMAP server.'],
      ['Your own agent', 'Claude Code, Codex or Antigravity in your mail.'],
      ['You decide', 'It sends only with your OK, or by rules you create.'],
      ['Replies like yours', 'In your tone, from your price lists and documents.'],
      ['Automatic rules', 'Drafts or replies by themselves, with limits.'],
      ['An archive on your PC', 'Mail and attachments, kept for good.'],
      ['Calendar and Zoom', 'Offers only free times and prepares the meeting.'],
      ['Sensitive data', 'You can hide IBANs and tax codes from the agent.'],
    ],
    zh: [
      ['所有邮箱', 'Microsoft 365、Gmail、iCloud 和任何 IMAP。'],
      ['你自己的智能体', 'Claude Code、Codex 或 Antigravity。'],
      ['由你决定', '只有你同意，或按你创建的规则，才会发送。'],
      ['像你写的回复', '用你的语气、你的价目表和文件。'],
      ['自动规则', '自动起草或回复，有限额和有效期。'],
      ['存档在你的电脑上', '邮件和附件，服务器删除后也还在。'],
      ['日历和 Zoom', '只提议空闲时间，并准备会议。'],
      ['敏感数据', '可以对智能体隐藏 IBAN 和税号。'],
    ],
  };

  const own = (o, k) => (Object.prototype.hasOwnProperty.call(o, k) ? o[k] : undefined);
  function pick(byLang, lang, windows) {
    if (!byLang) return [];
    return (own(byLang, lang) || byLang.en || [])
      .map((l) => (l && typeof l === 'object' && !Array.isArray(l) ? (windows ? l.windows : l.other) : l))
      .filter((l) => (Array.isArray(l) ? l.length === 2 && l.every((x) => typeof x === 'string' && x.trim()) : typeof l === 'string' && l.trim()))
      .slice(0, MAX_LINES);
  }
  /** The notes for a version, in a language (English when it has none). */
  const notesFor = (version, lang, windows) => pick(own(NOTES, String(version || '')), lang, windows);
  const welcomeFor = (lang) => pick(WELCOME, lang, false);

  return { NOTES, WELCOME, MAX_LINES, CHANGELOG_URL, STAR_URL, CONTACT, notesFor, welcomeFor };
})();
if (typeof window !== 'undefined') window.GMWhatsNew = GMWhatsNew;
if (typeof module !== 'undefined' && module.exports) module.exports = GMWhatsNew;
