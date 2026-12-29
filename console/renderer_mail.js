// renderer_mail.js — lista mail e dettaglio del messaggio (finestra principale).
//
// Estratto da renderer.js: stesso scope globale degli altri script classici
// (le variabili di stato — activeAccountId, selectedMailId, currentMailList,
// ... — restano dichiarate in renderer.js e vengono lette/scritte a runtime).
// Le parti PURE (HTML di una voce, header del dettaglio, testo dall'HTML)
// stanno in window.MailView e sono coperte da tests/mail_view.test.js:
// ogni stringa che arriva dalla rete passa da esc() — mittente, oggetto,
// nomi allegato, indirizzi — e il testo per l'inoltro viene da un documento
// inerte (DOMParser), mai da innerHTML sul documento vivo.

const MailView = (() => {
  function senderLabel(m) {
    return m.from?.emailAddress?.name ||
      m.from?.emailAddress?.address ||
      m.sender?.emailAddress?.name ||
      m.sender?.emailAddress?.address || '?';
  }

  function hasAttachments(m) {
    return !!(m.hasAttachments || m.has_attachments ||
      (Array.isArray(m.attachments) && m.attachments.length > 0));
  }

  /** HTML di una voce della lista. Tutto cio' che viene dal messaggio e' escapato. */
  function listItemHtml(m, accountId, accountLabel) {
    const date    = fmtDate(m.receivedDateTime || m.sentDateTime || m.createdDateTime);
    const preview = m.bodyPreview || m.body_text || '';
    const unread  = (m.isRead === false) ? 'unread' : '';
    const folder  = m.folder ? ` · ${m.folder}` : '';
    const attIcon = hasAttachments(m) ? '<span class="mail-attach-icon" title="' + T('mv_has_attachments','Contiene allegati') + '">' + GMIcons.svg('paperclip', 12) + '</span> ' : '';
    const f = esc(cleanFolder(m.folder) || '');
    return `
      <div class="mail-item ${unread}" data-id="${esc(m.id)}" data-folder="${f}" data-account-id="${esc(accountId || '')}">
        <div class="mail-subject">
          ${attIcon}${esc(m.subject || T('no_subject','(nessun oggetto)'))}
          <button class="mail-delete-btn" data-id="${esc(m.id)}" data-folder="${f}" title="${T('delete','Elimina')}">✕</button>
        </div>
        <div class="mail-meta">
          <span class="mail-sender">${esc(senderLabel(m))}${esc(folder)}${accountLabel ? esc(' · ' + accountLabel) : ''}</span>
          <span class="mail-date">${esc(date)}</span>
        </div>
        <div class="mail-preview">${esc(preview)}</div>
      </div>`;
  }

  /** Voce di una bozza salvata in GigaMail (non ancora nella casella).
   *  Stessa forma di una mail, con un segno che la distingue. */
  function localDraftItemHtml(d) {
    const id      = esc(d.draft_id);
    const when    = d.updated_at ? new Date(d.updated_at * 1000).toISOString() : '';
    const preview = String(d.body || '').slice(0, 200);
    const to      = d.to ? `${T('to_label','A:')} ${d.to}` : T('no_recipient','(nessun destinatario)');
    // Dove sta la bozza: solo qui, anche nella casella, o copia non riuscita.
    // A note next to in_mailbox: the copy is there, with something to know
    // (an older version the server could not remove alone).
    const hint = d.sync_error && d.in_mailbox
      ? `${T('draft_in_mailbox','Salvata anche nella casella')}. ${d.sync_error}`
      : d.sync_error
      ? `${T('draft_sync_failed','Non copiata nella casella')}: ${d.sync_error}`
      : d.in_mailbox ? T('draft_in_mailbox','Salvata anche nella casella')
                     : T('local_draft_hint','Salvata in GigaMail, non ancora nella casella');
    const mark = GMIcons.svg('pencil-line', 12) + (d.sync_error ? '!' : d.in_mailbox ? '✓' : '');
    return `
      <div class="mail-item local-draft" data-draft-id="${id}">
        <div class="mail-subject">
          <span class="local-draft-badge" title="${esc(hint)}">${mark}</span>
          ${esc(d.subject || T('no_subject','(nessun oggetto)'))}
          <button class="mail-delete-btn local-draft-delete" data-draft-id="${id}" title="${T('delete','Elimina')}">✕</button>
        </div>
        <div class="mail-meta">
          <span class="mail-sender">${esc(to)}</span>
          <span class="mail-date">${esc(fmtDate(when))}</span>
        </div>
        <div class="mail-preview">${esc(preview)}</div>
      </div>`;
  }

  function addressList(list) {
    return (list || []).map(r => esc(r?.emailAddress?.address || '')).join(', ');
  }

  function attachmentChipsHtml(atts) {
    if (!atts || !atts.length) return '';
    return `
        <div class="mail-attachments">
          ${atts.map((a, idx) => `
            <div class="attachment-chip" data-att-index="${idx}" style="cursor:pointer;user-select:none" title="${T('attach_opts_title','Click: apri • Tasto destro: opzioni')}">
              ${GMIcons.svg('paperclip', 12)} ${esc(a.name)} (${Math.round((a.size||0)/1024)}KB)
            </div>
          `).join('')}
        </div>`;
  }

  /** Header del dettaglio: oggetto, meta, azioni, riassunto, allegati. */
  function detailHeaderHtml(msg, ctx) {
    const { sender, senderName, ttsUrl, inSpam, inDrafts } = ctx;
    return `
        <div class="mail-detail-header">
          <div class="mail-detail-subject">${esc(msg.subject || T('no_subject','(nessun oggetto)'))}</div>
          <div class="mail-detail-meta">${T('from_label','Da')}: ${esc(senderName)} &lt;${esc(sender)}&gt; — ${esc(fmtDate(msg.receivedDateTime || msg.sentDateTime))}</div>
          ${window.MailRender ? MailRender.encryptionBadgeHtml(msg.encryption, T, esc) : ''}
          ${window.MailRender && MailRender.keyChangeHtml ? MailRender.keyChangeHtml(msg.key_change, T, esc) : ''}
          ${(msg.toRecipients||[]).length ? `<div class="mail-detail-meta" style="font-size:11px;opacity:0.7">${T('to_label','A:')} ${addressList(msg.toRecipients)}</div>` : ''}
          ${(msg.ccRecipients||[]).length ? `<div class="mail-detail-meta" style="font-size:11px;opacity:0.7">${T('cc_label','CC:')} ${addressList(msg.ccRecipients)}</div>` : ''}
          <div class="mail-detail-actions">
            <audio id="mailAudio" src="${esc(ttsUrl)}" style="display:none"></audio>
            <button class="btn" id="btnAscolta" data-requires="/mail/{message_id}/tts">◉ ${T('listen','ASCOLTA')}</button>
            ${inDrafts ? `<button class="btn" id="btnContinueDraft" data-requires="/mail/draft/save">${GMIcons.svg('pencil-line')} ${T('continue_draft_upper','CONTINUA')}</button>` : ''}
            <button class="btn" id="btnShowReply">↩ ${T('reply_upper','RISPONDI')}</button>
            <button class="btn" id="btnShowReplyAll">↩↩ ${T('all_upper','TUTTI')}</button>
            <button class="btn" id="btnForward">↪ ${T('forward_upper','INOLTRA')}</button>
            <button class="btn" id="btnAddToToday" title="${T('tasks_add_mail_title','Mettila nelle cose da fare di oggi: si chiude da sola quando rispondi')}">${GMIcons.svg('check')} ${T('tasks_add_mail_upper','+ OGGI')}</button>
            <button class="btn" id="btnRiassumi" data-requires="/mail/{message_id}/summary">${GMIcons.svg('clipboard')} ${T('summarize_upper','RIASSUMI')}</button>
            <button class="btn" id="btnMove">${GMIcons.svg('folder')} ${T('move_upper','SPOSTA')}</button>
            <button class="btn" id="btnSpamFilter" title="${T('sf_intro','')}">${GMIcons.svg('ban')} ${T('sf_block_upper','BLOCCA SIMILI')}</button>
            ${inSpam
              ? `<button class="btn" id="btnNotSpam">${GMIcons.svg('shield-check')} ${T('not_spam_upper','NON È SPAM')}</button>`
              : `<button class="btn" id="btnSpam">${GMIcons.svg('ban')} ${T('spam_upper','SPAM')}</button>`
            }
            <button class="btn btn-danger" id="btnDelete">${GMIcons.svg('trash')} ${T('delete_upper','ELIMINA')}</button>
            <button class="btn" id="btnMarkUnread">● ${T('unread_upper','NON LETTA')}</button>
            <button class="btn" id="btnPrint">${GMIcons.svg('printer')} ${T('print_upper','STAMPA')}</button>
          </div>
        </div>
        <div class="mail-summary-box" id="mailSummaryBox" data-requires="/mail/{message_id}/summary" style="background:#f3e6f0;border:1px solid rgba(0,0,0,0.14);border-radius:10px;margin:10px 15px 0;padding:9px 12px;font-size:11px;color:rgba(0,0,0,0.75);box-shadow:0 2px 8px rgba(0,0,0,0.07);">${GMIcons.svg('clipboard', 12)} ${T('press_summarize','Premi RIASSUMI per generare il riassunto.')}</div>
        <div class="mail-suggestion-box hidden" id="mailSuggestionBox"></div>${attachmentChipsHtml(msg.attachments)}`;
  }

  /** Testo semplice da HTML di posta, per citare/inoltrare. Documento inerte:
   *  niente esecuzione di script o handler, niente caricamento di risorse. */
  /** Testo semplice da HTML di posta: la pipeline condivisa (mail_render.js). */
  function htmlToText(html) {
    return MailRender.htmlToText(html);
  }

  // Un tag HTML vero: nome noto seguito da attributi o dalla chiusura. Un
  // indirizzo tra parentesi angolari (<info@vendite.example>) non lo e'.
  const TAG_HTML = /<\/?(html|head|body|div|p|br|span|table|tr|td|font|img|a|b|i|u|strong|em|ul|ol|li|h[1-6]|blockquote|center|style)(\s[^<>]*)?\/?>/i;

  /** Il corpo va mostrato come HTML? Conta il tipo dichiarato dal server;
   *  senza tipo, serve un vero tag. Prima bastava un indirizzo tra
   *  parentesi angolari nel testo citato per trattare come HTML una mail
   *  in testo semplice, e tutti i suoi a capo sparivano. */
  function isHtmlBody(msg) {
    const tipo = String((msg && msg.body && msg.body.contentType) || '').toLowerCase();
    if (tipo === 'html') return true;
    if (tipo === 'text') return false;
    const raw = String((msg && msg.body && msg.body.content) || '');
    const testo = String((msg && (msg.body_text || msg.bodyPreview)) || '');
    return TAG_HTML.test(raw) || TAG_HTML.test(testo);
  }

  return { senderLabel, hasAttachments, listItemHtml, localDraftItemHtml, detailHeaderHtml, attachmentChipsHtml, htmlToText, isHtmlBody };
})();
if (typeof window !== 'undefined') window.MailView = MailView;

