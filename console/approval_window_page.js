// approval_window_page.js — the popup a toast button opens for a request
// waiting for approval (Read, Approve, Edit, Reject), in the console's own
// style instead of a terminal. The decision goes to the backend as a
// console click: Approve needs no Hello unless the user asked for it.
const API = window.GIGAMAIL_API || 'http://127.0.0.1:8002';
const $ = (id) => document.getElementById(id);
let current = null;      // the request record
let action = 'show';
let editing = false;     // the edit box is open: the text can be corrected in place
let added = [];          // files the person adds while editing: {name, data_b64, size}
const MAIL_TOOLS = ['send_mail', 'reply_mail'];
// Mails that arrived in the thread after a reply that waited was drafted
// (the backend's /thread; nothing for a reply approved soon after its
// draft). They are shown next to the draft and Approve stays on: it sends
// their token, so a mail arriving after the window opened asks again. The
// draft itself never changes.
let thread = null;

function T(key, fallback) {
  const t = window.i18n && window.i18n.t ? window.i18n.t(key) : '';
  return (t && t !== key) ? t : fallback;
}
function addressOf(v) {
  if (!v) return '';
  if (Array.isArray(v)) return v.map(addressOf).filter(Boolean).join(', ');
  if (typeof v === 'object') return String(v.address || v.email || (v.emailAddress && v.emailAddress.address) || '');
  return String(v);
}
async function api(path, opts = {}) {
  const r = await fetch(`${API}${path}`, { headers: { 'Content-Type': 'application/json' }, ...opts });
  let data = null;
  try { data = await r.json(); } catch (_) { data = null; }
  if (!r.ok) {
    const err = new Error((data && (data.detail || data.error)) || `HTTP ${r.status}`);
    err.status = r.status;   // the backend answered: not a backend still starting
    throw err;
  }
  return data;
}

// The first read of the request, when the console was started by the toast
// button: the backend may still be starting (over 20 seconds on the first
// start after an install or an update). A read with no answer is tried
// again instead of calling the request old. No abort: a slow read is left
// to end by itself.
const tuned = (key, fallback) => ((typeof window !== 'undefined' && window[key] != null) ? window[key] : fallback);
const LOAD_TIMEOUT = tuned('GM_LOAD_TIMEOUT', 4000);
const LOAD_RETRY_DELAY = tuned('GM_LOAD_RETRY_DELAY', 1000);
const LOAD_GIVE_UP = tuned('GM_LOAD_GIVE_UP', 60000);
const DECISION_BUTTONS = ['btnApprove', 'btnSave', 'btnReject', 'btnEdit', 'btnNote'];

function loadState(text, cls) {
  $('state').textContent = text;
  $('state').className = `field-value state ${cls}`;
  DECISION_BUTTONS.forEach((id) => { $(id).disabled = true; });
}

async function firstRead(requestId) {
  const started = Date.now();
  for (;;) {
    try {
      return await Promise.race([
        api(`/approvals/${encodeURIComponent(requestId)}`),
        new Promise((_, reject) => { setTimeout(() => reject(new Error('no answer')), LOAD_TIMEOUT); }),
      ]);
    } catch (e) {
      if (e && e.status) throw e;
      if (Date.now() - started >= LOAD_GIVE_UP) { e.unreachable = true; throw e; }
      loadState(T('aw_starting', 'GigaMail sta partendo: un attimo…'), 'warn');
      await new Promise((resolve) => { setTimeout(resolve, LOAD_RETRY_DELAY); });
    }
  }
}

