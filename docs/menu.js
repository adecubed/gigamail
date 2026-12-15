// The top bar's sections on narrow screens. Below 1240 px the links in
// .topnav do not fit and are hidden (home.css), so a Menu button next to
// Download opens them as a list under the bar. The button is added here,
// so a page without scripts keeps the bar as it was.

const LABELS = { en: 'Menu', it: 'Menu', zh: '菜单' };

export function labelFor(lang) {
  return LABELS[String(lang || '').slice(0, 2).toLowerCase()] || LABELS.en;
}

export function addMenu(doc) {
  const bar = doc.querySelector('.topbar');
  const nav = bar && bar.querySelector('.topnav');
  if (!nav || bar.querySelector('.menu-btn')) return null;
  if (!nav.id) nav.id = 'topnav';
  const btn = doc.createElement('button');
  btn.type = 'button';
  btn.className = 'menu-btn';
  btn.setAttribute('aria-expanded', 'false');
  btn.setAttribute('aria-controls', nav.id);
  btn.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>';
  const text = doc.createElement('span');
  text.textContent = labelFor(doc.documentElement.lang);
  btn.appendChild(text);
  const set = (open) => {
    bar.classList.toggle('menu-open', open);
    btn.setAttribute('aria-expanded', String(open));
  };
  btn.addEventListener('click', () => set(!bar.classList.contains('menu-open')));
  nav.addEventListener('click', (e) => { if (e.target.closest('a')) set(false); });
  doc.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && bar.classList.contains('menu-open')) { set(false); btn.focus(); }
  });
  doc.addEventListener('click', (e) => { if (!bar.contains(e.target)) set(false); });
  // Right of GitHub, just before Download; on narrow screens home.css moves
  // GitHub next to the logo.
  const download = bar.querySelector('.btn-primary');
  if (download) download.before(btn); else nav.before(btn);
  return btn;
}

// The bar's Download button starts the download for the visitor's system:
// Windows gets the .exe (the install page offers the Microsoft Store too,
// for when Windows blocks it), macOS gets the Apple Silicon
// .dmg (Intel cannot be told apart in a browser; the install page lists it)
// and Linux the .deb. Phones, tablets and anything unknown keep the link to
// the page's download section, as do visitors without scripts.
const RELEASE = 'https://github.com/adecubed/gigamail/releases/latest/download/';

export function installerFor(nav) {
  const ua = (nav && nav.userAgent) || '';
  const touch = ((nav && nav.maxTouchPoints) || 0) > 1;
  if (/Android|iPhone|iPad|iPod|Mobile/i.test(ua)) return '';
  if (/Windows/i.test(ua)) return RELEASE + 'GigaMail-Setup.exe';
  if (/Macintosh|Mac OS X/i.test(ua)) return touch ? '' : RELEASE + 'GigaMail-arm64.dmg';
  if (/Linux/i.test(ua)) return RELEASE + 'GigaMail-amd64.deb';
  return '';
}

export function pointDownload(doc, nav) {
  const bar = doc.querySelector('.topbar');
  const download = bar && bar.querySelector('a.btn-primary[href*="#install"], a.btn-primary[href="#step-get"]');
  const href = installerFor(nav);
  if (!download || !href) return null;
  download.href = href;
  download.rel = 'noopener';
  return download;
}

if (typeof document !== 'undefined') {
  const ready = () => { addMenu(document); pointDownload(document, navigator); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ready);
  else ready();
}