// ============================================================
// MAIL LIST
// ============================================================

function renderMailList(mails) {
  const list = byId('mailList');
  if (!list) return;

  if (!Array.isArray(mails) || mails.length === 0) {
    const empty = UnreadFilter.active(unreadOnly, currentFolder)
      ? T('no_unread', 'Nessuna mail da leggere.') : T('no_mail', 'Nessuna mail.');
    list.innerHTML = '<div class="list-empty">' + empty + '</div>';
    return;
  }

  // In a merged view each mail carries its own account and says which.
  list.innerHTML = mails.map(m => MailView.listItemHtml(
    m, m._accountId || activeAccountId, activeGroup ? m._accountLabel : '')).join('');

  currentMailList = mails;
  list.querySelectorAll('.mail-item').forEach((item, idx) => {
    // In compact mode the reading pane is hidden (style_v2.css): a click
    // opens the mail in its own window, as a double click always does.
    item.addEventListener('click', () => { if (item.dataset.id) { currentMailIndex = idx; useAccountOfItem(item.dataset.accountId); if (COMPACT_MQ?.matches) openMailWindow(item.dataset.id, item.dataset.folder || null); else openMail(item.dataset.id, item.dataset.folder || null); } });
    item.addEventListener('dblclick', () => { if (item.dataset.id) { useAccountOfItem(item.dataset.accountId); openMailWindow(item.dataset.id, item.dataset.folder || null); } });
  });
  list.querySelectorAll('.mail-delete-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.stopPropagation();
      deleteMail(btn.dataset.id, btn.dataset.folder, btn.closest('.mail-item')?.dataset.accountId);
    });
  });
  refreshKeyChangeLine();
}

// ── CORRESPONDENTS' NEW KEYS (key_change_dialog.js) ──────────────────────────
// A line above the mail list while some key waits for the user's decision.
// A backend that does not answer leaves it hidden and nothing else changes.
let keyChangePending = [];

async function refreshKeyChangeLine() {
  const line = document.getElementById('keyChangeLine');
  if (!line || !window.GMKeyChange) return [];
  let pending = [];
  try {
    const r = await fetch(`${window.GIGAMAIL_API}/encryption/pending`);
    if (r.ok) pending = ((await r.json()) || {}).pending || [];
  } catch (_) { pending = []; }
  keyChangePending = Array.isArray(pending) ? pending.filter((p) => p && p.address) : [];
  const text = GMKeyChange.pendingLine(keyChangePending.length, T);
  line.textContent = text;
  line.hidden = !text;
  return keyChangePending;
}