function stateOf(rec) {
  const now = Date.now() / 1000;
  const expired = rec.expired || (rec.expires_at && rec.expires_at <= now);
  if (rec.tool === 'web_search' && (rec.status === 'executed' || rec.status === 'approved')) {
    // an internet search is not sent: it ran, or it is running (up to two minutes)
    if (rec.status === 'executed' && rec.execution_outcome === 'ok') return { cls: 'ok', text: T('st_searched', 'ricerca eseguita') };
    if (rec.status === 'executed' && rec.execution_outcome === 'dryrun') return { cls: 'warn', text: T('st_dryrun', 'prova, non inviata') };
    if (rec.status === 'executed' && rec.execution_outcome) return { cls: 'err', text: T('st_search_failed', 'ricerca fallita') };
    return { cls: 'warn', text: T('st_web_searching', 'ricerca su internet in corso') };
  }
  if (rec.status === 'executed') {
    // attachments saved to a folder of the PC are not sent
    if (rec.execution_outcome === 'ok' && rec.tool === 'save_attachments') return { cls: 'ok', text: T('st_saved', 'allegati salvati') };
    if (rec.execution_outcome && rec.execution_outcome !== 'dryrun' && rec.tool === 'save_attachments') {
      const some = rec.provider_result && Array.isArray(rec.provider_result.saved) && rec.provider_result.saved.length;
      return some
        ? { cls: 'err', text: T('st_save_partial', 'salvataggio parziale') }
        : { cls: 'err', text: T('st_save_failed', 'salvataggio fallito') };
    }
    if (rec.execution_outcome === 'ok') return { cls: 'ok', text: T('st_sent', 'inviata') };
    if (rec.execution_outcome === 'dryrun') return { cls: 'warn', text: T('st_dryrun', 'prova, non inviata') };
    if (rec.execution_outcome) return { cls: 'err', text: T('st_send_failed', 'invio fallito') };
    return { cls: 'warn', text: T('st_executing', 'in esecuzione') };
  }
  if (rec.status === 'approved') return { cls: 'warn', text: T('st_approved_watcher', 'approvata, la invia il watcher') };
  if (rec.status === 'rejected') return { cls: 'err', text: T('st_rejected', 'rifiutata') };
  if (rec.status === 'pending' && expired) return { cls: 'err', text: T('st_expired', 'scaduta senza decisione') };
  if (rec.status === 'pending') {
    const left = Math.max(0, Math.round((rec.expires_at || now) - now));
    if (rec.saved_at && left >= 86400) {
      return { cls: '', text: `${T('pending_saved', 'salvata')} · ${T('pending_expires_in', 'scade tra')} ${Math.round(left / 86400)} ${T('pending_days', 'giorni')}` };
    }
    const m = Math.floor(left / 60);
    return { cls: 'warn', text: `${T('aw_waiting', 'in attesa')} · ${T('pending_expires_in', 'scade tra')} ${m}m${String(left % 60).padStart(2, '0')}s` };
  }
  return { cls: '', text: rec.status || '' };
}

function bodyText(rec) {
  const p = (rec && rec.preview) || {};
  const a = (rec && rec.args) || {};
  return String(p.body || a.body || '');
}
// The text can be rewritten in place only while the request is waiting and
// has a body to rewrite (a move or a delete has none): then Approve sends
// the corrected version. Otherwise Edit only takes a note for the agent.
function canAmend(rec) {
  return !!(rec && rec.status === 'pending' && rec.args && typeof rec.args.body === 'string');
}
function isOpen(rec) {
  return !!rec && rec.status === 'pending' && stateOf(rec).cls !== 'err';
}
// A rule request (editable === false) cannot be edited, noted or saved for
// later: it is approved as shown or rejected, and asked again.
function isFixed(rec) {
  return !!rec && rec.editable === false;
}
function textChanged() {
  return editing && canAmend(current) && $('bodyEdit').value !== bodyText(current);
}
// A mail being corrected can also take files, from anywhere on the disk or
// from another mail: the agent attaches only what is registered for the
// account, the person picks what they want.
function canAttach(rec) {
  return canAmend(rec) && MAIL_TOOLS.includes(rec.tool);
}
function hasChanges() {
  return textChanged() || (editing && canAttach(current) && added.length > 0);
}

