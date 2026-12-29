const { contextBridge, ipcRenderer, webUtils } = require('electron');
// Base URL del backend, decisa dal main (ADE_CONSOLE_PORT) e passata qui
// via additionalArguments: la pagina la legge da window.GIGAMAIL_API.
const GIGAMAIL_API = ((process.argv || []).find((a) => a.startsWith('--gigamail-api=')) || '').slice('--gigamail-api='.length) || 'http://127.0.0.1:8002';
contextBridge.exposeInMainWorld('GIGAMAIL_API', GIGAMAIL_API);

const API = GIGAMAIL_API;

async function apiJson(url, options = {}) {
  const response = await fetch(url, options);
  const text = await response.text();

  let payload;
  try {
    payload = text ? JSON.parse(text) : {};
  } catch {
    payload = { raw: text };
  }

  if (!response.ok) {
    // FastAPI manda gli errori di validazione come lista di oggetti: senza
    // questa riga arrivavano a video come "[object Object]".
    const detail = Array.isArray(payload?.detail)
      ? payload.detail.map((d) => d?.msg || JSON.stringify(d)).join('; ')
      : payload?.detail;
    const message =
      detail ||
      payload?.message ||
      payload?.raw ||
      `HTTP ${response.status}`;
    const err = new Error(String(message));
    // what kind of failure, when the backend names it (agent_login: Claude
    // Code is signed out, the agent bar offers the sign-in)
    const kind = response.headers.get('X-GigaMail-Error');
    if (kind) err.code = kind;
    throw err;
  }

  return payload;
}

async function apiBlob(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) {
    let text = '';
    try { text = await response.text(); } catch {}
    throw new Error(text || `HTTP ${response.status}`);
  }
  return response.blob();
}

contextBridge.exposeInMainWorld('electronAPI', {
  // the language the page applied: the main process shows its own texts in it
  setLang:        (lang) => ipcRenderer.send('set-lang', lang),
  // barra dell'agente nella scheda di destra
  agentCommand:   (body) => apiJson(`${API}/agent/command`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
  agentComplete:  (body) => apiJson(`${API}/agent/command/complete`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
  agentCancel:    (body) => apiJson(`${API}/agent/command/cancel`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
  // Claude Code signed out: sign in again from the bar
  claudeLoginStatus: () => apiJson(`${API}/agent/claude/login`),
  claudeLoginStart:  () => apiJson(`${API}/agent/claude/login`, { method: 'POST' }),
  claudeLoginCode:   (code) => apiJson(`${API}/agent/claude/login/code`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code }) }),
  approveRequest: (id)   => apiJson(`${API}/approvals/${encodeURIComponent(id)}/approve`, { method: 'POST' }),
  rejectRequest:  (id)   => apiJson(`${API}/approvals/${encodeURIComponent(id)}/reject`, { method: 'POST' }),
  getRequest:     (id)   => apiJson(`${API}/approvals/${encodeURIComponent(id)}`),
  openExternal:   (url) => ipcRenderer.invoke('open-external', url),  // whitelist nel main
  getAppVersion:  () => ipcRenderer.invoke('app-version'),  // for "what is new" after an update
  // The watcher starts at login (login_start.js): the choice, and whether this install can.
  getLoginStart:  () => ipcRenderer.invoke('login-start-get'),
  setLoginStart:  (change) => ipcRenderer.invoke('login-start-set', change),
  onOpenMail:     (callback) => ipcRenderer.on('open-mail', (_, data) => callback(data)),
  onShowPending:  (callback) => ipcRenderer.on('show-pending-view', () => callback()),
  // today's board: the morning popup and a click on a reminder (main.js checkTasks)
  onTasksBrief:   (callback) => ipcRenderer.on('tasks-brief', (_, tick) => callback(tick)),
  onShowTasks:    (callback) => ipcRenderer.on('show-tasks-view', () => callback()),
  onNewMail:      (callback) => ipcRenderer.on('new-mail',  (_, data) => callback(data)),
  closeWindow:    () => ipcRenderer.send('window-close'),
  minimizeWindow: () => ipcRenderer.send('window-minimize'),
  maximizeWindow: () => ipcRenderer.send('window-maximize'),
  openMailWindow:   (data) => ipcRenderer.send('open-mail-window', data),
  onDockMailBack:      (cb)  => ipcRenderer.on('dock-mail-back', (_, data) => cb(data)),
  openMarketingWindow: ()    => ipcRenderer.send('open-marketing-window'),
  openAskWindow:       (data) => ipcRenderer.send('open-ask-window', data),
  openCalendarWindow:  ()    => ipcRenderer.send('open-calendar-window'),
  onOpenReplyFor:     (cb)  => ipcRenderer.on('open-reply-for', (_, data) => cb(data)),
  openNewMailWindow:  (data) => ipcRenderer.send('open-new-mail-window', data),
  openReplyWindow:    (data) => ipcRenderer.send('open-reply-window', data),
  openApprovalWindow: (requestId, action) => ipcRenderer.send('open-approval-window', { request_id: requestId, action }),
  toggleCompact: () => ipcRenderer.invoke('toggle-compact'),
  // { any: true }: every kind of file first (the agent bar), not documents
  pickFiles: (opts) => ipcRenderer.invoke('pick-files', opts),
  // the full path of a file dropped on the page ('' for one with no file
  // behind it, such as a pasted image)
  pathForFile: (file) => { try { return webUtils.getPathForFile(file) || ''; } catch { return ''; } },
  openAttachment:   (name, bytes) => ipcRenderer.invoke('mail-attachment-open',    { name, bytes }),
  saveAttachmentAs: (name, bytes) => ipcRenderer.invoke('mail-attachment-save-as', { name, bytes }),
  printMail:        (html) => ipcRenderer.invoke('print-mail', { html }),
});