// After a decision the open mail is read again, so its badge follows it.
function openKeyChange(address, { next = false } = {}) {
  if (!address || !window.GMKeyChange) return;
  GMKeyChange.open({
    api: window.GIGAMAIL_API, address, T,
    onDone: async (result) => {
      const pending = await refreshKeyChangeLine();
      if (result && selectedMailId) openMail(selectedMailId, selectedMailFolder);
      // From the line: one decision leads to the next key, "Later" stops.
      if (result && next && pending.length) openKeyChange(pending[0].address, { next: true });
    },
  });
}

document.addEventListener('click', (e) => {
  const link = e.target && e.target.closest ? e.target.closest('[data-key-change]') : null;
  if (!link) return;
  e.preventDefault();
  e.stopPropagation();
  openKeyChange(link.getAttribute('data-key-change'));
});
document.getElementById('keyChangeLine')?.addEventListener('click', () => {
  if (keyChangePending.length) openKeyChange(keyChangePending[0].address, { next: true });
});

async function deleteMail(id, folder, accountId) {
  if (!id) return;
  // The backend no longer asks Windows Hello for a click: this is the
  // only "are you sure?" a deletion gets.
  if (!(await GMDialog.confirm(T('confirm_delete', 'Eliminare questa mail?'), { danger: true }))) return;
  // The mail's own account: in a merged view it may not be the active one.
  const account = parseInt(accountId, 10) || activeAccountId;
  try {
    const params = new URLSearchParams();
    if (account) params.append('account_id', account);
    if (folder) params.append('folder', folder);
    const res = await fetch(`${window.GIGAMAIL_API}/mail/${encodeURIComponent(id)}?${params}`, {
      method: 'DELETE'
    });
    if (!res.ok) throw new Error(await res.text());
    showToast(T('mv_mail_deleted','Mail eliminata'), 'success');
    const ofAccount = activeGroup ? `[data-account-id="${account}"]` : '';
    document.querySelector(`.mail-item[data-id="${CSS.escape(String(id))}"]${ofAccount}`)?.remove();
    if (selectedMailId === id && Number(account) === Number(activeAccountId)) resetMailDetail();
    currentMailList = currentMailList.filter(m => !(m.id === id && (m._accountId || account) === account));
  } catch (e) {
    showToast(T('mv_delete_error','Errore eliminazione') + ': ' + e.message, 'error');
  }
}

// ── BOZZE SALVATE IN GIGAMAIL ────────────────────────────────────────────────
// Nella cartella Bozze, sopra quelle della casella: sono le mail iniziate e
// mai partite (finestra chiusa, crash, riavvio). Un clic le riapre.
async function renderLocalDrafts() {
  if (!Features.has('/mail/draft/local')) return;
  const list = byId('mailList');
  if (!list) return;
  let drafts = [];
  const view = mailListView();
  try { drafts = await api.getLocalDrafts(activeAccountId); }
  catch (e) { console.error('getLocalDrafts:', e); return; }
  // The folder or the account may have changed while we waited.
  if (currentFolder !== 'drafts' || view !== mailListView()) return;
  list.querySelectorAll('.local-draft').forEach(el => el.remove());
  if (!Array.isArray(drafts) || !drafts.length) return;
  // La copia nella casella di una bozza che c'e' gia' qui non va mostrata
  // due volte: resta la voce locale, che e' la versione piu' recente.
  drafts.forEach(d => {
    if (d.remote_id) list.querySelector(`.mail-item:not(.local-draft)[data-id="${CSS.escape(String(d.remote_id))}"]`)?.remove();
  });
  list.querySelector('.list-empty')?.remove();
  list.insertAdjacentHTML('afterbegin', drafts.map(MailView.localDraftItemHtml).join(''));
  list.querySelectorAll('.local-draft').forEach(item => {
    item.addEventListener('click', () => openLocalDraft(item.dataset.draftId));
  });
  list.querySelectorAll('.local-draft-delete').forEach(btn => {
    btn.addEventListener('click', async (e) => {
      e.stopPropagation();
      try {
        await api.deleteLocalDraft(btn.dataset.draftId);
        btn.closest('.local-draft')?.remove();
        showToast(T('draft_deleted','Bozza eliminata'), 'success');
      } catch (err) { showToast(T('mv_delete_error','Errore eliminazione') + ': ' + err.message, 'error'); }
    });
  });
}

/** Una bozza iniziata altrove (Outlook, telefono) si riprende qui: diventa
 *  una bozza di GigaMail che, alla prossima copia, SOSTITUISCE quella nella
 *  casella invece di affiancarla. */
async function continueMailboxDraft(msg, id, folder) {
  const raw = msg?.body?.content || '';
  const body = MailView.isHtmlBody(msg) ? MailView.htmlToText(raw) : (raw || msg?.body_text || '');
  const list = (rs) => (rs || []).map(r => r?.emailAddress?.address).filter(Boolean).join('; ');
  try {
    const saved = await api.saveDraft({
      to: list(msg?.toRecipients), cc: list(msg?.ccRecipients), bcc: list(msg?.bccRecipients),
      subject: msg?.subject || '', body, remote_id: String(id), remote_folder: folder || null,
    }, activeAccountId);
    await openLocalDraft(saved.id);
    if (currentFolder === 'drafts') refreshCurrentFolder();
  } catch (e) { showToast(T('error','Errore') + ': ' + e.message, 'error'); }
}

async function openLocalDraft(draftId) {
  if (!draftId) return;
  if (window.electronAPI?.openNewMailWindow) {
    window.electronAPI.openNewMailWindow({ account_id: activeAccountId, draft_id: draftId });
    return;
  }
  // fallback pannello inline
  try {
    const d = await api.getLocalDraft(draftId);
    if (byId('newMailTo'))      byId('newMailTo').value      = d.to || '';
    if (byId('newMailCc'))      byId('newMailCc').value      = d.cc || '';
    if (byId('newMailBcc'))     byId('newMailBcc').value     = d.bcc || '';
    if (byId('newMailSubject')) byId('newMailSubject').value = d.subject || '';
    if (byId('newMailBody'))    byId('newMailBody').value    = d.body || '';
    inlineDraftId = draftId;
    autosaveSignature = '';
    setHidden('newMailPanel', false);
  } catch (e) { showToast(T('mv_draft_not_found','Bozza non trovata'), 'error'); }
}

// ============================================================
// OPEN MAIL
// ============================================================

// The human opened the mail: mark it read on the server too, without waiting
// for it. Reading alone does not (the backend peeks), so without this the
// mail came back unread as soon as the list reloaded. A failure leaves the
// mail as the server has it.
function markOpenedRead(msg, id, folder, listUnread) {
  const R = window.MailRender;
  if (!R || !api.markRead || !R.shouldMarkRead(msg, listUnread)) return;
  const target = R.markReadTarget(msg, id, folder);
  if (!target) return;
  Promise.resolve(api.markRead(target.id, activeAccountId, target.folder))
    .catch((e) => console.warn('[mark read]', (e && e.message) || e));
}

