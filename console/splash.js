// The window shown while the backend starts: the console waits for it before
// opening, and until now there was nothing on screen in the meantime. The
// main process picks the language (?lang=) from the system's; after a while
// a second line says that a first start takes longer.
(function () {
  const TEXTS = {
    it: { msg: 'GigaMail si sta avviando…', slow: 'Il primo avvio dopo un\'installazione o un aggiornamento può richiedere qualche secondo in più.' },
    en: { msg: 'GigaMail is getting ready…', slow: 'The first start after an install or an update can take a few more seconds.' },
    zh: { msg: 'GigaMail 正在启动…', slow: '安装或更新后的首次启动可能需要多几秒钟。' },
  };
  const lang = new URLSearchParams(location.search).get('lang');
  const t = TEXTS[lang] || TEXTS.en;
  document.documentElement.lang = TEXTS[lang] ? lang : 'en';
  document.getElementById('msg').textContent = t.msg;
  setTimeout(() => { document.getElementById('sub').textContent = t.slow; }, 6000);
})();