contextBridge.exposeInMainWorld('ademail', {

  // ---------------------------------------------------------------- AUTH
  getStatus:      () => apiJson(`${API}/auth/status`),
  startLogin:     () => apiJson(`${API}/auth/login`),
  // flowId: the id /auth/login gave with the code, so the answer is about that sign-in.
  completeLogin:  (flowId) => apiJson(`${API}/auth/complete${flowId ? `?flow_id=${encodeURIComponent(flowId)}` : ''}`, { method: 'POST' }),
  logout:         () => apiJson(`${API}/auth/logout`, { method: 'POST' }),

  // ------------------------------------------------- GOOGLE (calendario/Drive)
  // Separato dall'account Gmail via IMAP: quello e' la POSTA, questo e'
  // calendario e file. Collegare l'uno non collega l'altro.
  googleStatus:   () => apiJson(`${API}/google/status`),
  googleLogin:    () => apiJson(`${API}/google/auth/login`),
  googleComplete: () => apiJson(`${API}/google/auth/complete`, { method: 'POST' }),
  googleLogout:   (email) => apiJson(
    `${API}/google/auth/logout?email=${encodeURIComponent(email || '')}`,
    { method: 'POST' }),
  getCalendarProvider: () => apiJson(`${API}/calendar/provider`),
  setCalendarProvider: (p) => apiJson(`${API}/calendar/provider/${p}`, { method: 'POST' }),

  // ------------------------------------------------- ZOOM (link video call)
  // Il Client Secret va al backend e non torna: lo stato non lo contiene.
  zoomStatus: () => apiJson(`${API}/zoom/status`),
  zoomSetup:  (dati) => apiJson(`${API}/zoom/setup`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(dati || {}),
  }),
  zoomLink:   (url) => apiJson(`${API}/zoom/link`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url: url || '' }),
  }),
  zoomTest:   () => apiJson(`${API}/zoom/test`, { method: 'POST' }),
  zoomRemove: () => apiJson(`${API}/zoom/remove`, { method: 'POST' }),

  // ---------------------------------------------------------------- ACCOUNTS
  getAccounts:      () => apiJson(`${API}/accounts`),
  getActiveAccount: () => apiJson(`${API}/accounts/active`),
  switchAccount:    (id) => apiJson(`${API}/accounts/active/${id}`, { method: 'POST' }),
  deleteAccount:    (id) => apiJson(`${API}/accounts/${id}`, { method: 'DELETE' }),
  getProviders:     () => apiJson(`${API}/accounts/providers`),
  // Account groups: several accounts shown as one (a view, not a merge).
  getAccountGroups:  () => apiJson(`${API}/accounts/groups`),
  mergeAccounts:     (sourceId, targetId) => apiJson(`${API}/accounts/groups/merge`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ source_id: sourceId, target_id: targetId }),
  }),
  splitAccountGroup: (groupId) => apiJson(`${API}/accounts/groups/${groupId}`, { method: 'DELETE' }),

  addImapAccount: (name, email, password, provider, imapHost, imapPort, smtpHost, smtpPort) =>
    apiJson(`${API}/accounts/imap`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, email, password, provider,
        imap_host: imapHost, imap_port: imapPort,
        smtp_host: smtpHost, smtp_port: smtpPort }),
    }),

  // ---------------------------------------------------------------- MAIL
  getMail: (top = 20, skip = 0, priority = false, accountId = null) => {
    let url = `${API}/mail?top=${top}&skip=${skip}&priority=${priority}`;
    if (accountId) url += `&account_id=${accountId}`;
    return apiJson(url);
  },

  readMail: (id, accountId = null, folder = null) => {
    let url = `${API}/mail/${encodeURIComponent(id)}`;
    const params = [];
    if (accountId) params.push(`account_id=${encodeURIComponent(accountId)}`);
    if (folder) params.push(`folder=${encodeURIComponent(folder)}`);
    if (params.length) url += `?${params.join('&')}`;
    return apiJson(url);
  },

  // the human opened the mail: mark it read on the server (reading does not)
  markRead: (id, accountId = null, folder = null) => {
    let url = `${API}/mail/${encodeURIComponent(id)}/read`;
    const params = [];
    if (accountId) params.push(`account_id=${encodeURIComponent(accountId)}`);
    if (folder) params.push(`folder=${encodeURIComponent(folder)}`);
    if (params.length) url += `?${params.join('&')}`;
    return apiJson(url, { method: 'POST' });
  },

  getSummary: (id, accountId = null, folder = null) => {
    let url = `${API}/mail/${encodeURIComponent(id)}/summary`;
    const params = [];
    if (accountId) params.push(`account_id=${encodeURIComponent(accountId)}`);
    if (folder) params.push(`folder=${encodeURIComponent(folder)}`);
    if (params.length) url += `?${params.join('&')}`;
    return apiJson(url);
  },

  getFolderSuggestion: (id, accountId = null, folder = null) => {
    let url = `${API}/mail/${encodeURIComponent(id)}/folder_suggestion`;
    const params = [];
    if (accountId) params.push(`account_id=${encodeURIComponent(accountId)}`);
    if (folder) params.push(`folder=${encodeURIComponent(folder)}`);
    if (params.length) url += `?${params.join('&')}`;
    return apiJson(url);
  },

  replyDraft: (id, instruction, accountId = null, folder = null) => {
    let url = `${API}/mail/${encodeURIComponent(id)}/reply_draft`;
    const params = [];
    if (accountId) params.push(`account_id=${encodeURIComponent(accountId)}`);
    if (folder) params.push(`folder=${encodeURIComponent(folder)}`);
    if (params.length) url += `?${params.join('&')}`;
    return apiJson(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ instruction }),
    });
  },

  sendMail: (
    to,
    subject,
    body,
    replyToId = null,
    originalDraft = null,
    instruction = null,
    accountId = null,
    attachments = null,
    cc = null,
    bcc = null,
    answersFolder = null
  ) => {
    let url = `${API}/mail/send`;
    if (accountId) url += `?account_id=${accountId}`;
    return apiJson(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ to, subject, body,
        reply_to_id: replyToId, answers_folder: answersFolder || '',
        original_draft: originalDraft, instruction,
        attachments: attachments || [], cc: cc || [], bcc: bcc || [] }),
    });
  },

  // source 'archive': GigaMail's archive on this PC instead of the mail server
  searchMail: (q, accountId = null, source = null) => {
    let url = `${API}/mail/search/${encodeURIComponent(q)}`;
    const params = [];
    if (accountId) params.push(`account_id=${accountId}`);
    if (source === 'archive') params.push('source=archive', 'top=50');
    if (params.length) url += `?${params.join('&')}`;
    return apiJson(url);
  },

  getTtsUrl: (id, accountId = null, folder = null) => {
    let url = `${API}/mail/${encodeURIComponent(id)}/tts`;
    const params = [];
    if (accountId) params.push(`account_id=${encodeURIComponent(accountId)}`);
    if (folder) params.push(`folder=${encodeURIComponent(folder)}`);
    if (params.length) url += `?${params.join('&')}`;
    return url;
  },

  spamMail: (id, accountId = null, folder = null) => {
    let url = `${API}/mail/${encodeURIComponent(id)}/spam`;
    if (accountId) url += `?account_id=${accountId}`;
    if (folder) url += `${accountId ? '&' : '?'}folder=${encodeURIComponent(folder)}`;
    return apiJson(url, { method: 'POST' });
  },

  // Filtri spam: per oggetto, mittente o testo, da qualunque mittente
  listSpamFilters:  (accountId = null) => apiJson(`${API}/spam_filters${accountId ? `?account_id=${accountId}` : ''}`),
  createSpamFilter: (body) => apiJson(`${API}/spam_filters`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
  deleteSpamFilter: (id) => apiJson(`${API}/spam_filters/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  deleteMail: (id, accountId = null) => {
    let url = `${API}/mail/${encodeURIComponent(id)}`;
    if (accountId) url += `?account_id=${accountId}`;
    return apiJson(url, { method: 'DELETE' });
  },

  // ---------------------------------------------------------------- MAIL EXTRA
  getSentMail: (top = 20, accountId = null) => {
    let url = `${API}/mail/sent?top=${top}`;
    if (accountId) url += `&account_id=${accountId}`;
    return apiJson(url);
  },

  getDraftsMail: (top = 20, accountId = null) => {
    let url = `${API}/mail/drafts?top=${top}`;
    if (accountId) url += `&account_id=${accountId}`;
    return apiJson(url);
  },

  getSpamMail: (top = 20, accountId = null) => {
    let url = `${API}/mail/spam?top=${top}`;
    if (accountId) url += `&account_id=${accountId}`;
    return apiJson(url);
  },

  getDeletedMail: (top = 20, accountId = null) => {
    let url = `${API}/mail/deleted?top=${top}`;
    if (accountId) url += `&account_id=${accountId}`;
    return apiJson(url);
  },

  getFolderMail: (folderId, top = 20, accountId = null) => {
    let url = `${API}/mail/folder/${encodeURIComponent(folderId)}?top=${top}`;
    if (accountId) url += `&account_id=${accountId}`;
    return apiJson(url);
  },

  /** Only the unread mail of a folder (the "To read" tab). */
  getUnreadMail: (folder = 'inbox', top = 20, days = 5, accountId = null) => {
    let url = `${API}/mail/unread?top=${top}&days=${days}&folder=${encodeURIComponent(folder)}`;
    if (accountId) url += `&account_id=${accountId}`;
    return apiJson(url);
  },

  getMailFolders: (accountId = null) => {
    let url = `${API}/mail/folders`;
    if (accountId) url += `?account_id=${accountId}`;
    return apiJson(url);
  },

  createMailFolder: (name, keywords = [], accountId = null) => {
    let url = `${API}/mail/folders`;
    if (accountId) url += `?account_id=${accountId}`;
    return apiJson(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name, keywords }),
    });
  },

  deleteMailFolder: (folderId, accountId = null) => {
    let url = `${API}/mail/folders/${encodeURIComponent(folderId)}`;
    if (accountId) url += `?account_id=${accountId}`;
    return apiJson(url, { method: 'DELETE' });
  },

  moveMailToFolder: (id, folderId, accountId = null, sourceFolder = null) => {
    let url = `${API}/mail/${encodeURIComponent(id)}/move`;
    const params = [];
    if (accountId) params.push(`account_id=${encodeURIComponent(accountId)}`);
    if (sourceFolder) params.push(`source_folder=${encodeURIComponent(sourceFolder)}`);
    if (params.length) url += `?${params.join('&')}`;
    return apiJson(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ folder_id: folderId }),
    });
  },

  // draft: { id, to, cc, bcc, subject, body, reply_to_id }. Con lo stesso id
  // il backend aggiorna la bozza invece di crearne un'altra.
  saveDraft: (draft, accountId = null) =>
    apiJson(`${API}/mail/draft/save`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...draft, account_id: accountId }),
    }),

  getLocalDraft: (id) => apiJson(`${API}/mail/draft/local/${encodeURIComponent(id)}`),

  getLocalDrafts: (accountId = null) => {
    let url = `${API}/mail/draft/local`;
    if (accountId) url += `?account_id=${accountId}`;
    return apiJson(url);
  },

  deleteLocalDraft: (id) => apiJson(`${API}/mail/draft/local/${encodeURIComponent(id)}`, { method: 'DELETE' }),

  getAddresses: (q = '', accountId = null) => {
    const params = new URLSearchParams({ q });
    if (accountId) params.append('account_id', accountId);
    return apiJson(`${API}/addresses/search?${params}`);
  },

  // ---------------------------------------------------------------- ALLEGATI
  getAttachmentUrl: (id, filename, accountId=null, folder = null) => {
    let url = `${API}/mail/${encodeURIComponent(id)}/attachment/${encodeURIComponent(filename)}`;
    const params = [];
    if (accountId) params.push(`account_id=${encodeURIComponent(accountId)}`);
    if (folder) params.push(`folder=${encodeURIComponent(folder)}`);
    if (params.length) url += `?${params.join('&')}`;
    return url;
  },

  // ---------------------------------------------------------------- OFFICE UPLOAD
  uploadFile: async (file) => {
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch(`${API}/files/extract_text`, { method: 'POST', body: formData });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  // ---------------------------------------------------------------- OBSERVER
  getObserverStats: (accountId = null) => {
    let url = `${API}/observer/stats`;
    if (accountId) url += `?account_id=${accountId}`;
    return apiJson(url);
  },

  // ---------------------------------------------------------------- CALENDAR
  getEvents:         (days = 7) => apiJson(`${API}/calendar?days=${days}`),
  getTodaySummary:   () => apiJson(`${API}/calendar/today`),
  createEvent:       (data) => apiJson(`${API}/calendar`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }),
  updateEvent:       (id, data) => apiJson(`${API}/calendar/${encodeURIComponent(id)}`, {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }),
  deleteEvent:       (id) => apiJson(`${API}/calendar/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  getCalendarTtsUrl: () => `${API}/calendar/today/tts`,

  // ---------------------------------------------------------------- OFFICE
  createExcel: (data, instruction, filename) =>
    apiJson(`${API}/office/excel`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ data, instruction, filename }) }),

  createWord: (instruction, sourceText, filename, title) =>
    apiJson(`${API}/office/word`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ instruction, source_text: sourceText, filename, title }) }),

  // ---------------------------------------------------------------- TTS
  speakText: (text) =>
    apiBlob(`${API}/tts`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text }),
    }),

  // ---------------------------------------------------------------- IDENTITY
  getIdentity: (accountId) =>
    apiJson(`${API}/accounts/${accountId}/identity`),

  setIdentity: (accountId, data) =>
    apiJson(`${API}/accounts/${accountId}/identity`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  getSignature: (accountId) =>
    apiJson(`${API}/accounts/${accountId}/signature`),

  setSignature: (accountId, signature, sentVia, flower) =>
    apiJson(`${API}/accounts/${accountId}/signature`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        signature,
        ...(sentVia === undefined ? {} : { sent_via: !!sentVia }),
        ...(flower === undefined ? {} : { flower: !!flower }),
      }),
    }),

  getAttachmentMask: (accountId) =>
    apiJson(`${API}/accounts/${accountId}/attachment-mask`),

  // `fields` and `types` left out stay as they are on the server.
  setAttachmentMask: (accountId, enabled, fields, types) =>
    apiJson(`${API}/accounts/${accountId}/attachment-mask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ enabled: !!enabled, fields, types }),
    }),

  getMasks: (accountId) =>
    apiJson(`${API}/masks?account_id=${accountId}`),

  addMask: (accountId, value, labelType) =>
    apiJson(`${API}/masks`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ value, label_type: labelType || 'MASK', account_id: accountId }),
    }),

  deleteMask: (accountId, maskId) =>
    apiJson(`${API}/masks/${maskId}?account_id=${accountId}`, { method: 'DELETE' }),

  readLocalFile: (path) =>
    apiJson(`${API}/files/local?path=${encodeURIComponent(path)}`),

  getFolderIdentity: (accountId, folderId) =>
    apiJson(`${API}/accounts/${accountId}/folder-identity/${encodeURIComponent(folderId)}`),

  setFolderIdentity: (accountId, folderId, data) =>
    apiJson(`${API}/accounts/${accountId}/folder-identity/${encodeURIComponent(folderId)}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  deleteFolderIdentity: (accountId, folderId) =>
    apiJson(`${API}/accounts/${accountId}/folder-identity/${encodeURIComponent(folderId)}`, {
      method: 'DELETE',
    }),

  // ---------------------------------------------------------------- BULK MAIL
  bulkUpload: async (file) => {
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch(`${API}/bulk/upload`, { method: 'POST', body: formData });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  bulkStart: (payload, accountId = null) => {
    let url = `${API}/bulk/start`;
    if (accountId) url += `?account_id=${accountId}`;
    return apiJson(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  },

  bulkStatus: () => apiJson(`${API}/bulk/status`),

  bulkStop: () => apiJson(`${API}/bulk/stop`, { method: 'POST' }),

  smartDraft: (id, accountId = null, folder = null) => {
    let url = `${API}/mail/${encodeURIComponent(id)}/smart_draft`;
    const params = [];
    if (accountId) params.push(`account_id=${encodeURIComponent(accountId)}`);
    if (folder) params.push(`folder=${encodeURIComponent(folder)}`);
    if (params.length) url += `?${params.join('&')}`;
    return apiJson(url, { method: 'POST' });
  },

  // ---------------------------------------------------------------- MAIL MEMORY
  mailMemoryStats: () => apiJson(`${API}/mail/memory/stats`),

  mailMemorySender: (email) =>
    apiJson(`${API}/mail/memory/sender/${encodeURIComponent(email)}`),

  mailMemoryIndex: (accountId = null) => {
    let url = `${API}/mail/memory/index`;
    if (accountId) url += `?account_id=${accountId}`;
    return apiJson(url, { method: 'POST' });
  },

  mailMemoryStop: () => apiJson(`${API}/mail/memory/stop`, { method: 'POST' }),

  mailMemoryIndexerState: (accountId = null) => {
    let url = `${API}/mail/memory/indexer_state`;
    if (accountId) url += `?account_id=${accountId}`;
    return apiJson(url);
  },

  bulkGenerate: (instruction, subjectHint = '') =>
    apiJson(`${API}/bulk/generate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ instruction, subject_hint: subjectHint }),
    }),

  // ---------------------------------------------------------------- VOICE
  transcribeAudio: async (audioBlob) => {
    const formData = new FormData();
    formData.append('audio', audioBlob, 'recording.webm');
    const res = await fetch(`${API}/voice/transcribe`, { method: 'POST', body: formData });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  voiceCommand: (text, context = null, accountId = null) =>
    apiJson(`${API}/voice/command`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, context, account_id: accountId }),
    }),
});