async function openMail(id, overrideFolder = null) {
  overrideFolder = cleanFolder(overrideFolder);
  selectedMailId = id;
  selectedMailFolder = overrideFolder || null;
  // Esponi per popup_bridge.js
  window._currentMailId     = id;
  window._currentMailFolder = overrideFolder || null;
  window._activeAccountId   = activeAccountId;
  updateVoiceContext(id, 0);
  // what the list showed for this mail; null when it is not in the list
  let listUnread = null;
  document.querySelectorAll('.mail-item').forEach(el => {
    // Two accounts can hold a mail with the same id: in a merged view the
    // account has to match too.
    const same = el.dataset.id === id &&
      (!activeGroup || String(el.dataset.accountId) === String(activeAccountId));
    el.classList.toggle('selected', same);
    if (same) { listUnread = el.classList.contains('unread'); el.classList.remove('unread'); }
  });

  const detail = byId('mailDetail');
  if (!detail) return;
  detail.classList.remove('mail-detail-empty');
  detail.innerHTML = '<div style="padding:20px;color:var(--text-muted);font-family:var(--mono);font-size:11px">'+T('loading','Caricamento...')+'</div>';

  try {
    // Usa cartella esplicita (da search results) o quella corrente
    const folderValue = overrideFolder || getCurrentFolderRequestValue();
    const msg = await api.readMail(id, activeAccountId, folderValue);
    markOpenedRead(msg, id, folderValue, listUnread);

    const sender     = msg.from?.emailAddress?.address || '?';
    const senderName = msg.from?.emailAddress?.name || sender;
    const ttsUrl     = api.getTtsUrl(id, activeAccountId, folderValue);

    // Corpo mail: preferisci HTML nativo (Microsoft), poi body_text, poi bodyPreview
    const rawHtml    = msg.body?.content || '';
    const bodyText   = msg.body_text || msg.bodyPreview || '';
    window._currentMailBodyText = bodyText;  // cache per smart_draft — evita IMAP lento
    // A reply to an encrypted mail starts encrypted (reply_window_page.js).
    window._currentMailEncrypted = !!(msg.encryption && msg.encryption.decrypted);
    const isHtmlBody = MailView.isHtmlBody(msg);
    // What the reply window shows as "the mail you are answering": the
    // whole text also when the mail is HTML and body_text is only a preview.
    window._currentMailReadText = (isHtmlBody && rawHtml) ? (MailView.htmlToText(rawHtml) || bodyText) : bodyText;
    const effectiveHtml = isHtmlBody && !rawHtml ? `<html><body style="font-family:sans-serif;font-size:13px;line-height:1.7;padding:16px;color:#333;">${bodyText}</body></html>` : rawHtml;
    const bodyHtml   = isHtmlBody ? null : formatMailBodyHtml(bodyText);

    detail.className = '';
    detail.style.cssText = 'display:flex;flex-direction:column;flex:1;min-width:0;overflow:hidden;border-left:1px solid rgba(0,0,0,0.08);';
    detail.innerHTML = `
      <div class="mail-detail-content" style="display:flex;flex-direction:column;height:100%;overflow:hidden;">
        <div style="
          height:36px;flex-shrink:0;
          display:flex;align-items:center;padding:0 12px;gap:8px;
          background:#f3e6f0;
          border-bottom:1px solid rgba(0,0,0,0.08);
          user-select:none;
        ">
          <button id="btnPopOut" title="${T('open_in_window','Apri in finestra')}" style="-webkit-app-region:no-drag;width:28px;height:28px;border-radius:7px;background:#f3e6f0;border:1px solid rgba(0,0,0,0.14);display:flex;align-items:center;justify-content:center;font-size:13px;cursor:pointer;color:rgba(0,0,0,0.6);box-shadow:0 2px 8px rgba(0,0,0,0.07);flex-shrink:0;"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/></svg></button>
          <div style="flex:1;font-size:11px;font-weight:500;color:rgba(0,0,0,0.75);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(msg.subject || T('no_subject','(nessun oggetto)'))}</div>
        </div>
        <div style="flex:1;overflow-y:auto;display:flex;flex-direction:column;min-height:0;">
        ${MailView.detailHeaderHtml(msg, { sender, senderName, ttsUrl, inSpam: currentFolder === 'spam', inDrafts: currentFolder === 'drafts' })}
        <div class="sender-history-box" id="senderHistoryBox"></div>
        <div class="mail-body" id="mailBody"></div>
        </div><!-- /scroll wrap -->
        </div><!-- /mail-detail-content -->
      </div>`;

    // i18n: bottoni mail appena creati, applica lingua corrente
    if (window.i18n) window.i18n.applyLang();
    // Bottoni che dipendono da endpoint assenti nel backend: via.
    if (window.Features) Features.apply(detail);

    // Proattivo: mostra lo storico con questo mittente (modulo esterno, slegato da Brain)
    if (window.renderSenderHistory) {
        try { window.renderSenderHistory(byId('senderHistoryBox'), sender, activeAccountId); }
        catch (e) { console.warn('senderHistory:', e); }
    }

    // Popola corpo mail
    const mailBodyEl = byId('mailBody');
    if (mailBodyEl) {
      if (isHtmlBody) {
        // Pipeline unica (mail_render.js): sanitizzazione strutturale,
        // iframe sandbox senza script, cid: risolti sugli allegati, link
        // al browser esterno. Stessa strada della finestra mail.
        window.MailRender.renderMailHtml(mailBodyEl, effectiveHtml || rawHtml, {
          attachments: msg.attachments || [],
          attachmentUrl: (att) => api.getAttachmentUrl(id, att.name, activeAccountId, folderValue),
          openExternal: (href) => window.electronAPI?.openExternal?.(href),
          autoHeight: true,
        });
      } else {
        mailBodyEl.innerHTML = bodyHtml || '<p class="mail-paragraph mail-empty-body">' + T('mv_no_text_body','(messaggio senza contenuto testuale)') + '</p>';
      }
    }

// Allegati: click = apri, tasto destro = menu
    (function setupAttachments() {
      const atts = msg.attachments || [];
      if (!atts.length) return;
      async function fetchBytes(att) {
        const url = api.getAttachmentUrl(id, att.name, activeAccountId, folderValue);
        const r = await fetch(url);
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return new Uint8Array(await r.arrayBuffer());
      }
      async function openAtt(att) {
        // a program is never opened (main.js refuses it): no need to fetch it
        const exe = window.GMAttachmentGuard?.isExecutableName(att.name);
        try { const b = exe ? new Uint8Array(0) : await fetchBytes(att); const res = await window.electronAPI?.openAttachment(att.name, b);
          if (res && !res.ok && !res.canceled) alert(T('mv_cannot_open','Impossibile aprire') + ': ' + (res.error||T('mv_error_lower','errore'))); }
        catch(e){ alert(T('mv_open_error','Errore apertura') + ': ' + e.message); }
      }
      async function saveAtt(att) {
        try { const b = await fetchBytes(att); const res = await window.electronAPI?.saveAttachmentAs(att.name, b);
          if (res && !res.ok && !res.canceled) alert(T('mv_cannot_save','Impossibile salvare') + ': ' + (res.error||T('mv_error_lower','errore'))); }
        catch(e){ alert(T('mv_save_error','Errore salvataggio') + ': ' + e.message); }
      }
      function hideMenu(){ document.getElementById('attachCtxMenu')?.remove(); }
      function showMenu(x, y, att) {
        hideMenu();
        const m = document.createElement('div');
        m.id = 'attachCtxMenu';
        m.style.cssText = 'position:fixed;z-index:99999;min-width:160px;background:#fff;border:1px solid rgba(0,0,0,0.14);border-radius:10px;box-shadow:0 8px 28px rgba(0,0,0,0.35);padding:5px;font-family:inherit';
        m.innerHTML = '<div class="att-ctx-item" data-act="open" style="padding:8px 12px;border-radius:7px;font-size:13px;cursor:pointer">' + GMIcons.svg('folder-open') + ' ' + T('mv_att_open','Apri') + '</div><div class="att-ctx-item" data-act="save" style="padding:8px 12px;border-radius:7px;font-size:13px;cursor:pointer">' + GMIcons.svg('save') + ' ' + T('mv_att_save_as','Salva con nome…') + '</div>';
        document.body.appendChild(m);
        const rect = m.getBoundingClientRect();
        m.style.left = Math.max(4, (x+rect.width>window.innerWidth)?x-rect.width:x) + 'px';
        m.style.top  = Math.max(4, (y+rect.height>window.innerHeight)?y-rect.height:y) + 'px';
        m.querySelectorAll('.att-ctx-item').forEach(it => {
          it.addEventListener('mouseenter', () => it.style.background = 'rgba(176,199,244,0.3)');
          it.addEventListener('mouseleave', () => it.style.background = 'transparent');
        });
        m.addEventListener('click', (ev) => {
          const it = ev.target.closest('.att-ctx-item'); if (!it) return;
          const act = it.dataset.act; hideMenu();
          if (act === 'open') openAtt(att); else if (act === 'save') saveAtt(att);
        });
      }
      document.addEventListener('click', (e) => { if (!e.target.closest('#attachCtxMenu')) hideMenu(); });
      document.querySelectorAll('.attachment-chip[data-att-index]').forEach(chip => {
        const att = atts[parseInt(chip.dataset.attIndex, 10)];
        if (!att) return;
        chip.addEventListener('click', () => openAtt(att));
        // dragged onto a mail being written, it is attached to it
        window.GMAttachmentDrag?.makeSource(chip, { id, name: att.name, accountId: activeAccountId, folder: folderValue, type: att.contentType });
        chip.addEventListener('contextmenu', (e) => { e.preventDefault(); showMenu(e.clientX, e.clientY, att); });
      });
    })();

    // ASCOLTA toggle
    const mailAudio = byId('mailAudio');
    const btnAscolta = byId('btnAscolta');
    if (mailAudio && btnAscolta) {
      let isPlaying = false;
      btnAscolta.addEventListener('click', () => {
        if (isPlaying) {
          mailAudio.pause(); mailAudio.currentTime = 0;
          setVoicePlaybackActive(false);
          btnAscolta.textContent = '◉ ' + T('listen','ASCOLTA'); isPlaying = false;
        } else {
          setVoicePlaybackActive(true);
          mailAudio.play(); btnAscolta.textContent = '◻ ' + T('mv_stop_upper','STOP'); isPlaying = true;
        }
      });
      mailAudio.onended = () => { setVoicePlaybackActive(false); btnAscolta.textContent = '◉ ' + T('listen','ASCOLTA'); isPlaying = false; };
      mailAudio.onpause = () => { setVoicePlaybackActive(false); };
      // Esposta globale: permette a "giga stop" (voice_mail.js) di fermare la lettura mail
      window.stopMailReading = () => {
        try { mailAudio.pause(); mailAudio.currentTime = 0; } catch (e) {}
        setVoicePlaybackActive(false);
        btnAscolta.textContent = '◉ ' + T('listen','ASCOLTA');
        isPlaying = false;
      };
    }

    // RIASSUMI toggle
    byId('btnRiassumi')?.addEventListener('click', async () => {
      const btn = byId('btnRiassumi');
      if (btn._playing && btn._audio) {
        btn._audio.pause(); btn._audio.currentTime = 0;
        btn.innerHTML = GMIcons.svg('clipboard') + ' ' + T('summarize_upper','RIASSUMI'); btn._playing = false; return;
      }
      try {
        btn.textContent = '...';
        const summaryText = await ensureMailSummary(id, activeAccountId, detail, folderValue);
        if (!summaryText) {
          btn.innerHTML = GMIcons.svg('clipboard') + ' ' + T('summarize_upper','RIASSUMI');
          return;
        }
        const blob = await api.speakText(summaryText);
        const url  = URL.createObjectURL(blob);
        btn._audio = new Audio(url);
        setVoicePlaybackActive(true);
        btn._audio.play(); btn._playing = true; btn.textContent = '◻ ' + T('mv_stop_upper','STOP');
        btn._audio.onended = () => { setVoicePlaybackActive(false); btn.innerHTML = GMIcons.svg('clipboard') + ' ' + T('summarize_upper','RIASSUMI'); btn._playing = false; URL.revokeObjectURL(url); };
        btn._audio.onpause = () => { setVoicePlaybackActive(false); };
      } catch (e) { showToast(T('mv_tts_error','Errore TTS') + `: ${e}`); }
    });

    if (!window.Features || Features.has('/mail/{message_id}/folder_suggestion')) {
      loadFolderSuggestion(id, detail).catch(e => console.error('loadFolderSuggestion:', e));
    }

    // SUGGERIMENTO RISPOSTA PROATTIVO
    if (msg._reply_suggestion?.has_suggestion) {
      const s = msg._reply_suggestion;
      const confLabel = s.confidence === 'alta' ? '●' : s.confidence === 'media' ? '◐' : '○';
      const suggestBox = byId('mailSuggestionBox');
      if (suggestBox) {
        suggestBox.classList.remove('hidden');
        const banner = document.createElement('div');
        banner.className = 'reply-suggestion-banner';
        const previewText = (s.draft || '').slice(0, 120) + (s.draft?.length > 120 ? '...' : '');
        banner.innerHTML =
          '<div class="mail-suggestion-title">' + confLabel + ' ' + T('mv_suggested_reply','RISPOSTA SUGGERITA') + ' ' + T('mv_used_times','(usata {n} volte)').replace('{n}', () => s.frequency) + '</div>' +
          '<div class="suggestion-preview">' + esc(previewText) + '</div>' +
          '<div class="mail-suggestion-actions">' +
          '<button class="btn btn-secondary" id="btnUseSuggestion">'+T('use_draft','USA QUESTA BOZZA')+'</button>' +
          '<button class="btn btn-secondary" id="btnDismissReplySuggestion">'+T('ignore','IGNORA')+'</button>' +
          '</div>';
        suggestBox.appendChild(banner);
        byId('btnUseSuggestion')?.addEventListener('click', () => {
          replyAttachments = [];
          currentReplyDefaultTo = sender || '';
          currentReplyDefaultSubject = /^re:/i.test(msg.subject || '')
            ? (msg.subject || '')
            : 'Re: ' + (msg.subject || '(nessun oggetto)');
          openNativeReplyWindow(currentReplyDefaultTo, currentReplyDefaultSubject);
          setTimeout(() => {
            if (byId('replyText')) byId('replyText').value = s.draft || '';
            currentDraft = s.draft || '';
            currentInstruction = '';
          }, 50);
          banner.remove();
        });
        byId('btnDismissReplySuggestion')?.addEventListener('click', () => banner.remove());
      }
    }

    // BLOCCA SIMILI: filtro per oggetto (precompilato), da qualunque mittente
    byId('btnSpamFilter')?.addEventListener('click', () => {
      window.SpamFilterUI?.open({ field: 'subject', contains: msg.subject || '' }, async () => {
        resetMailDetail();
        await refreshCurrentFolder();
      });
    });

    // SPAM
    // Spam means "and not again": the mail goes to the spam folder and a
    // filter on the sender's address keeps the next ones out, on every
    // tick. Moving one mail alone changed nothing for the following week.
    byId('btnSpam')?.addEventListener('click', async () => {
      const blockable = sender && sender.includes('@');
      const question = blockable
        ? T('move_to_spam_block', 'Spostare in spam e bloccare le prossime mail di {s}?').replace('{s}', sender)
        : T('move_to_spam', 'Spostare in spam?');
      if (!(await GMDialog.confirm(question))) return;
      try {
        await api.spamMail(id, activeAccountId, currentFolder);
        document.querySelector(`[data-id="${id}"]`)?.remove();
        resetMailDetail();
        if (blockable) {
          try {
            const r = await api.createSpamFilter({ field: 'from', contains: sender, action: 'spam',
              all_accounts: false, account_id: activeAccountId || null, apply_now: true });
            const moved = Number(r?.moved || 0);
            showToast(T('sender_blocked', 'Mittente bloccato: {s}').replace('{s}', sender)
              + (moved ? ' · ' + T('sf_moved', '{n} mail spostate').replace('{n}', moved) : ''), 'success');
            window.SpamFilterUI?.refreshList?.();
          } catch (e) { showToast(T('sf_block_failed', 'Mail in spam, ma il mittente non è stato bloccato') + `: ${e.message || e}`); }
        }
        await refreshCurrentFolder();
      } catch (e) { showToast(T('mv_spam_error','Errore spam') + `: ${e}`); }
    });

    // NON È SPAM — endpoint dedicato che blocca l'auto-route
    byId('btnNotSpam')?.addEventListener('click', async () => {
      try {
        const folder = selectedMailFolder || getCurrentFolderRequestValue();
        const params = new URLSearchParams();
        if (activeAccountId) params.append('account_id', activeAccountId);
        if (folder) params.append('folder', folder);
        const res = await fetch(`${window.GIGAMAIL_API}/mail/${encodeURIComponent(id)}/not_spam?${params}`, { method: 'POST' });
        if (!res.ok) throw new Error(await res.text());
        const data = await res.json();
        const moved = data.moved || 1;
        // Rimuovi dalla lista tutte le mail visibili (potrebbero essere state spostate in bulk)
        await refreshCurrentFolder();
        resetMailDetail();
        showToast((moved > 1
          ? T('mv_moved_to_inbox_many','{n} mail spostate in INBOX').replace('{n}', () => moved)
          : T('mv_moved_to_inbox_one','Mail spostata in INBOX')));
      } catch (e) { showToast(T('error','Errore') + `: ${e}`); }
    });

    // ELIMINA
    byId('btnDelete')?.addEventListener('click', async () => {
      if (!(await GMDialog.confirm(T('confirm_delete', 'Eliminare questa mail?'), { danger: true }))) return;
      try {
        await api.deleteMail(id, activeAccountId);
        document.querySelector(`[data-id="${id}"]`)?.remove();
        resetMailDetail();
      } catch (e) { showToast(T('mv_delete_error','Errore eliminazione') + `: ${e}`); }
    });

    // + OGGI: the mail on today's board (renderer_tasks.js); the card closes
    // itself when a reply to this mail goes out
    byId('btnAddToToday')?.addEventListener('click', () => {
      window.TasksBoard?.addFromMail({ account_id: activeAccountId, message_id: id,
        subject: msg.subject || '', from: sender || '' });
    });

    byId('btnMarkUnread')?.addEventListener('click', async () => {
      try {
        const folderValue = selectedMailFolder || getCurrentFolderRequestValue();
        await fetch(`${window.GIGAMAIL_API}/mail/${encodeURIComponent(selectedMailId)}/unread?account_id=${activeAccountId}&folder=${encodeURIComponent(folderValue||'')}`, { method: 'POST' });
        // Rimarca come unread nel DOM
        document.querySelectorAll('.mail-item').forEach(el => {
          if (el.dataset.id === selectedMailId) el.classList.add('unread');
        });
        showToast(T('mv_marked_unread','Marcata come non letta'));
      } catch(e) { showToast(T('error','Errore') + ': ' + e); }
    });

    // STAMPA: system print dialog, with the mail's header on top
    byId('btnPrint')?.addEventListener('click', async () => {
      if (!window.electronAPI?.printMail) return;
      const doc = window.MailRender.printableHtml({
        subject: msg.subject || T('no_subject', '(nessun oggetto)'),
        from: senderName && senderName !== sender ? `${senderName} <${sender}>` : sender,
        to: (msg.toRecipients || []).map(r => r?.emailAddress?.address || '').filter(Boolean).join(', '),
        cc: (msg.ccRecipients || []).map(r => r?.emailAddress?.address || '').filter(Boolean).join(', '),
        date: fmtDate(msg.receivedDateTime || msg.sentDateTime),
      }, isHtmlBody ? (effectiveHtml || rawHtml) : bodyText, {
        isHtml: isHtmlBody,
        resolveCid: (cid) => {
          const att = window.MailRender.matchAttachment(cid, msg.attachments || []);
          return att ? api.getAttachmentUrl(id, att.name, activeAccountId, folderValue) : null;
        },
        labels: { from: T('from_label', 'Da'), to: T('print_to', 'A'), cc: T('print_cc', 'Cc'), date: T('print_date', 'Data') },
      });
      try {
        const res = await window.electronAPI.printMail(doc);
        if (res && !res.ok && !res.canceled) showToast(T('print_error', 'Stampa non riuscita') + (res.error ? `: ${res.error}` : ''));
      } catch (e) { showToast(T('print_error', 'Stampa non riuscita') + `: ${e.message || e}`); }
    });

    byId('btnShowReply')?.addEventListener('click', () => {
      replyAttachments = [];
      currentReplyCc = [];
      currentReplyDefaultTo = sender || '';
      currentReplyDefaultSubject = /^re:/i.test(msg.subject || '')
        ? (msg.subject || '')
        : `Re: ${msg.subject || '(nessun oggetto)'}`;
      openNativeReplyWindow(currentReplyDefaultTo, currentReplyDefaultSubject);
    });
    byId('btnShowReplyAll')?.addEventListener('click', () => {
      replyAttachments = [];
      currentReplyCc = [];
      const ownEmail = (activeAccountId
        ? (window._accounts?.find(a => a.id === activeAccountId)?.email || '')
        : ''
      ).toLowerCase();
      const allAddrs = [
        ...(msg.toRecipients || []),
        ...(msg.ccRecipients || []),
      ]
        .map(r => r?.emailAddress?.address || '')
        .filter(a => a && a.toLowerCase() !== ownEmail && a.toLowerCase() !== sender.toLowerCase());
      const ccAddrs = [...new Set(allAddrs)];
      currentReplyCc = ccAddrs;
      currentReplyDefaultTo = sender || '';
      currentReplyDefaultSubject = /^re:/i.test(msg.subject || '')
        ? (msg.subject || '')
        : `Re: ${msg.subject || '(nessun oggetto)'}`;
      // Passa ccAddrs direttamente alla reply window
      if (window.electronAPI?.openReplyWindow) {
        window.electronAPI.openReplyWindow({
          sender:      currentReplyDefaultTo,
          subject:     currentReplyDefaultSubject,
          id:          selectedMailId,
          folder:      selectedMailFolder,
          account_id:  activeAccountId,
          instruction: '',
          body_text:   window._currentMailBodyText || '',
          original_text: window._currentMailReadText || '',
          encrypted:   !!window._currentMailEncrypted,
          replyAll:    true,
          ccAddrs,
        });
      } else {
        openReplyModal(currentReplyDefaultTo, currentReplyDefaultSubject);
      }
    });
    byId('btnMove')?.addEventListener('click', () => openMoveMailPanel(id));
    byId('btnForward')?.addEventListener('click', () => openForwardComposer(msg));
    byId('btnContinueDraft')?.addEventListener('click', () => continueMailboxDraft(msg, id, folderValue));

    byId('btnReplyVoice')?.addEventListener('click', () => byId('btnVoice')?.click());
    byId('btnGenerateReply')?.addEventListener('click', generateReply);
    byId('btnSendReply')?.addEventListener('click', sendReply);
    byId('replyToInput')?.addEventListener('input', () => handleAddressAutocomplete('replyToInput', 'replyToAutocomplete'));
    byId('replyToInput')?.addEventListener('focus', () => handleAddressAutocomplete('replyToInput', 'replyToAutocomplete'));
    byId('replySubjectInput')?.addEventListener('focus', () => hideAutocompleteBoxes());
    byId('replyText')?.addEventListener('focus', () => hideAutocompleteBoxes());
    byId('replyText')?.addEventListener('click', () => hideAutocompleteBoxes());

    // Allegati reply
    byId('btnReplyAttach')?.addEventListener('click', () => byId('replyFileInput')?.click());
    byId('replyFileInput')?.addEventListener('change', async (e) => {
      for (const file of e.target.files) {
        const data_b64 = await new Promise((res, rej) => {
          const reader = new FileReader();
          reader.onload = () => res(reader.result.split(',')[1]);
          reader.onerror = rej;
          reader.readAsDataURL(file);
        });
        replyAttachments.push({ name: file.name, data_b64, type: file.type || 'application/octet-stream', size: file.size });
      }
      e.target.value = '';
      renderReplyAttachments();
    });

  } catch (e) {
    detail.className = '';
    detail.innerHTML = `<div style="padding:20px;color:var(--red);font-family:var(--mono);font-size:11px">${T('error','Errore')}: ${esc(String(e))}</div>`;
  }
}