// Which buttons are live follows the request AND the edit box: with the box
// open, Approve sends only what is on screen (the corrected text) and stays
// off while the text is untouched or a note for the agent is being written.
// Before this, Edit left Approve live and a click sent the old text.
function updateButtons() {
  if (!current) return;
  if (approving) {
    ['btnApprove', 'btnSave', 'btnReject', 'btnEdit', 'btnNote'].forEach((id) => { $(id).disabled = true; });
    return;
  }
  const open = isOpen(current);
  const noteTyped = $('note').value.trim().length > 0;
  const approveOn = open && (!editing || (hasChanges() && !noteTyped));
  $('btnApprove').disabled = !approveOn;
  $('btnApprove').textContent = (editing && hasChanges()) ? T('aw_send_edited', 'Invia modificata') : T('aw_approve', 'Approva');
  const fixed = isFixed(current);
  $('btnSave').disabled = fixed || !open || editing;
  $('btnReject').disabled = !open && current.status !== 'approved';
  $('btnEdit').disabled = fixed || (!open && current.status !== 'approved');
  $('btnEdit').textContent = editing ? T('aw_edit_cancel', 'Annulla modifica') : T('aw_edit', 'Modifica');
  $('btnNote').disabled = fixed || !noteTyped || $('btnEdit').disabled;
  $('btnSave').style.display = fixed ? 'none' : '';
  $('btnEdit').style.display = fixed ? 'none' : '';
  // Expired with a text in it: nothing can be sent from here any more, but
  // the text (as corrected, if the box is open) can be taken away.
  const lost = isExpired(current) && textOnScreen().length > 0;
  $('btnCopy').style.display = lost ? '' : 'none';
  if (lost) {
    showState(current);
    if (!$('status').textContent) say(T('aw_expired_hint', 'Scaduta: da qui non parte più. Copia il testo e chiedila di nuovo.'), 'err');
  }
}

function isExpired(rec) {
  if (!rec || rec.status !== 'pending') return false;
  return !!rec.expired || (!!rec.expires_at && rec.expires_at <= Date.now() / 1000);
}
function textOnScreen() {
  return (editing && canAmend(current)) ? $('bodyEdit').value : bodyText(current);
}

// The permission handler of the console refuses the clipboard API to its
// pages, so a refusal falls back to the copy command on a selection.
async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (_) { /* fall back */ }
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.style.cssText = 'position:fixed;left:-9999px;top:0';
  document.body.appendChild(ta);
  ta.select();
  let ok = false;
  try { ok = document.execCommand('copy'); } catch (_) { ok = false; }
  ta.remove();
  return ok;
}

async function doCopy() {
  if (!current) return;
  const ok = await copyText(textOnScreen());
  say(ok ? T('aw_copied', 'Testo copiato.') : T('aw_copy_failed', 'Copia non riuscita: seleziona il testo e copialo a mano.'), ok ? 'ok' : 'err');
}

function threadLine(e) {
  const who = e.own ? T('aw_thread_you', 'Tu') : (e.from_name || e.from || '?');
  return `${who} — «${e.subject || ''}»${e.received ? ` (${e.received})` : ''}`;
}

function renderThread() {
  const box = $('thread');
  if (!box) return;
  const news = (thread && thread.new) || [];
  const own = (thread && thread.own) || [];
  if (!news.length && !own.length) { box.style.display = 'none'; return; }
  box.style.display = '';
  const n = news.length;
  $('threadHead').textContent = n
    ? T('aw_thread_new', 'Nel thread sono arrivate {n} mail dopo questa bozza.').replace('{n}', String(n))
    : T('aw_thread_own', 'Nel thread hai scritto tu dopo questa bozza.');
  const list = $('threadList');
  list.textContent = '';
  for (const e of [...news, ...own]) {
    const item = document.createElement('div');
    item.className = 'thread-item';
    const head = document.createElement('div');
    head.className = 'thread-who';
    head.textContent = threadLine(e);
    item.appendChild(head);
    if (e.preview) {
      const p = document.createElement('div');
      p.className = 'thread-preview';
      p.textContent = e.preview;
      item.appendChild(p);
    }
    list.appendChild(item);
  }
  $('threadHint').style.display = n ? '' : 'none';
  $('threadHint').textContent = T('aw_thread_hint', 'La bozza è di prima: se queste mail cambiano la risposta, rifiuta e chiedine un\'altra.');
}

