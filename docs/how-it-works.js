// "How it works": the small comic panel next to the home's hero line opens
// the hand-drawn four-step diagram full size over the page (on a phone it
// can be panned sideways). Without this script the link just opens the
// image.
export const WIDE = '/shots/how-it-works.webp';

const CLOSE = {en: 'Close', it: 'Chiudi', zh: '关闭'};
const ALT = 'How to give your agent GIGA powers on your mail, and keep it safe: '
  + '1 download GigaMail, 2 pick your agent, 3 open the console and add your own accounts, '
  + '4 ask in the GigaMail desktop text area (safer) or in your agent\'s own console (faster); '
  + 'it finds, drafts, books, hides sensitive data, runs automations and encrypts, '
  + 'and waits for your OK before anything goes out.';

export function build(doc, lang) {
  const dlg = doc.createElement('dialog');
  dlg.className = 'how';
  dlg.innerHTML = '<button type="button" class="how-x">×</button>'
    + '<img src="' + WIDE + '" alt="">';
  dlg.querySelector('img').alt = ALT;
  const l = (lang || 'en').slice(0, 2).toLowerCase();
  dlg.querySelector('.how-x').setAttribute('aria-label', CLOSE[l] || CLOSE.en);
  dlg.querySelector('.how-x').addEventListener('click', () => dlg.close());
  dlg.addEventListener('click', (e) => { if (e.target === dlg) dlg.close(); });
  return dlg;
}

export function install(doc = document) {
  const link = doc.querySelector('a[data-how]');
  if (!link) return false;
  let dlg = null;
  link.addEventListener('click', (e) => {
    if (!dlg) {
      dlg = build(doc, doc.documentElement.lang);
      doc.body.append(dlg);
    }
    if (typeof dlg.showModal !== 'function') return;   // old browser: follow the link
    e.preventDefault();
    dlg.showModal();
  });
  return true;
}
