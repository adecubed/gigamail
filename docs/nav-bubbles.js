// Comic speech bubbles on the home's section menu: hovering or focusing an
// entry ("Approval", "Calendar"...) shows, in a bubble under it, the one-line
// summary its section already carries (the band's .h line), so the menu
// says what each section is about before you jump to it. Pointer devices
// that cannot hover (phones) get nothing: a tap just follows the link.

export function summaryFor(doc, href) {
  if (!href || href[0] !== '#' || href.length < 2) return '';
  const section = doc.getElementById(href.slice(1));
  const line = section && section.querySelector('.band .h');
  return line ? line.textContent.replace(/\s+/g, ' ').trim() : '';
}

export function install(doc = document, win = window) {
  const nav = doc.querySelector('nav.sections');
  if (!nav) return false;
  if (win.matchMedia && !win.matchMedia('(hover: hover)').matches) return false;
  const bubble = doc.createElement('div');
  bubble.className = 'nav-bubble';
  bubble.setAttribute('role', 'tooltip');
  bubble.id = 'nav-bubble';
  bubble.hidden = true;
  doc.body.append(bubble);
  let tilt = 1;
  const show = (a) => {
    const text = summaryFor(doc, a.getAttribute('href'));
    if (!text) return;
    bubble.textContent = text;
    bubble.hidden = false;
    tilt = -tilt;   // alternate the tilt, like hand-placed panels
    const r = a.getBoundingClientRect();
    const w = bubble.offsetWidth;
    const centre = r.left + r.width / 2;
    const left = Math.max(8, Math.min(centre - w / 2, doc.documentElement.clientWidth - w - 8));
    bubble.style.left = (left + win.scrollX) + 'px';
    bubble.style.top = (r.bottom + win.scrollY + 14) + 'px';
    bubble.style.setProperty('--tail', (centre - left) + 'px');
    bubble.style.setProperty('--tilt', (tilt * 1.2) + 'deg');
    a.setAttribute('aria-describedby', bubble.id);
  };
  const hide = (a) => {
    bubble.hidden = true;
    if (a) a.removeAttribute('aria-describedby');
  };
  for (const a of nav.querySelectorAll('a[href^="#"]')) {
    a.addEventListener('mouseenter', () => show(a));
    a.addEventListener('focus', () => show(a));
    a.addEventListener('mouseleave', () => hide(a));
    a.addEventListener('blur', () => hide(a));
    a.addEventListener('click', () => hide(a));
  }
  doc.addEventListener('keydown', (e) => { if (e.key === 'Escape') hide(); });
  return true;
}