async function loadThread() {
  if (!current || current.tool !== 'reply_mail' || !isOpen(current)) return;
  try {
    thread = await api(`/approvals/${encodeURIComponent(current.request_id)}/thread`);
  } catch (_) { thread = null; }   // a failed lookup never holds the approval
  renderThread();
  updateButtons();
}

// A request lives for minutes, and correcting a text takes longer than
// that: someone added a line and found every button off, with the text
// nowhere but in the box. Opening the edit box keeps the request as Save
// does, so it is still there when the text is ready. It runs once per
// request (a saved one is left alone) and a refusal changes nothing: the
// request then expires as it would have.
async function keepWhileEditing() {
  const rec = current;
  if (!isOpen(rec) || isFixed(rec) || rec.saved_at) return;
  let r;
  try {
    r = await api(`/approvals/${encodeURIComponent(rec.request_id)}/save`, { method: 'POST' });
  } catch (_) { return; }
  if (current !== rec || !r || !r.expires_at) return;
  // the box stays as it is: only the deadline on screen changes
  current = { ...rec, saved_at: r.saved_at || Date.now() / 1000, expires_at: r.expires_at, expired: false };
  showState(current);
  updateButtons();
}

function setEditing(on) {
  if (on && isFixed(current)) on = false;
  const opening = !!on && !editing;
  editing = !!on;
  if (opening) keepWhileEditing();
  const box = $('editBox');
  box.classList.toggle('visible', editing);
  const text = editing && canAmend(current);
  box.classList.toggle('editing-text', text);
  $('editTextHint').style.display = text ? '' : 'none';
  $('bodyEdit').style.display = text ? '' : 'none';
  $('body').style.display = text ? 'none' : '';
  if (text) $('bodyEdit').value = bodyText(current);
  if (!editing) $('note').value = '';
  $('attachRow').style.display = (text && canAttach(current)) ? '' : 'none';
  if (!editing) added = [];
  renderAdded();
  updateButtons();
  if (editing) (text ? $('bodyEdit') : $('note')).focus();
}

function renderAdded() {
  const box = $('addedBox');
  box.textContent = '';
  added.forEach((f, i) => {
    const chip = document.createElement('span');
    chip.className = 'chip';
    chip.textContent = `${f.name} (${Math.max(1, Math.round((f.size || 0) / 1024))} KB)`;
    const x = document.createElement('button');
    x.type = 'button';
    x.className = 'chip-x';
    x.textContent = '×';
    x.title = T('aw_attach_remove', 'Togli');
    x.addEventListener('click', () => { added.splice(i, 1); renderAdded(); updateButtons(); });
    chip.appendChild(x);
    box.appendChild(chip);
  });
}

function addFile(file) {
  if (!editing || !canAttach(current) || !file || !file.name) return;
  const guard = window.GMAttachmentGuard;
  if (guard && guard.isExecutableName(file.name)) {
    say(`${file.name}: ${T('aw_attach_exec', 'è un programma, non si allega.')}`, 'err');
    return;
  }
  if (added.some((f) => f.name === file.name)) return;
  added.push({ name: file.name, data_b64: file.data_b64, size: file.size });
  say('');
  renderAdded();
  updateButtons();
}

function readFile(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve({ name: file.name, data_b64: String(reader.result).split(',')[1] || '', size: file.size });
    reader.onerror = () => reject(reader.error || new Error('read failed'));
    reader.readAsDataURL(file);
  });
}

function attachError(name, e) {
  say(`${T('cmp_attachment_error', 'Errore allegato')} ${name}: ${(e && e.message) || e}`, 'err');
}

async function addFiles(list) {
  for (const file of Array.from(list || [])) {
    try { addFile(await readFile(file)); } catch (e) { attachError(file.name, e); }
  }
}

