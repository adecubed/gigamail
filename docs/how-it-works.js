// "How it works": the small comic panel next to the home's hero line opens
// the hand-drawn four-step diagram full size over the page (on a phone it
// can be panned sideways). When the link carries data-how-video, the panel
// is a muted looping video and the dialog plays that video with sound and
// controls instead. Without this script the link just opens its target.
export const WIDE = '/shots/how-it-works.webp';

const CLOSE = {en: 'Close', it: 'Chiudi', zh: '关闭'};
const ALT = 'How to give your agent GIGA powers on your mail, and keep it safe: '
  + '1 download GigaMail, 2 connect your own inbox (credentials stay on your computer), 3 bring your agent, '
  + '4 ask in the GigaMail desktop text area (safer) or in your agent\'s own console (faster); '
  + 'it finds, drafts, books, hides sensitive data, runs automations and encrypts, '
  + 'and waits for your OK before anything goes out.';

export function build(doc, lang, video) {
  const dlg = doc.createElement('dialog');
  dlg.className = video ? 'how how-video' : 'how';
  dlg.innerHTML = '<button type="button" class="how-x">×</button>';
  if (video) {
    const v = doc.createElement('video');
    v.src = video;
    v.controls = true;
    v.playsInline = true;
    v.setAttribute('playsinline', '');
    v.setAttribute('aria-label', ALT);
    dlg.append(v);
    dlg.addEventListener('close', () => { if (typeof v.pause === 'function') v.pause(); });
  } else {
    const img = doc.createElement('img');
    img.src = WIDE;
    img.alt = ALT;
    dlg.append(img);
  }
  const l = (lang || 'en').slice(0, 2).toLowerCase();
  dlg.querySelector('.how-x').setAttribute('aria-label', CLOSE[l] || CLOSE.en);
  dlg.querySelector('.how-x').addEventListener('click', () => dlg.close());
  dlg.addEventListener('click', (e) => { if (e.target === dlg) dlg.close(); });
  return dlg;
}

function playFromStart(v) {
  try { v.currentTime = 0; } catch (e) { /* not loaded yet */ }
  v.muted = false;
  const p = typeof v.play === 'function' ? v.play() : null;
  if (p && p.catch) p.catch(() => {});
}

export function install(doc = document) {
  const link = doc.querySelector('a[data-how]');
  if (!link) return false;
  const video = link.getAttribute('data-how-video');
  const thumb = link.querySelector('video');
  let dlg = null;
  link.addEventListener('click', (e) => {
    if (!dlg) {
      dlg = build(doc, doc.documentElement.lang, video);
      doc.body.append(dlg);
      if (thumb) dlg.addEventListener('close', () => { const p = thumb.play && thumb.play(); if (p && p.catch) p.catch(() => {}); });
    }
    if (typeof dlg.showModal !== 'function') return;   // old browser: follow the link
    e.preventDefault();
    dlg.showModal();
    if (video) {
      if (thumb && typeof thumb.pause === 'function') thumb.pause();
      playFromStart(dlg.querySelector('video'));
    }
  });
  return true;
}