// The same width as the compact rule in style_v2.css.
const COMPACT_MQ = window.matchMedia ? window.matchMedia('(max-width: 440px)') : null;

function openMailWindow(id, overrideFolder = null) {
  // La finestra mail e' una BrowserWindow con il suo preload (mail_window.html),
  // non un window.open: main.js nega i blob: e la pipeline di rendering e'
  // la stessa della finestra principale (mail_render.js).
  if (!id) return;
  const folder = cleanFolder(overrideFolder) || null;
  if (window.electronAPI?.openMailWindow) {
    window.electronAPI.openMailWindow({ id, folder, account_id: activeAccountId || null });
  } else {
    openMail(id, folder);
  }
}

function openForwardComposer(msg) {
  const sender = msg?.from?.emailAddress?.address || '';
  const senderName = msg?.from?.emailAddress?.name || sender;
  const subject = msg?.subject || '';
  let bodyText = msg?.body_text || msg?.bodyPreview || '';
  const rawForward = msg?.body?.content || '';
  const isHtmlForward = (msg?.body?.contentType||'').toLowerCase() === 'html' || rawForward.trimStart().startsWith('<');
  if (isHtmlForward && rawForward) {
    bodyText = MailView.htmlToText(rawForward);
  }
  const dateText = fmtDate(msg?.receivedDateTime || msg?.sentDateTime || msg?.createdDateTime);
  const forwardSubject = /^fwd:/i.test(subject) ? subject : `Fwd: ${subject || '(nessun oggetto)'}`;
  const forwardBody = [
    '',
    '',
    '---------- Messaggio inoltrato ----------',
    `Da: ${senderName}${sender ? ` <${sender}>` : ''}`,
    `Data: ${dateText}`,
    `Oggetto: ${subject || '(nessun oggetto)'}`,
    '',
    bodyText || '',
  ].join('\n');

  if (window.electronAPI?.openReplyWindow) {
    // Forward via finestra reply (gestisce mode:'forward' e ri-allega gli originali)
    window.electronAPI.openReplyWindow({
      mode: 'forward',
      sender: '',
      subject: forwardSubject,
      body: forwardBody,
      forward_subject: forwardSubject,
      forward_body: forwardBody,
      id: null,
      account_id: activeAccountId,
      // riferimenti per scaricare e ri-allegare gli allegati dell'originale
      forward_attachments: (msg.attachments || []).map(a => a.name).filter(Boolean),
      forward_src_id: msg.id,
      forward_src_folder: msg.folder || '',
      forward_src_account: activeAccountId,
    });
  } else if (window.electronAPI?.openNewMailWindow) {
    window.electronAPI.openNewMailWindow({
      account_id: activeAccountId,
      subject: forwardSubject,
      body: forwardBody,
    });
  } else {
    // fallback pannello inline
    if (byId('newMailTo')) byId('newMailTo').value = '';
    if (byId('newMailCc')) byId('newMailCc').value = '';
    if (byId('newMailBcc')) byId('newMailBcc').value = '';
    if (byId('newMailSubject')) byId('newMailSubject').value = forwardSubject;
    if (byId('newMailBody')) byId('newMailBody').value = forwardBody;
    if (byId('newMailStatus')) byId('newMailStatus').textContent = '';
    pendingAttachments = [];
    renderPendingAttachments();
    inlineDraftId = null;
    autosaveSignature = '';
    setHidden('newMailPanel', false);
    byId('newMailTo')?.focus();
  }
}