// A drop on the edit box: files from the desktop, or an attachment dragged
// from a received mail (attachment_drag.js). Dragged text is left to the
// text box.
function carriesFiles(e) {
  const types = Array.from((e.dataTransfer && e.dataTransfer.types) || []);
  return types.includes('Files') || !!(window.GMAttachmentDrag && window.GMAttachmentDrag.carries(e));
}
function onDragOver(e) {
  if (!carriesFiles(e)) return;
  e.preventDefault();
  if (e.dataTransfer) e.dataTransfer.dropEffect = (editing && canAttach(current)) ? 'copy' : 'none';
}
function onDrop(e) {
  if (!carriesFiles(e)) return;
  e.preventDefault();
  if (!editing || !canAttach(current)) return;
  if (window.GMAttachmentDrag && window.GMAttachmentDrag.takeDrop(e, API, addFile, attachError)) return;
  addFiles(e.dataTransfer.files);
}

function showState(rec) {
  const st = stateOf(rec);
  $('state').textContent = st.text;
  $('state').className = `field-value state ${st.cls}`;
}

function render(rec) {
  current = rec;
  const p = rec.preview || {};
  const a = rec.args || {};
  const replying = p.replying_to && typeof p.replying_to === 'object' ? p.replying_to : null;
  showState(rec);
  $('tool').textContent = `${rec.tool || ''} · ${rec.request_id || ''}`;
  const from = addressOf(p.from);
  const to = addressOf(p.to) || (replying ? addressOf(replying.from) : '');
  const subject = String(p.subject || (replying && replying.subject) || '');
  const att = (p.attachments || a.attachments || []).map((x) => (typeof x === 'string' ? x.split(/[\\/]/).pop() : x && x.name && (x.outside ? `${x.name} (⚠ ${x.path})` : x.name))).filter(Boolean);
  const row = (id, value, el) => { $(id).style.display = value ? '' : 'none'; if (value) $(el).textContent = value; };
  row('rowFrom', from, 'from');
  row('rowTo', to, 'to');
  row('rowSubject', subject, 'subject');
  row('rowAtt', att.join(', '), 'attachments');
  const body = bodyText(rec);
  $('body').textContent = body || summaryOf(p);
  // the same line as the agent bar's card: approving a rule or an identity change asks the OS check
  const hello = $('helloHint');
  if (hello) {
    hello.style.display = rec.verified === true ? '' : 'none';
    hello.textContent = T('agent_rule_needs_hello', 'Questa approvazione chiede Windows Hello / Touch ID / PIN su Linux.');
  }
  if (isFixed(rec) && editing) setEditing(false);
  // what the mail reveals that the agent only saw masked
  if (p.reveals_warning && !$('status').textContent) say(String(p.reveals_warning), 'warn');
  if (editing && !canAmend(rec) && $('bodyEdit').style.display !== 'none') setEditing(true);
  updateButtons();
}

function summaryOf(p) {
  // a move, a delete, an event: no body, the fields say it
  return Object.entries(p || {})
    .filter(([k, v]) => v && !['body', 'to', 'from', 'subject', 'replying_to', 'attachments', 'recipients', 'reveals', 'reveals_warning'].includes(k))
    .map(([k, v]) => `${k}: ${typeof v === 'object' ? JSON.stringify(v) : v}`)
    .join('\n');
}

function say(text, cls = '') {
  $('status').textContent = text;
  $('status').className = `status ${cls}`;
}

// The window exists for one decision: once it is taken and shown, it goes
// away by itself (a second and a half to read the outcome).
const CLOSE_DELAY = (typeof window !== 'undefined' && window.GM_CLOSE_DELAY != null) ? window.GM_CLOSE_DELAY : 1500;
function closeSoon() {
  setTimeout(() => { try { window.approvalWindowAPI.close(); } catch (_) { /* no bridge */ } }, CLOSE_DELAY);
}

async function reload() {
  if (!current) return;
  try { render(await api(`/approvals/${encodeURIComponent(current.request_id)}`)); } catch (_) { /* keep what we have */ }
}

