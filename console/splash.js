// The window shown while the backend starts: the console waits for it before
// opening. The language is the one chosen in the console, or the system's
// (?lang=) on a first start; a second line says that a first start takes
// longer: after a while, or at once when this is known to be one.
//
// With ?notes=update or ?notes=welcome (start_notes.js) it is larger and
// also says what is new, or what GigaMail does. Then it does not go away by
// itself: on a fast computer the notes would last a second. The button works
// once GigaMail is ready, or has taken too long.
(function () {
  const TEXTS = {
    it: { msg: 'GigaMail si sta avviando…', slow: 'Il primo avvio dopo un\'installazione o un aggiornamento può richiedere qualche secondo in più.',
      first: { update: 'Il primo avvio dopo un aggiornamento è un po\' più lento. Succede solo questa volta.', welcome: 'Il primo avvio dopo l\'installazione è un po\' più lento. Succede solo questa volta.' },
      update: 'Novità in GigaMail {v}', welcome: 'Ti diamo il benvenuto in GigaMail', ready: 'GigaMail è pronto.', late: 'GigaMail ci sta mettendo più del solito.', anyway: 'Puoi aprirlo lo stesso: la posta potrebbe comparire tra poco.', open: 'Apri GigaMail',
      all: 'Altro', write: 'Scrivici', soon: 'La mail si apre appena GigaMail è pronto.', star: 'Metti una stella su GitHub', why: '(aiuta altri a trovare GigaMail)' },
    en: { msg: 'GigaMail is getting ready…', slow: 'The first start after an install or an update can take a few more seconds.',
      first: { update: 'The first start after an update is a little slower. It happens only this time.', welcome: 'The first start after the install is a little slower. It happens only this time.' },
      update: 'New in GigaMail {v}', welcome: 'Welcome to GigaMail', ready: 'GigaMail is ready.', late: 'GigaMail is taking longer than usual.', anyway: 'You can open it anyway: your mail may show up in a moment.', open: 'Open GigaMail',
      all: 'More', write: 'Write to us', soon: 'The mail opens as soon as GigaMail is ready.', star: 'Star it on GitHub', why: '(helps others find GigaMail)' },
    zh: { msg: 'GigaMail 正在启动…', slow: '安装或更新后的首次启动可能需要多几秒钟。',
      first: { update: '更新后的首次启动会稍慢一些，仅此一次。', welcome: '安装后的首次启动会稍慢一些，仅此一次。' },
      update: 'GigaMail {v} 的新功能', welcome: '欢迎使用 GigaMail', ready: 'GigaMail 已就绪。', late: 'GigaMail 的启动时间比平时长。', anyway: '您仍可打开它，邮件可能稍后显示。', open: '打开 GigaMail',
      all: '更多', write: '联系我们', soon: 'GigaMail 就绪后会打开邮件。', star: '在 GitHub 上加星', why: '（让更多人发现 GigaMail）' },
  };
  const has = (l) => Object.prototype.hasOwnProperty.call(TEXTS, l);
  const query = new URLSearchParams(location.search);
  let lang = '';
  try { lang = localStorage.getItem('ade_lang') || ''; } catch (_) { /* no storage: the system's */ }
  if (!has(lang)) lang = query.get('lang');
  if (!has(lang)) lang = 'en';
  const t = TEXTS[lang];
  const $ = (id) => document.getElementById(id);
  document.documentElement.lang = lang;
  $('msg').textContent = t.msg;
  const slow = setTimeout(() => { $('sub').textContent = t.slow; }, 6000);

  const kind = query.get('notes');
  if (kind !== 'update' && kind !== 'welcome') return;
  // this is that first start: said at once, not after a while
  clearTimeout(slow);
  $('sub').textContent = t.first[kind];
  const wn = window.GMWhatsNew;
  const version = query.get('v') || '';
  document.body.classList.add('with-notes');
  $('notes').hidden = false;
  $('title').textContent = t[kind].replace('{v}', version);
  const lines = kind === 'update' ? wn.notesFor(version, lang, query.get('os') === 'win32') : wn.welcomeFor(lang);
  lines.forEach((line) => {
    const li = document.createElement('li');
    const title = document.createElement('b');
    title.textContent = line[0];
    li.append(title, line[1]);
    $('lines').append(li);
  });
  const button = $('open');
  if (kind === 'update') {
    // window.open is refused by the main process, which hands safe links to
    // the system's browser (hardenWindow). Writing to us is GigaMail's own
    // job: a mailto: link would open another mail program.
    [[t.all, wn.CHANGELOG_URL],
      [t.write, ''],
      [t.star, wn.STAR_URL, 'star']].forEach(([text, href, icon]) => {
      const a = document.createElement('a');
      a.textContent = text; a.href = href || '#';
      if (href) { a.target = '_blank'; a.rel = 'noopener'; }
      else a.addEventListener('click', (e) => {
        e.preventDefault();
        if (button.disabled) $('sub').textContent = t.soon;
        window.startAPI.write();
      });
      if (icon) a.className = icon;
      $('links').append(a);
    });
    const why = document.createElement('span');
    why.className = 'why'; why.textContent = t.why;
    $('links').append(why);
  }
  button.textContent = t.open;
  button.addEventListener('click', () => { button.disabled = true; window.startAPI.open(); });
  window.startAPI.ready().then((up) => {
    // The wait has a limit: past it the console opens anyway, not ready yet.
    document.body.classList.toggle('ready', up === true);
    $('msg').textContent = up === true ? t.ready : t.late;
    $('sub').textContent = up === true ? '' : t.anyway;
    button.disabled = false;
    button.focus();
  });
})();
