// openbot_connect.js: the "Connect" button for OpenBot, in the settings.
// OpenBot's app catalog gives every user the same command,
// ~/.gigamail/bin/gigamail-server. The backend writes that launcher only
// when the user asks for it here (core/home_launcher.py): nobody else gets
// a new program in the home folder.
(function () {
  const API = () => window.GIGAMAIL_API || 'http://127.0.0.1:8002';
  const tr = (key, fallback) => (typeof T === 'function' ? T(key, fallback) : fallback);

  /** The status text and class, from GET /agent/openbot. */
  function label(st) {
    if (!st) return { cls: 'err', text: tr('codex_unknown', 'stato sconosciuto') };
    if (st.error) return { cls: 'err', text: st.error };
    if (!st.available) return { cls: 'warn', text: tr('openbot_desktop_only', "solo con l'app desktop di GigaMail") };
    if (st.connected) return { cls: 'ok', text: `${tr('openbot_ok', 'collegato: in OpenBot il comando è')} ${st.command}` };
    if (st.present) return { cls: 'warn', text: tr('codex_other', 'punta a un altro GigaMail') };
    return { cls: 'warn', text: tr('codex_off', 'non collegato') };
  }

  async function call(path, opts) {
    const r = await fetch(API() + path, opts);
    let data = null;
    try { data = await r.json(); } catch (_) { /* no body */ }
    if (!r.ok) throw new Error((data && data.detail) || `HTTP ${r.status}`);
    return data;
  }

  function show(statusEl, btn, st, error) {
    const base = statusEl.dataset.base || '';
    const l = error ? { cls: 'err', text: error } : label(st);
    statusEl.textContent = l.text;
    statusEl.className = `${base} ${l.cls}`.trim();
    btn.textContent = st && st.connected ? tr('codex_reconnect', 'Ricollega') : tr('codex_connect', 'Collega');
    // Outside the desktop app there is nothing to write.
    if (st) btn.disabled = !st.available;
  }

  /** Binds button and status; returns the function that reads the status again. */
  function bind(statusId, btnId) {
    const statusEl = document.getElementById(statusId);
    const btn = document.getElementById(btnId);
    if (!statusEl || !btn) return () => {};
    statusEl.dataset.base = statusEl.className;
    btn.addEventListener('click', async () => {
      btn.disabled = true;
      try {
        show(statusEl, btn, await call('/agent/openbot/connect', { method: 'POST' }));
      } catch (e) {
        btn.disabled = false;
        show(statusEl, btn, null, e.message || String(e));
      }
    });
    return async () => {
      try { show(statusEl, btn, await call('/agent/openbot')); }
      catch (e) { show(statusEl, btn, null, e.message || String(e)); }
    };
  }

  const OpenbotConnect = { bind, label };
  if (typeof window !== 'undefined') window.OpenbotConnect = OpenbotConnect;
  if (typeof module !== 'undefined' && module.exports) module.exports = OpenbotConnect;
})();