// An internet search runs while the approve call is open, up to two minutes
// (no timeout here: the call ends when the search does). The window says so
// and keeps every button off, so the wait does not look like a failure.
let approving = false;

async function doApprove() {
  if (!current || $('btnApprove').disabled) return;
  const searching = current.tool === 'web_search';
  $('btnApprove').disabled = true;
  if (hasChanges()) {
    // What is approved is what is on screen: the corrected text and the
    // added files go to the request first, then the approval runs it.
    say(T('aw_amending', 'Aggiorno il testo…'));
    const change = {};
    if (textChanged()) change.body = $('bodyEdit').value;
    if (added.length) change.attachments = added.map((f) => ({ name: f.name, data_b64: f.data_b64 }));
    try {
      await api(`/approvals/${encodeURIComponent(current.request_id)}/amend`, { method: 'POST', body: JSON.stringify(change) });
      // they are in the request now: a second click must not add them again
      added = [];
      renderAdded();
    } catch (e) {
      say(`${T('agent_not_approved', 'Non approvata')}: ${e.message || e}`, 'err');
      updateButtons();
      return;
    }
  }
  if (searching) {
    approving = true;
    updateButtons();
    say(T('web_searching', 'Ricerca su internet in corso… può richiedere fino a due minuti. Non chiudere la finestra.'));
  } else {
    say(T('aw_approving', 'Approvo…'));
  }
  const hint = searching ? null : setTimeout(() => say(T('aw_slow', 'Ancora un attimo: se Windows Hello è richiesto, il prompt può essere dietro le finestre (Alt+Tab).')), 4000);
  let decided = false;
  try {
    // the mails on screen: one that arrived since asks again (409)
    const seen = (thread && thread.token) ? `?seen_thread=${encodeURIComponent(thread.token)}` : '';
    const r = await api(`/approvals/${encodeURIComponent(current.request_id)}/approve${seen}`, { method: 'POST' });
    clearTimeout(hint);
    decided = true;
    if (r.status === 'executed') {
      const saving = current.tool === 'save_attachments';
      const failedText = searching ? T('st_search_failed', 'ricerca fallita')
        : saving ? T('st_save_failed', 'salvataggio fallito') : T('st_send_failed', 'invio fallito');
      const doneText = searching ? T('aw_done_search', 'Fatto: ricerca eseguita.') : T('aw_done', 'Fatto: eseguita.');
      const refused = (r.outcome !== 'failed' && Array.isArray(r.refused)) ? r.refused : [];
      if (refused.length) {
        // sent, but the mail server turned some recipients down
        say(`${T('aw_partly_sent', 'Sent, but the mail server refused')}: ${refused.join(', ')}`, 'warn');
        decided = false;   // leave it on screen
      } else {
        say(r.outcome === 'failed' ? `${failedText}: ${r.error || ''}` : doneText, r.outcome === 'failed' ? 'err' : 'ok');
        if (r.outcome === 'failed') decided = false;   // leave the reason on screen
      }
    } else {
      say(`${T('aw_approved_watcher', 'Approvata: la invio ora.')}${r.error ? ' ' + r.error : ''}`, 'ok');
    }
  } catch (e) {
    clearTimeout(hint);
    say(`${T('agent_not_approved', 'Non approvata')}: ${e.message || e}`, 'err');
    // a mail arrived while the window was open: show it, Approve waits again
    approving = false;
    await loadThread();
  }
  approving = false;
  if (decided) setEditing(false);
  await reload();
  if (decided) closeSoon();
}

async function doReject() {
  if (!current) return;
  $('btnReject').disabled = true;
  try {
    await api(`/approvals/${encodeURIComponent(current.request_id)}/reject`, { method: 'POST' });
    say(T('aw_rejected', 'Rifiutata: non verrà eseguita.'), 'ok');
    setEditing(false);
    await reload();
    closeSoon();
    return;
  } catch (e) {
    say(e.message || String(e), 'err');
  }
  await reload();
}

