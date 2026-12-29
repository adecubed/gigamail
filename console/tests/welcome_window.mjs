// The first start on a data folder shows the welcome and waits for a click
// (start_notes.js). The tests that start the real app press its button the
// way a person does, once it can be pressed.
import WebSocket from 'ws';

const PRESS = "(() => { const b = document.getElementById('open'); if (!b || b.disabled) return false; b.click(); return true; })()";

/** Presses "Open GigaMail" when the window is among the targets. Safe to
 *  call at every poll. Returns whether it was pressed. */
export async function pressOpen(targets) {
  const page = targets.find((t) => t.type === 'page' && /splash\.html\?.*notes=/.test(t.url));
  if (!page) return false;
  return new Promise((resolve) => {
    const ws = new WebSocket(page.webSocketDebuggerUrl);
    const end = (v) => { clearTimeout(timer); resolve(v); try { ws.close(); } catch (_) { /* gone */ } };
    const timer = setTimeout(() => end(false), 3000);
    ws.on('error', () => end(false));
    ws.on('open', () => ws.send(JSON.stringify({ id: 1, method: 'Runtime.evaluate', params: { expression: PRESS, returnByValue: true } })));
    ws.on('message', (m) => { const x = JSON.parse(m.toString()); if (x.id === 1) end(x.result?.result?.value === true); });
  });
}