// The search box asks the mail server unless the user switched it to the
// archive on this PC (the button in the box).
const SEARCH_ARCHIVE_KEY = 'gm-search-archive';
let searchSeq = 0;   // the search whose answer may draw the list
// A folder opened while a search is still out: its answer is dropped.
function dropPendingSearch() { searchSeq += 1; }
function searchSource() {
  try { return localStorage.getItem(SEARCH_ARCHIVE_KEY) === '1' ? 'archive' : 'server'; } catch (e) { return 'server'; }
}

// ── Binding dei bottoni della lista, delle cartelle e della ricerca ─────────
function bindMailEvents() {
  on('btnRefreshMail', 'click', async () => {
    try {
      await fetch(`${window.GIGAMAIL_API}/cache/clear`, { method: 'POST' });
      showToast(T('mv_identity_cache_cleared','Cache identity svuotata'));
    } catch(e) {}
    await refreshCurrentFolder();
  });

  on('btnPriority', 'click', () => {
    priorityMode = !priorityMode;
    byId('btnPriority')?.classList.toggle('active', priorityMode);
    if (currentFolder === 'inbox') refreshCurrentFolder();
  });

  on('btnUnreadOnly', 'click', () => {
    unreadOnly = !unreadOnly;
    UnreadFilter.syncTab(byId('btnUnreadOnly'), unreadOnly, currentFolder);
    if (UnreadFilter.applies(currentFolder)) refreshCurrentFolder().catch(() => {});
  });

  on('btnSearchMail', 'click', async () => {
    const q = byId('mailSearch')?.value.trim() || '';
    // Only the latest search draws the list: a slow answer of the mail
    // server arriving after the box was switched to the archive, after
    // another search or after the box was emptied would put its results
    // under the wrong title.
    const mine = ++searchSeq;
    if (!q) { setFolderTitle(currentFolder, currentFolderLabel); await refreshCurrentFolder(); return; }
    // The list now holds search results, possibly from several folders:
    // the title said "Inbox" and the results looked like an unfiltered inbox.
    const title = byId('currentFolderLabel');
    if (title) {
      title.removeAttribute('data-i18n');
      title.textContent = T('search_results_for', 'Risultati per') + ' «' + q + '»';
    }
    // The search asks the mail server and can take several seconds: say
    // so in the list, or the old inbox stays on screen and the search
    // looks like it did nothing.
    const list = byId('mailList');
    if (list) list.innerHTML = '<div class="list-empty">' + T('searching', 'Sto cercando…') + '</div>';
    try {
      const results = await api.searchMail(q, activeAccountId, searchSource());
      if (mine !== searchSeq) return;
      renderMailList(results);
      setText('statMail', Array.isArray(results) ? results.length : 0);
    } catch (e) {
      console.error('searchMail:', e);
      if (mine !== searchSeq) return;
      if (list) {
        const box = document.createElement('div');
        box.className = 'list-empty';
        box.textContent = T('error', 'Errore') + ': ' + String((e && e.message) || e);
        list.replaceChildren(box);
      }
    }
  });
  on('mailSearch', 'keydown', (e) => { if (e.key === 'Enter') byId('btnSearchMail')?.click(); });
  // Where the box searches: the mail server (as always) or, with this on,
  // GigaMail's archive on this PC. The choice is kept.
  const showSearchSource = () => {
    const btn = byId('btnSearchArchive');
    const on_ = searchSource() === 'archive';
    btn?.classList.toggle('active', on_);
    btn?.setAttribute('aria-pressed', on_ ? 'true' : 'false');
  };
  on('btnSearchArchive', 'click', () => {
    try { localStorage.setItem(SEARCH_ARCHIVE_KEY, searchSource() === 'archive' ? '0' : '1'); } catch (e) { /* not kept */ }
    showSearchSource();
    // a search on screen is run again where the user now wants it
    if (byId('mailSearch')?.value.trim()) byId('btnSearchMail')?.click();
  });
  showSearchSource();

  // Folder menu
  on('btnMore', 'click', (e) => { e.stopPropagation(); byId('moreDropdown')?.classList.toggle('hidden'); });
  on('btnShowInbox',   'click', async () => { await openFolder('inbox',   'btnShowInbox'); });
  on('btnShowSent',    'click', async () => { await openFolder('sent',    'btnShowSent'); });
  on('btnShowDrafts',  'click', async () => { await openFolder('drafts',  'btnShowDrafts'); });
  on('btnShowSpam',    'click', async () => { await openFolder('spam',    'btnShowSpam'); });
  on('btnShowDeleted', 'click', async () => { await openFolder('deleted', 'btnShowDeleted'); });

  // Cartelle personalizzate e spostamento
  on('btnCreateFolder', 'click', openCreateFolderPanel);
  on('btnAddFolder',    'click', openCreateFolderPanel);
  on('btnCloseFolderPanel', 'click', () => setHidden('folderPanel', true));
  on('btnSaveFolder', 'click', saveFolder);
  on('folderNameInput', 'input', () => refreshFolderKeywordSuggestion());
  on('folderKeywordsInput', 'input', () => { folderKeywordsDirty = true; });
  on('btnRefreshCustomFolders', 'click', async () => {
    await refreshCurrentFolder();
    showToast(T('mv_refreshed','Aggiornato'));
  });
  on('btnCloseMoveMailPanel', 'click', () => setHidden('moveMailPanel', true));
  // La X in alto ha un id suo: senza questo la finestra Sposta non si chiudeva.
  on('btnCloseMoveMailPanel2', 'click', () => setHidden('moveMailPanel', true));
  on('btnRefreshFolders', 'click', () => loadMailFolders(false));
  on('btnConfirmMoveMail', 'click', moveSelectedMail);

  // Click fuori chiude il menu cartelle
  document.addEventListener('click', (e) => {
    const more    = byId('moreDropdown');
    const btnMore = byId('btnMore');
    if (more && !more.contains(e.target) && btnMore && !btnMore.contains(e.target)) {
      more.classList.add('hidden');
    }
  });
}