// "Save": decide later. The request stays pending, for days instead of
// minutes, and comes back from the "waiting for you" page.
async function doSave() {
  if (!current || isFixed(current)) return;
  $('btnSave').disabled = true;
  try {
    await api(`/approvals/${encodeURIComponent(current.request_id)}/save`, { method: 'POST' });
    say(T('aw_saved', 'Salvata: la ritrovi in “Richieste in attesa” per 7 giorni.'), 'ok');
    await reload();
    closeSoon();
    return;
  } catch (e) {
    say(e.message || String(e), 'err');
  }
  await reload();
}

// Edit opens the box (the text to correct, and a note for the agent) and,
// pressed again, closes it without changing anything.
function doEdit() {
  if (!current) return;
  setEditing(!editing);
}

// The note for the agent: this request is closed and a new draft comes
// later, so Approve stays off from here on. The window says so and goes.
async function doNote() {
  if (!current || isFixed(current)) return;
  const note = $('note').value.trim();
  if (!note) { $('note').focus(); return; }
  $('btnNote').disabled = true;
  $('btnApprove').disabled = true;
  try {
    const r = await api(`/approvals/${encodeURIComponent(current.request_id)}/edit`, { method: 'POST', body: JSON.stringify({ note }) });
    say(`${r.requeued ? T('aw_requeued', 'Chiusa e rimessa in coda con la tua nota: il watcher la riscrive e te la ripropone.')
      : T('aw_note_for_agent', "Chiusa. Riporta la nota all'agente dalla barra agente.")} ${T('aw_wait_new_draft', 'Invia resta spento finché la nuova bozza non è pronta.')}`, 'ok');
    setEditing(false);
    await reload();
    $('btnApprove').disabled = true;
    closeSoon();
    return;
  } catch (e) {
    say(e.message || String(e), 'err');
  }
  await reload();
}

async function load(data) {
  action = (data && data.action) || 'show';
  try {
    render(await firstRead(data.request_id));
  } catch (e) {
    loadState(e && e.unreachable
      ? T('aw_unreachable', 'GigaMail non risponde: chiudilo e riaprilo, la richiesta resta in “Richieste in attesa”.')
      : T('aw_missing', 'Richiesta non trovata: questa notifica è vecchia.'), 'err');
    $('body').textContent = '';
    return;
  }
  await loadThread();
  if (action === 'reject' && current.status === 'pending') await doReject();
  else if (action === 'edit' && !isFixed(current)) setEditing(true);
  else if (action === 'approve') $('btnApprove').focus();
}

$('btnApprove').addEventListener('click', doApprove);
$('btnReject').addEventListener('click', doReject);
$('btnSave').addEventListener('click', doSave);
$('btnEdit').addEventListener('click', doEdit);
$('btnNote').addEventListener('click', doNote);
$('btnCopy').addEventListener('click', doCopy);
$('bodyEdit').addEventListener('input', updateButtons);
$('btnAttach').addEventListener('click', () => $('fileInput').click());
$('fileInput').addEventListener('change', async (e) => { await addFiles(e.target.files); e.target.value = ''; });
// On the whole window: a file dropped outside the box must not make the
// window open it in place of the request.
document.addEventListener('dragover', onDragOver);
document.addEventListener('drop', onDrop);
$('note').addEventListener('input', updateButtons);
$('note').addEventListener('keydown', (e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) doNote(); });
$('btnClose').addEventListener('click', () => window.approvalWindowAPI.close());
$('btnMin').addEventListener('click', () => window.approvalWindowAPI.minimize());
// Escape leaves the edit box first: a text being corrected is not lost by
// a reflex that was meant to close the box.
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') { if (editing) setEditing(false); else window.approvalWindowAPI.close(); } });
if (window.approvalWindowAPI && window.approvalWindowAPI.onLoad) window.approvalWindowAPI.onLoad(load);
if (typeof module !== 'undefined' && module.exports) module.exports = { stateOf, addressOf, summaryOf };
