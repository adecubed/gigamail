const { app, BrowserWindow, session, shell, Notification, ipcMain, Menu, dialog } = require('electron');
const path = require('path');
const { autoUpdater } = require('electron-updater');
const { spawn, execFileSync } = require('child_process');
const fs = require('fs');
const http = require('http');
const crypto = require('crypto');
const Database = require('better-sqlite3');
const { restartReason, pidFromNetstat, pidFromLsof, portHeld, isConsoleBackend } = require('./backend_reuse');
const appPaths = require('./app_paths');
const { mt, setLang } = require('./main_i18n');
const { isExecutableName } = require('./attachment_guard');
const textMenu = require('./text_menu');
const linuxSandbox = require('./linux_sandbox');
const linuxRuntime = require('./linux_runtime');
const startupTiming = require('./startup_timing');
const unreadWatch = require('./unread_watch');
const backendWait = require('./backend_wait');
const loginStart = require('./login_start');
const watcherLock = require('./watcher_lock');
const newMailCover = require('./new_mail_cover');
const startNotes = require('./start_notes');
const whatsNew = require('./whats_new');

// From the creation of the process to the main window on screen: one line
// per start in mail/logs/startup.log (startup_timing.js).
const startTimer = startupTiming.createTimer(
  typeof process.getCreationTime === 'function' ? process.getCreationTime() : null);
startTimer.mark('main_loaded');

// Linux, packaged: never run without Chromium's sandbox (linux_sandbox.js).
// The AppImage launcher adds --no-sandbox by itself where user namespaces
// are missing; here the app stops and says why, before anything starts.
const SANDBOX_OFF = app.isPackaged && process.platform === 'linux'
  && linuxSandbox.disabled(process.argv, process.env);
if (SANDBOX_OFF) {
  app.whenReady().then(() => {
    const m = linuxSandbox.message(process.env, linuxSandbox.userNamespacesWork(execFileSync));
    console.error(`[GIGAMAIL] sandbox off, not starting: ${m.title}\n${m.body}`);
    dialog.showErrorBox(m.title, m.body);
    app.exit(78);
  });
}

// Started by the operating system at login, to start the watcher: no
// window, no backend, no single-instance lock (login_start.js).
const LOGIN_START = loginStart.isLoginStart(process.argv);

let mainWindow;
// Finestre di composizione come figlie della principale: Windows le tiene
// sopra il genitore, cosi' una risposta aperta da una finestra massimizzata
// non finisce dietro (prima capitava, e andava ripescata dalla barra).
const childParent = () => (mainWindow && !mainWindow.isDestroyed() ? mainWindow : undefined);
let serverProcess;
let notifPoller = null;
let lastUnreadCounts = {};

// Token di sessione per il backend console: generato qui, passato al processo
// Python via env, allegato a OGNI richiesta verso il backend (sia dal main
// che dalle finestre, via onBeforeSendHeaders). Persistito nella cartella
// dati (%APPDATA%/ADE su Windows, ~/.ade su macOS: app_paths.js) così un
// backend già attivo da un avvio precedente resta raggiungibile.
const API_PORT = parseInt(process.env.ADE_CONSOLE_PORT || '8002', 10);
const API = `http://127.0.0.1:${API_PORT}`;

function loadOrCreateToken() {
  const dir = appPaths.dataRoot();
  if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
  const tokenPath = path.join(dir, '.console_token');
  try {
    const existing = fs.readFileSync(tokenPath, 'utf-8').trim();
    if (existing) return existing;
  } catch (e) {}
  const token = crypto.randomBytes(24).toString('hex');
  fs.writeFileSync(tokenPath, token, { mode: 0o600 });
  return token;
}
const API_TOKEN = loadOrCreateToken();
// Click secret: proves a request comes from a window of this console, so a
// send clicked here needs no Windows Hello. Made at every launch, kept in
// memory only, handed to the backend on stdin and added only to requests of
// our own windows. The token file above is readable by any process of the
// user, an agent included; this secret is not (http_api/console_click.py).
const HUMAN_SECRET = crypto.randomBytes(32).toString('hex');

// ── Uscite verso il sistema ────────────────────────────────────────────────
// Solo http/https/mailto possono lasciare l'app. Qualunque altro schema
// chiesto da una pagina — file:, ms-*, javascript: — resta dentro: una
// pagina compromessa da una mail non deve poter far partire un eseguibile
// (shell.openExternal su file:// lo farebbe).
const SAFE_EXTERNAL = /^(https?:|mailto:)/i;
function openExternalSafe(url) {
  const u = String(url || '').trim();
  if (!SAFE_EXTERNAL.test(u)) {
    console.warn('[GIGAMAIL] openExternal rifiutato:', u.slice(0, 120));
    return false;
  }
  shell.openExternal(u);
  return true;
}

// Ogni finestra, nessuna esclusa: niente popup, niente navigazione fuori
// dai file locali; i link esterni sicuri vanno al browser di sistema.
function hardenWindow(win) {
  win.webContents.setWindowOpenHandler(({ url }) => {
    openExternalSafe(url);
    return { action: 'deny' };
  });
  win.webContents.on('will-navigate', (event, url) => {
    if (url.startsWith('file://')) return;
    event.preventDefault();
    if (/^https?:\/\/(localhost|127\.0\.0\.1)(:|\/|$)/i.test(url)) return; // backend: non e' un link
    openExternalSafe(url);
  });
}

// ── Menu contesto copia/taglia/incolla per tutti i campi di testo ──
// Si applica a ogni finestra (presente e futura). Dove un HTML ha già un
// contextmenu custom con preventDefault (masker, allegati), quello vince.
app.on('web-contents-created', (_e, contents) => {
  contents.on('context-menu', (event, params) => {
    const { isEditable, selectionText, editFlags } = params;
    const hasSelection = !!selectionText && selectionText.trim().length > 0;

    // Mostra il menu nativo solo dove ha senso: campo editabile o testo selezionato
    const template = textMenu.template({
      editable: isEditable, hasSelection,
      canCut: editFlags.canCut, canCopy: editFlags.canCopy, canPaste: editFlags.canPaste,
    }, mt);

    if (template.length) {
      const menu = Menu.buildFromTemplate(template);
      menu.popup({ window: BrowserWindow.fromWebContents(contents) });
    }
  });
});

// A page with entries of its own for a text (the mask entries of a mail
// being written) asks for the same menu with those after Cut, Copy and
// Paste. Before, its own menu took the right click and there was no Paste.
// Answers the id of the page entry that was chosen, or null.
ipcMain.handle('text-context-menu', (event, data) => new Promise((resolve) => {
  const d = data || {};
  const template = textMenu.template({
    editable: true, hasSelection: !!d.hasSelection,
    canCut: !!d.hasSelection, canCopy: !!d.hasSelection, canPaste: true,
    extras: d.extras,
  }, mt, (id) => resolve(id));
  const win = BrowserWindow.fromWebContents(event.sender);
  if (!win || !template.length) { resolve(null); return; }
  // the menu closes before a click is delivered: wait a moment for it
  Menu.buildFromTemplate(template).popup({ window: win, callback: () => setTimeout(() => resolve(null), 150) });
}));

// ── FOLLOWUP DB ───────────────────────────────────────────────────────────────
const FOLLOWUP_DB_PATH = path.join(appPaths.dataRoot(), 'mail', 'followups.db');

function getFollowupDb() {
  const dir = path.dirname(FOLLOWUP_DB_PATH);
  if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
  const db = new Database(FOLLOWUP_DB_PATH);
  db.exec(`
    CREATE TABLE IF NOT EXISTS followups (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      message_id TEXT,
      account_id INTEGER,
      subject TEXT,
      to_addr TEXT,
      deadline INTEGER,
      done INTEGER DEFAULT 0,
      created INTEGER DEFAULT (strftime('%s','now'))
    )
  `);
  return db;
}

// ── HTTP helper ───────────────────────────────────────────────────────────────
function apiGet(urlPath) {
  return new Promise((resolve, reject) => {
    const req = http.get(`${API}${urlPath}`, { timeout: 8000, headers: { 'X-ADE-Token': API_TOKEN } }, (res) => {
      let data = '';
      res.on('data', d => data += d);
      res.on('end', () => {
        try { resolve(JSON.parse(data)); }
        catch(e) { reject(e); }
      });
    });
    req.on('error', reject);
    req.on('timeout', () => { req.destroy(); reject(new Error('timeout')); });
  });
}

function apiPost(urlPath, body) {
  return new Promise((resolve, reject) => {
    const payload = Buffer.from(JSON.stringify(body || {}), 'utf-8');
    const req = http.request(`${API}${urlPath}`, {
      method: 'POST', timeout: 8000,
      headers: { 'X-ADE-Token': API_TOKEN, 'Content-Type': 'application/json', 'Content-Length': payload.length },
    }, (res) => {
      let data = '';
      res.on('data', d => data += d);
      res.on('end', () => {
        if (res.statusCode < 200 || res.statusCode >= 300) { reject(new Error(`HTTP ${res.statusCode}`)); return; }
        try { resolve(JSON.parse(data)); }
        catch(e) { reject(e); }
      });
    });
    req.on('error', reject);
    req.on('timeout', () => { req.destroy(); reject(new Error('timeout')); });
    req.end(payload);
  });
}

// A follow-up goes on today's board as a card due at its time, when the
// backend takes it (the user uses the board and left that on). False: it
// stays here, in followups.db, as before the board existed.
async function followupToBoard(item) {
  try {
    const r = await apiPost('/tasks/followup', item);
    return !!(r && r.on_board);
  } catch (e) { return false; }
}

// ── NOTIFICHE NUOVA MAIL ──────────────────────────────────────────────────────
async function checkNewMail() {
  try {
    const accounts = await apiGet('/accounts');
    if (!Array.isArray(accounts)) return;
    // Accounts the watcher announces: the console stays quiet for those
    // (new_mail_cover.js).
    let covered = new Set();
    try { covered = newMailCover.coveredByWatcher(await apiGet('/watch/new-mail')); } catch (_) { /* announce all */ }
    for (const acc of accounts) {
      const aid = acc.id;
      try {
        const data = await apiGet(`/mail/unread_count?account_id=${aid}`);
        // An answer with no count (mail server down) is not "zero unread".
        const { count, fresh: newCount } = unreadWatch.step(lastUnreadCounts[aid], data);

        if (newCount > 0) {
          if (!covered.has(Number(aid))) showMailNotification(acc.name || acc.email || `Account ${aid}`, newCount);
          try {
            const mails = await apiGet(`/mail?top=${newCount + 5}&skip=0&account_id=${aid}`);
            const newMails = Array.isArray(mails) ? mails.filter(m => !m.isRead) : [];
            for (const mail of newMails.slice(0, newCount)) {
              mainWindow?.webContents.send('new-mail', {
                id: mail.id || mail.uid,
                subject: mail.subject || '',
                sender: mail.from?.emailAddress?.address || '',
                senderName: mail.from?.emailAddress?.name || '',
                folder: 'INBOX',
                account_id: aid,
              });
            }
          } catch(e) {}
        }
        lastUnreadCounts[aid] = count;
      } catch(e) {}
    }
  } catch(e) {}
}

function showMailNotification(accountName, count) {
  if (!Notification.isSupported()) return;
  const notif = new Notification({
    title: `GigaMail — ${accountName}`,
    body: mt(count === 1 ? 'new_mail_one' : 'new_mail_many', { count }),
    silent: false,
  });
  notif.on('click', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });
  notif.show();
}

// ── NOTIFICHE FOLLOW-UP ───────────────────────────────────────────────────────
async function checkFollowups() {
  try {
    const db = getFollowupDb();
    const now = Math.floor(Date.now() / 1000);
    const open = db.prepare('SELECT * FROM followups WHERE done=0 ORDER BY deadline ASC').all();
    // The ones saved before the board took them move there, once: from
    // then on the board reminds of them, and they can be closed.
    const moved = [];
    for (const item of open) {
      if (!(await followupToBoard({ subject: item.subject || '', to_addr: item.to_addr || '', deadline: item.deadline }))) break;
      moved.push(item.id);
    }
    const done = db.prepare('UPDATE followups SET done=1 WHERE id=?');
    moved.forEach((id) => done.run(id));
    db.close();
    const due = open.filter((item) => !moved.includes(item.id) && item.deadline <= now).slice(0, 5);
    for (const item of due) {
      if (!Notification.isSupported()) continue;
      const notif = new Notification({
        title: mt('followup_title'),
        body: `${item.subject || mt('no_subject')} → ${item.to_addr || ''}`,
        silent: false,
      });
      notif.on('click', () => {
        if (mainWindow) {
          if (mainWindow.isMinimized()) mainWindow.restore();
          mainWindow.focus();
        }
      });
      notif.show();
    }
  } catch(e) { console.error('[FOLLOWUP]', e.message); }
}

// ── TODAY'S BOARD ─────────────────────────────────────────────────────────────
// The backend decides what to say (core/tasks.reminder_tick) and sends the
// same text to Telegram when the user wants it; here it becomes a desktop
// notification, and the morning one opens its popup in the main window.
function showMainWindow() {
  if (!mainWindow || mainWindow.isDestroyed()) return false;
  if (mainWindow.isMinimized()) mainWindow.restore();
  mainWindow.show();
  mainWindow.focus();
  return true;
}

async function checkTasks() {
  let tick;
  try { tick = await apiGet('/tasks/tick'); } catch (e) { return; }
  if (!tick || !tick.kind) return;
  const tasks = Array.isArray(tick.tasks) ? tick.tasks : [];
  if (tick.kind === 'morning' && showMainWindow()) {
    mainWindow.webContents.send('tasks-brief', tick);
    return;
  }
  // The backend says "good morning" once a day: with no main window to
  // open (only a popup is left), the day's list still comes, as a
  // notification like the other reminders.
  if (!Notification.isSupported()) return;
  const title = tick.kind === 'morning' ? mt('tasks_morning_title')
    : tick.kind === 'due'
      ? mt('tasks_due_title', { time: (tasks[0] && tasks[0].due_time) || '' })
      : mt('tasks_reminder_title', { count: tick.open || tasks.length });
  const lines = tasks.map((t) => `• ${t.title}`);
  const toAnswer = tick.to_answer || (Array.isArray(tick.replies) ? tick.replies.length : 0);
  if (toAnswer) lines.push(mt('tasks_to_answer', { count: toAnswer }));
  const notif = new Notification({ title, body: lines.join('\n'), silent: false });
  notif.on('click', () => { if (showMainWindow()) mainWindow.webContents.send('show-tasks-view'); });
  notif.show();
}

// ── POLLING ───────────────────────────────────────────────────────────────────
function startPolling() {
  if (notifPoller) return;
  setTimeout(async () => {
    await checkNewMail();
    await checkFollowups();
    await checkTasks();
    await checkNotice();
    notifPoller = setInterval(async () => {
      await checkNewMail();
      await checkFollowups();
      await checkTasks();
      await checkNotice();
    }, 60 * 1000);
  }, 15000);
}

function stopPolling() {
  if (notifPoller) { clearInterval(notifPoller); notifPoller = null; }
}

// ── SERVER PYTHON ─────────────────────────────────────────────────────────────
function getResourcesPath() {
  if (app.isPackaged) return path.join(process.resourcesPath);
  return path.join(__dirname, '..');
}

// Where the backend's Python and sources come from. Inside an AppImage the
// resources sit in a mount that is gone once the app quits, while the
// backend and the agents' MCP configs outlive it: the copy under
// ~/.local/share/gigamail/runtime is used instead (linux_runtime.js): the
// interpreter through runtime/current, the path the agents' configs keep;
// the sources through the versioned folder, so this backend keeps its own
// version's code when a later update moves `current`.
function backendResources() {
  const res = getResourcesPath();
  if (!(app.isPackaged && process.platform === 'linux' && process.env.APPIMAGE)) return { python: res, src: res };
  try {
    return linuxRuntime.ensure({ resourcesPath: res, version: app.getVersion() });
  } catch (e) {
    // Disk full, home not writable: the app still opens, from the mount,
    // and the log says that the agents' connection will not survive it.
    console.error('[GIGAMAIL] runtime copy failed, backend runs from the AppImage mount:', e.message);
    return { python: res, src: res };
  }
}

// Come la vede Python (Path.resolve): link e giunzioni risolti, o un
// percorso uguale sembrerebbe diverso e il backend verrebbe rifatto a
// ogni avvio.
function realDir(dir) {
  try { return fs.realpathSync.native(dir); } catch (_) { return path.resolve(dir); }
}

// Which Python runs GigaMail's code, and where that code is.
function backendPython() {
  const backendRes = backendResources();
  // Packaged: python embedded in resources. Dev: venv del repo gigamail
  // (console/ sta accanto a src/ e .venv/). Il percorso cambia per
  // piattaforma: app_paths.js.
  const pythonPath = appPaths.pythonPath({
    packaged: app.isPackaged, resourcesPath: backendRes.python, devRoot: path.join(__dirname, '..'),
  });
  const srcDir = app.isPackaged
    ? path.join(backendRes.src, 'gigamail', 'src')
    : path.join(__dirname, '..', 'src');
  return { pythonPath, srcDir };
}

// The login start: `gigamail watch-ensure` starts the watcher when one is
// due (rules or archive active, not stopped by the user) and none runs,
// then this process quits. The watcher is its own detached process.
const LOGIN_START_LIMIT_MS = 120000;
function ensureWatcherAndQuit() {
  let done = false;
  const quit = (why) => {
    if (done) return;
    done = true;
    console.log(`[GIGAMAIL] login start: ${why}`);
    app.exit(0);
  };
  try {
    const { pythonPath, srcDir } = backendPython();
    if (!fs.existsSync(pythonPath)) { quit(`no Python at ${pythonPath}`); return; }
    const child = spawn(pythonPath, ['-s', '-X', 'utf8', '-m', 'gigamail.cli', 'watch-ensure'], {
      windowsHide: true,
      stdio: 'ignore',
      env: { ...process.env, PYTHONPATH: srcDir, PYTHONNOUSERSITE: '1' },
    });
    child.on('error', (e) => quit(`could not run Python: ${e.message}`));
    child.on('exit', (code) => quit(`watch-ensure ended with ${code}`));
    setTimeout(() => quit('watch-ensure did not end in time'), LOGIN_START_LIMIT_MS);
  } catch (e) {
    quit(e.message);
  }
}

// What the operating system starts at login: the installed app, or the
// AppImage file (process.execPath is inside its temporary mount).
function loginStartExe() {
  return (process.platform === 'linux' && process.env.APPIMAGE) || process.execPath;
}

// What login_start.js needs to know about this install.
function loginStartTarget() {
  return { platform: process.platform, app, fs, home: app.getPath('home'), env: process.env, exe: loginStartExe() };
}
const loginStartSupported = () => app.isPackaged && ['win32', 'darwin', 'linux'].includes(process.platform);

// At every start: the login start as the saved choice says, without
// undoing what the user did in the system's own settings (login_start.js,
// sync). Only for an installed app: from the sources there is nothing
// lasting to start.
function syncLoginStart() {
  if (!loginStartSupported()) return;
  // Never in the way of the console opening: a data folder that cannot
  // be written, a registry that cannot be read.
  try {
    const dataRoot = appPaths.dataRoot();
    const before = loginStart.readSettings(fs, dataRoot);
    const { settings, applied } = loginStart.sync(loginStartTarget(), before);
    if (applied && !applied.ok) console.error(`[GIGAMAIL] login start not set: ${applied.error}`);
    if (settings.registered !== before.registered) loginStart.writeSettings(fs, dataRoot, settings);
  } catch (e) {
    console.error(`[GIGAMAIL] login start not synced: ${e.message}`);
  }
}

// The switch shows what the system has (state), not what was asked for.
function loginStartState() {
  const settings = loginStart.readSettings(fs, appPaths.dataRoot());
  if (!loginStartSupported()) return { ...settings, supported: false, state: 'unknown', active: false };
  const state = loginStart.status(loginStartTarget());
  return { ...settings, supported: true, state, active: state === 'on' };
}

ipcMain.handle('login-start-get', () => loginStartState());
ipcMain.handle('login-start-set', (_event, change) => {
  const dataRoot = appPaths.dataRoot();
  const now = loginStart.readSettings(fs, dataRoot);
  let next = { ...now, noticed: change?.noticed === true ? true : now.noticed };
  let error;
  if (typeof change?.enabled === 'boolean' && loginStartSupported()) {
    // The user's own switch: written to the system now, and kept as the
    // choice only if the system took it.
    const applied = loginStart.apply({ ...loginStartTarget(), enabled: change.enabled });
    if (applied.ok) next = { ...next, enabled: change.enabled, registered: true };
    else error = applied.error;
  }
  try {
    loginStart.writeSettings(fs, dataRoot, next);
  } catch (e) {
    // The system has the entry (or not) as asked; only the note of the
    // choice could not be kept. Say so, the switch still shows the truth.
    error = error || e.message;
  }
  return { ...loginStartState(), error };
});

function startPythonServer() {
  const { pythonPath, srcDir } = backendPython();

  // Riusa un backend sulla porta SOLO se e' davvero il nostro: 200 +
  // service "gigamail-console". Qualunque altra cosa in ascolto (una
  // vecchia "ADE Mail" installata, un altro servizio) ha gia' fatto
  // parlare la finestra nuova con un backend vecchio, in silenzio.
  const startBackend = () => {
    console.log('[GIGAMAIL] Avvio backend console...');
    // Da sorgente serve il venv del repo: senza, spawn falliva con un
    // "Uncaught Exception" del main process che non diceva cosa fare.
    if (!app.isPackaged && !fs.existsSync(pythonPath)) {
      const root = path.join(__dirname, '..');
      const pip = process.platform === 'win32' ? '.venv\\Scripts\\pip' : '.venv/bin/pip';
      dialog.showErrorBox('GigaMail: Python environment missing',
        `Running from the sources needs the repo virtualenv, not found at:\n${pythonPath}\n\n`
        + `Create it once, from ${root}:\n\n`
        + `  python -m venv .venv\n  ${pip} install -e ".[console,all]"\n\nthen run npm start again.`);
      return;
    }
    // On Linux the backend first closes every descriptor it inherited
    // beyond stdio. Chromium leaves some open across exec (app.asar,
    // icudtl.dat, the .pak files, the DevTools socket): inside an AppImage
    // they kept the temporary mount busy after the app quit, and the socket
    // kept the next start's debugging port taken. The backend needs none
    // of them. close_range makes it one system call.
    const entry = process.platform === 'linux'
      ? 'import os; os.closerange(3, os.sysconf("SC_OPEN_MAX")); from gigamail.http_api import main; main()'
      : 'from gigamail.http_api import main; main()';
    serverProcess = spawn(pythonPath, [
      '-s',   // mai il site-packages utente: solo cio' che l'installer porta
      '-X', 'utf8', '-c', entry,
    ], {
      windowsHide: true,
      detached: true,   // not tied to this process: it ends when asked (backend_stop.js)
      env: {
        ...process.env,
        PYTHONPATH: srcDir,
        PYTHONNOUSERSITE: '1',
        ADE_CONSOLE_TOKEN: API_TOKEN,
        ADE_CONSOLE_PORT: String(API_PORT),
        ADE_CONSOLE_HUMAN_STDIN: '1',   // the click secret comes on stdin, below
        // ...and here too: on Windows the venv's python.exe is a launcher that
        // starts the real interpreter, and the stdin line did not always reach
        // it (Approve kept asking Windows Hello). The backend deletes this
        // variable as soon as it reads it, before it starts any agent.
        ADE_CONSOLE_HUMAN: HUMAN_SECRET,
      },
    });
    try { serverProcess.stdin.end(HUMAN_SECRET + String.fromCharCode(10)); }
    catch (e) { console.error('[GIGAMAIL] click secret not passed: every send will ask Windows Hello', e.message); }
    serverProcess.stdout?.on('data', (d) => console.log('[SERVER]', d.toString().trim()));
    serverProcess.stderr?.on('data', (d) => console.error('[SERVER ERR]', d.toString().trim()));
    serverProcess.on('exit', (code) => console.log('[SERVER] exit', code));
    serverProcess.on('error', (e) => console.error('[SERVER] not started:', e.message));
    serverProcess.unref(); // non tenere vivo Electron per via del figlio
  };

  // Resolves once it is decided which backend the window will talk to: the
  // one found (current), or a new one being started. The caller waits for
  // /health only after this, or it would see the old backend answer and
  // open the window on a process about to be replaced.
  return new Promise((resolve) => {
    const start = () => { startBackend(); resolve(); };
    const req = http.get(`${API}/health`, { headers: { 'X-ADE-Token': API_TOKEN } }, (res) => {
      let body = '';
      res.on('data', (d) => { body += d; });
      res.on('end', async () => {
        let health = null;
        try { health = JSON.parse(body); } catch (_) { /* non JSON: non e' il nostro */ }
        const ours = res.statusCode === 200 && health && health.service === 'gigamail-console';
        if (!ours) {
          console.error(`[GIGAMAIL] Sulla porta ${API_PORT} risponde qualcosa che NON e' `
            + `GigaMail (HTTP ${res.statusCode}). Chiudi quel programma (es. una `
            + `vecchia "ADE Mail") e riavvia: non mi aggancio a un backend sconosciuto.`);
          // Proviamo comunque a partire: se la porta e' davvero occupata il bind
          // fallisce e lo vedrai nei log, invece di una UI che parla con un altro.
          start();
          return;
        }
        const why = restartReason(health, app.getVersion(), realDir(srcDir))
          || (await backendKnowsClicks() ? '' : "it does not know this console's click secret");
        if (!why) {
          console.log(`[GIGAMAIL] Backend console gia' attivo su porta ${API_PORT}`);
          startTimer.setBackend('reused');
          resolve();
          return;
        }
        // An outdated backend left running by a previous start (an update,
        // new code): replace it, once. If it cannot be stopped the console
        // keeps the one that answers rather than not opening at all.
        console.log(`[GIGAMAIL] Backend on port ${API_PORT} is outdated (${why}): replacing it`);
        if (await stopBackend(health.pid)) { startTimer.setBackend('replaced'); start(); }
        else {
          console.error('[GIGAMAIL] Outdated backend not stopped: using it as it is');
          startTimer.setBackend('reused');
          resolve();
        }
      });
    });
    req.on('error', async (err) => {
      if (!portHeld(err)) { start(); return; }
      // A backend left running by an earlier start that holds the port and
      // no longer answers (one hung after a day open). Starting a new one
      // next to it failed to bind, and the window stayed on the hung one,
      // with no mail loading. Stop it if it is ours, then start fresh.
      const pid = backendPid();
      if (pid && isConsoleBackend(commandLineOf(pid))) {
        console.error(`[GIGAMAIL] Backend on port ${API_PORT} (pid ${pid}) does not answer: replacing it`);
        if (await stopBackend(pid)) startTimer.setBackend('replaced');
        else console.error('[GIGAMAIL] Hung backend not stopped');
      } else if (pid) {
        console.error(`[GIGAMAIL] Port ${API_PORT} held by pid ${pid}, not a GigaMail backend: left alone`);
      }
      start();
    });
    req.setTimeout(5000, () => req.destroy(new Error('timeout')));
    req.end();
  });
}

/** Whether the backend on the port knows this launch's click secret. A
 *  backend left running by an earlier launch does not: kept, it would ask
 *  Windows Hello for every send. Any doubt (old backend, no answer) is no. */
function backendKnowsClicks() {
  return new Promise((resolve) => {
    const req = http.get(`${API}/console/human`,
      { timeout: 5000, headers: { 'X-ADE-Token': API_TOKEN, 'X-ADE-Human': HUMAN_SECRET } }, (res) => {
        let body = '';
        res.on('data', (d) => { body += d; });
        res.on('end', () => { try { resolve(res.statusCode === 200 && JSON.parse(body).known === true); } catch (_) { resolve(false); } });
      });
    req.on('error', () => resolve(false));
    req.on('timeout', () => { req.destroy(); resolve(false); });
  });
}

/** PID of the process listening on the backend port; 0 if not found. */
function backendPid() {
  try {
    if (process.platform === 'win32') {
      return pidFromNetstat(execFileSync('netstat', ['-ano', '-p', 'TCP'],
        { encoding: 'utf-8', windowsHide: true }), API_PORT);
    }
    return pidFromLsof(execFileSync('lsof', ['-nP', `-iTCP:${API_PORT}`, '-sTCP:LISTEN', '-t'],
      { encoding: 'utf-8' }));
  } catch (_) { return 0; }
}

/** Command line of a process, '' if it cannot be read. */
function commandLineOf(pid) {
  try {
    if (process.platform === 'win32') {
      return execFileSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command',
        `(Get-CimInstance Win32_Process -Filter "ProcessId=${parseInt(pid, 10)}").CommandLine`],
      { encoding: 'utf-8', windowsHide: true, timeout: 10000 });
    }
    return execFileSync('ps', ['-o', 'args=', '-p', String(parseInt(pid, 10))], { encoding: 'utf-8' });
  } catch (_) { return ''; }
}

/** Stop the backend that answered /health as ours, and wait for the port
 *  to go quiet. `pid` comes from /health; older backends do not send it and
 *  are found by port. Resolves false if it is still answering. */
async function stopBackend(pid) {
  const target = parseInt(pid, 10) || backendPid();
  if (!target) return false;
  try { process.kill(target); } catch (_) { /* already gone, or not ours to kill */ }
  if (process.platform === 'win32') {
    // and its children: the venv's python.exe launcher starts the real one
    try { execFileSync('taskkill', ['/PID', String(target), '/T', '/F'], { windowsHide: true, stdio: 'ignore' }); } catch (_) { /* gone */ }
  }
  for (let i = 0; i < 25; i++) {
    // Only a refused connection means the port is free. A slow answer (a
    // timeout) is a backend still alive: counting it as stopped started the
    // new backend on a busy port, and the window stayed on the old one.
    const alive = await new Promise((resolve) => {
      const req = http.get(`${API}/health`, { timeout: 1500, headers: { 'X-ADE-Token': API_TOKEN } },
        (res) => { res.resume(); resolve(true); });
      req.on('error', (e) => resolve(e && e.code !== 'ECONNREFUSED'));
      req.on('timeout', () => { req.destroy(new Error('timeout')); });
    });
    if (!alive) return true;
    await new Promise((r) => setTimeout(r, 200));
  }
  return false;
}

// ── WINDOW ────────────────────────────────────────────────────────────────────
function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 820,
    frame: false,
    backgroundColor: '#E8EEF4',
    title: 'GigaMail',
    webPreferences: {
      additionalArguments: [`--gigamail-api=${API}`],  // ADE_CONSOLE_PORT fino ai renderer
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  mainWindow.loadFile(path.join(__dirname, 'index_v2.html'));

  hardenWindow(mainWindow);

  // Only where the app is signed (app_paths.autoUpdateSupported):
  // electron-updater refuses an unsigned app on macOS.
  if (app.isPackaged && appPaths.autoUpdateSupported()) {
    // A Release without this platform's manifest (latest-linux.yml before the
    // first release with Linux packages) rejects: logged, not left unhandled.
    setTimeout(() => autoUpdater.checkForUpdatesAndNotify()
      .catch((e) => console.error('[UPDATER]', e && e.message)), 3000);
  }
}

// Attende che il backend risponda a /health prima di aprire la finestra:
// il processo Python impiega qualche secondo a partire e la UI non fa retry
// sul primo caricamento account.
function waitForBackend(maxMs = 20000) {
  // One question: 200 on /health is a yes, anything else a no. How often
  // it is asked, and why the questions overlap: backend_wait.js.
  const probe = () => new Promise((resolve) => {
    const req = http.get(`${API}/health`, { timeout: 1000, headers: { 'X-ADE-Token': API_TOKEN } }, (res) => {
      res.resume();
      resolve(res.statusCode === 200);
    });
    req.on('error', () => resolve(false));
    req.on('timeout', () => { req.destroy(); resolve(false); });
  });
  return backendWait.waitForBackend(probe, { maxMs });
}

// Icona da sorgente: l'app installata la prende dall'exe / dal bundle, ma
// con `npm start` Windows e macOS mostravano quella di Electron.
const DEV_ICON = app.isPackaged ? null : path.join(__dirname, '..', 'docs', 'brand',
  process.platform === 'win32' ? 'gigamail.ico' : 'gigamail-logo-256.png');
if (DEV_ICON) {
  app.on('browser-window-created', (_e, win) => { try { win.setIcon(DEV_ICON); } catch {} });
}

// ── APP ───────────────────────────────────────────────────────────────────────
// ── gigamail:// links: toast buttons, the CLI's forward, the agent's links ──
// One instance: a second launch (Windows opens the protocol handler as a
// new process) hands its argv to this one and exits. The CLI, registered
// on the scheme in HKLM for the toasts, forwards the URL to the bridge
// below when the console runs, and starts it with --open-url when not.
const OpenUrl = require('./open_url');
const backendStop = require('./backend_stop');
let pendingUrl = OpenUrl.fromArgv(process.argv);
const BRIDGE_TOKEN = crypto.randomBytes(24).toString('hex');
let bridgeServer = null;

if (LOGIN_START) {
  // No lock and no handlers: an open console must not be brought forward
  // by this, and this must not answer for it.
} else if (!app.requestSingleInstanceLock()) {
  app.quit();
} else if (!SANDBOX_OFF) {
  app.on('second-instance', (_event, argv) => {
    const url = OpenUrl.fromArgv(argv);
    if (url) handleOpenUrl(url);
    // A plain launch while only a request's window is open opens the console.
    else if (consoleReady) ensureMainWindow(() => { if (mainWindow.isMinimized()) mainWindow.restore(); mainWindow.focus(); });
    else if (splashWindow && !splashWindow.isDestroyed()) splashWindow.focus();   // still starting
  });
  app.on('open-url', (event, url) => { event.preventDefault(); handleOpenUrl(url); });
  try {
    if (app.isPackaged) app.setAsDefaultProtocolClient('gigamail');
    else app.setAsDefaultProtocolClient('gigamail', process.execPath, [path.resolve(process.argv[1] || '.')]);
  } catch (_) { /* best effort: HKLM, written by desktop-setup, is what the toasts read */ }
}

// A console started by an Approve, Read, Edit or Reply button opens only
// that window: no main window, no update check, no mail polling, and it
// quits when the window is closed. Someone using GigaMail from Claude or
// Codex with the console closed pressed a toast button and got the whole
// console each time.
let consoleReady = false;   // backend reached and bridge up
const mainAlive = () => !!mainWindow && !mainWindow.isDestroyed();

// A small window shown while the backend starts. The console waits for the
// backend before opening (up to 20 s, longer than that on a first start
// after an install), and in the meantime there was nothing on screen: no
// window, not even a taskbar button. It comes after a short delay, so a
// backend already running opens the console with no flash of it.
//
// The first start after an install or an update shows it at once, larger,
// with what is new or what GigaMail does (start_notes.js). It then stays
// until its button is pressed.
let splashWindow = null;
let splashNotes = '';   // 'update', 'welcome' or '' (the plain one)
const SPLASH_DELAY_MS = 400;
const splashAlive = () => !!splashWindow && !splashWindow.isDestroyed();
let tellNotesReady;
const notesReady = new Promise((resolve) => { tellNotesReady = resolve; });

function splashLang() {
  const l = String(app.getLocale() || '').slice(0, 2).toLowerCase();
  return ['it', 'zh'].includes(l) ? l : 'en';
}

function showSplash() {
  if (consoleReady || (splashWindow && !splashWindow.isDestroyed())) return;
  splashWindow = new BrowserWindow({
    ...(splashNotes ? { width: 720, height: 470 } : { width: 360, height: 220 }), center: true, frame: false, resizable: false,
    maximizable: false, fullscreenable: false, backgroundColor: '#EBF2FA',
    title: 'GigaMail', show: false,
    webPreferences: {
      contextIsolation: true, nodeIntegration: false, sandbox: true,
      ...(splashNotes ? { preload: path.join(__dirname, 'preload_splash.js') } : {}),
    },
  });
  hardenWindow(splashWindow);
  // once its script has written the texts, not at the first paint
  splashWindow.webContents.once('did-finish-load', () => {
    if (!splashAlive()) return;
    splashWindow.show();
    if (splashNotes) startNotes.markSeen(appPaths.dataRoot(), app.getVersion());
  });
  const query = { lang: splashLang() };
  if (splashNotes) {
    Object.assign(query, { notes: splashNotes, v: app.getVersion(), os: process.platform });
    // Notes that cannot be drawn never keep the console closed.
    const giveUp = () => { splashNotes = ''; if (consoleReady) openFromNotes(); };
    splashWindow.webContents.once('did-fail-load', giveUp);
    splashWindow.webContents.once('render-process-gone', giveUp);
  }
  splashWindow.loadFile(path.join(__dirname, 'splash.html'), { query });
}

// The time spent reading is in startup.log as its own mark, so it is not
// taken for a slow start.
function openFromNotes() {
  if (mainAlive()) return;
  startTimer.mark('notes_closed');
  ensureMainWindow();
  timeFirstMainWindow();
}
const fromSplash = (event) => splashAlive() && event.sender === splashWindow.webContents;
ipcMain.handle('start-notes-ready', (event) => (fromSplash(event) ? notesReady : false));
ipcMain.on('start-notes-open', (event) => { if (fromSplash(event) && consoleReady) openFromNotes(); });
// "Write to us": GigaMail's own new mail, once the backend can send it. The
// notes stay open behind it.
let writeWindow = null;
ipcMain.on('start-notes-write', async (event) => {
  if (!fromSplash(event)) return;
  await notesReady;
  if (writeWindow && !writeWindow.isDestroyed()) { writeWindow.focus(); return; }
  writeWindow = openNewMailWindow({ to: whatsNew.CONTACT, subject: `GigaMail ${app.getVersion()}` });
});

function closeSplash() {
  const w = splashWindow;
  splashWindow = null;
  if (w && !w.isDestroyed()) w.destroy();
}

function ensureMainWindow(then) {
  if (mainAlive()) { then?.(); return; }
  createWindow();
  // the console is on screen: the splash goes (the main window first, or
  // closing the splash would leave no window and quit the app)
  mainWindow.once('ready-to-show', closeSplash);
  mainWindow.webContents.once('did-finish-load', closeSplash);
  mainWindow.webContents.once('did-fail-load', closeSplash);
  startPolling();
  if (then) mainWindow.webContents.once('did-finish-load', () => setTimeout(then, 300));
}

/** The main window this start opens: its marks, then the line in
 *  startup.log. Written once the window has painted and its page has
 *  loaded, or after five seconds with the marks there are. A start that
 *  opens only a request's window writes nothing. */
let startupTimed = false;
function timeFirstMainWindow() {
  if (startupTimed || !mainAlive()) return;
  startupTimed = true;
  startTimer.mark('window_created');
  let written = false;
  const write = () => {
    if (written) return;
    written = true;
    const line = startupTiming.formatLine({
      at: Date.now(), version: app.getVersion(), platform: process.platform,
      backend: startTimer.backend, marks: startTimer.marks,
    });
    console.log(`[GIGAMAIL] startup: ${line}`);
    startupTiming.append(startupTiming.logFile(appPaths.dataRoot()), line);
  };
  const has = (name) => startTimer.marks.some((m) => m.name === name);
  const step = (name) => () => {
    startTimer.mark(name);
    if (has('window_painted') && has('page_loaded')) write();
  };
  mainWindow.once('ready-to-show', step('window_painted'));
  mainWindow.webContents.once('did-finish-load', step('page_loaded'));
  setTimeout(write, 5000).unref?.();
}

function handleOpenUrl(url) {
  const req = OpenUrl.parse(url);
  if (!req) return;
  if (!consoleReady) { pendingUrl = url; return; }   // handled once the backend answers
  if (!mainAlive() && OpenUrl.needsMainWindow(req)) { ensureMainWindow(() => handleOpenUrl(url)); return; }
  if (req.kind === 'approval') openApprovalWindow(req.id, req.action);
  else if (req.kind === 'pending') showPendingInMain();
  else if (req.kind === 'board') { if (showMainWindow()) mainWindow.webContents.send('show-tasks-view'); }
  else if (req.kind === 'reply') openReplyAlertWindow(req.key);
  else if (req.kind === 'notice') openNoticeWindow(req.id);
  else if (req.kind === 'mail') {
    mainWindow.webContents.send('open-mail', { id: req.id, folder: req.folder || null, account_id: req.account_id || null });
    if (mainWindow.isMinimized()) mainWindow.restore();
    mainWindow.focus();
  }
}

// Where the CLI reaches this console: console.json next to the backend's
// data, with the bridge's port and token and how to start the app.
function startBridge() {
  bridgeServer = http.createServer((req, res) => {
    if (req.method !== 'POST' || req.url !== '/open-url' || req.headers['x-gigamail-bridge'] !== BRIDGE_TOKEN) {
      res.writeHead(404); res.end(); return;
    }
    let body = '';
    req.on('data', (c) => { body += c; if (body.length > 4096) req.destroy(); });
    req.on('end', () => {
      let url = '';
      try { url = String(JSON.parse(body).url || ''); } catch (_) { url = ''; }
      if (!OpenUrl.parse(url)) { res.writeHead(400); res.end(); return; }
      handleOpenUrl(url);
      res.writeHead(204); res.end();
    });
  });
  bridgeServer.listen(0, '127.0.0.1', () => {
    const info = {
      port: bridgeServer.address().port, token: BRIDGE_TOKEN, pid: process.pid,
      exe: appPaths.launcherPath(), args: app.isPackaged ? [] : [path.resolve(process.argv[1] || '.')],
    };
    try { fs.writeFileSync(path.join(appPaths.dataRoot(), 'console.json'), JSON.stringify(info), { mode: 0o600 }); }
    catch (e) { console.error('[GIGAMAIL] console.json not written: toast buttons fall back to the terminal', e.message); }
  });
}

function popupWindow(width, height, preload, file, title) {
  // Centred on the main window; on the screen when there is none.
  const main = mainAlive() ? mainWindow.getBounds() : null;
  const win = new BrowserWindow({
    ...(main ? {
      x: main.x + Math.floor((main.width - width) / 2),
      y: main.y + Math.floor((main.height - height) / 2),
    } : { center: true }),
    width, height, minWidth: 420, minHeight: 360,
    frame: false, transparent: false, backgroundColor: '#EBF2FA', resizable: true,
    title, parent: childParent(), show: false,
    webPreferences: {
      additionalArguments: [`--gigamail-api=${API}`],
      preload: path.join(__dirname, preload),
      contextIsolation: true, nodeIntegration: false,
    },
  });
  win.loadFile(path.join(__dirname, file));
  hardenWindow(win);
  win.once('ready-to-show', () => { win.show(); win.focus(); });
  return win;
}

const approvalWindows = new Map();   // request_id -> window: one per request
function openApprovalWindow(requestId, action) {
  const open = approvalWindows.get(requestId);
  if (open && !open.isDestroyed()) {
    open.webContents.send('load-approval', { request_id: requestId, action });
    open.focus();
    return;
  }
  const win = popupWindow(620, 640, 'preload_approval.js', 'approval_window.html', mt('title_approval'));
  approvalWindows.set(requestId, win);
  win.on('closed', () => { if (approvalWindows.get(requestId) === win) approvalWindows.delete(requestId); });
  win.webContents.once('did-finish-load', () => win.webContents.send('load-approval', { request_id: requestId, action }));
}

function openReplyAlertWindow(key) {
  const win = popupWindow(560, 520, 'preload_reply_alert.js', 'reply_alert_window.html', mt('title_reply'));
  win.webContents.once('did-finish-load', () => win.webContents.send('load-reply-alert', { key }));
}

// A message or a survey from GigaMail, which may answer the anonymous daily
// ping (core/telemetry.py): shown once, in a window the person can close
// without answering. One at a time, and once per run of the console.
let noticeWindow = null;
const noticesShown = new Set();
function openNoticeWindow(id) {
  if (noticeWindow && !noticeWindow.isDestroyed()) { noticeWindow.focus(); return; }
  noticesShown.add(id);
  const win = popupWindow(520, 560, 'preload_notice.js', 'notice_window.html', mt('title_notice'));
  noticeWindow = win;
  win.on('closed', () => { if (noticeWindow === win) noticeWindow = null; });
  win.webContents.once('did-finish-load', () => win.webContents.send('load-notice', { id }));
}

// With the console open no desktop notification is sent: the console looks
// for a waiting notice itself, with the other polls.
async function checkNotice() {
  try {
    const r = await apiGet('/notice');
    const id = r && r.notice && r.notice.id;
    if (id && OpenUrl.parse(`gigamail://notice/${id}`) && !noticesShown.has(id)) openNoticeWindow(id);
  } catch (_) { /* backend busy: next time */ }
}

ipcMain.on('approval-window-close', (event) => { BrowserWindow.fromWebContents(event.sender)?.close(); });
ipcMain.on('approval-window-minimize', (event) => { BrowserWindow.fromWebContents(event.sender)?.minimize(); });
function showPendingInMain() {
  if (!mainAlive()) { ensureMainWindow(showPendingInMain); return; }
  mainWindow.webContents.send('show-pending-view');
  if (mainWindow.isMinimized()) mainWindow.restore();
  mainWindow.show();
  mainWindow.focus();
}

ipcMain.on('approval-window-open-pending', showPendingInMain);
// The "waiting for you" list opens a request's own window (Edit, Save, the
// note for the agent), the same one the toast's buttons open.
ipcMain.on('open-approval-window', (_event, data) => {
  const id = data && data.request_id ? String(data.request_id) : '';
  if (id) openApprovalWindow(id, data.action === 'edit' ? 'edit' : 'show');
});

app.whenReady().then(async () => {
  if (SANDBOX_OFF) return;
  if (LOGIN_START) {
    if (process.platform === 'darwin' && app.dock) { try { app.dock.hide(); } catch {} }
    ensureWatcherAndQuit();
    return;
  }
  startTimer.mark('app_ready');
  syncLoginStart();
  if (DEV_ICON && process.platform === 'darwin' && app.dock) {
    try { app.dock.setIcon(path.join(__dirname, '..', 'docs', 'brand', 'gigamail-logo-1024.png')); } catch {}
  }
  const backendChosen = startPythonServer();
  // Started by a notification's Approve/Read/Edit/Reply, the request's own
  // window says that GigaMail is starting: no splash there.
  const opensOnlyARequest = !!pendingUrl && !OpenUrl.needsMainWindow(OpenUrl.parse(pendingUrl));
  // Opened to see a mail or a request, the notes wait for the next start.
  if (!pendingUrl) splashNotes = startNotes.forThisStart({ dataRoot: appPaths.dataRoot(), mailRoot: appPaths.mailRoot(), version: app.getVersion(), Database });
  if (splashNotes) showSplash();
  else if (!opensOnlyARequest) setTimeout(showSplash, SPLASH_DELAY_MS);

  // Whitelist esplicita: solo il microfono serve alle pagine (dettatura in
  // voice_mail.js). Le notifiche desktop partono dal main process e non
  // passano da qui; tutto il resto (geolocation, clipboard-read, ...) è negato.
  const ALLOWED_PERMISSIONS = new Set(['media', 'audioCapture']);
  session.defaultSession.setPermissionRequestHandler((webContents, permission, callback) => {
    callback(ALLOWED_PERMISSIONS.has(permission));
  });

  // Header token su OGNI richiesta delle finestre verso il backend console:
  // nessuna modifica necessaria alle fetch dei renderer.
  session.defaultSession.webRequest.onBeforeSendHeaders((details, callback) => {
    const u = details.url;
    if (u.startsWith(`http://127.0.0.1:${API_PORT}/`) || u.startsWith(`http://localhost:${API_PORT}/`)) {
      details.requestHeaders['X-ADE-Token'] = API_TOKEN;
      // only pages of the console itself (file://) carry the click secret
      const wc = details.webContents;
      if (wc && !wc.isDestroyed() && String(wc.getURL()).startsWith('file:')) {
        details.requestHeaders['X-ADE-Human'] = HUMAN_SECRET;
      }
    }
    callback({ requestHeaders: details.requestHeaders });
  });

  session.defaultSession.webRequest.onHeadersReceived((details, callback) => {
    // Solo per le risposte del backend locale: se un allegato HTML venisse
    // aperto come documento, script-src 'none' gli impedisce di eseguire
    // codice. Le finestre file:// hanno la loro meta-CSP nell'HTML e le
    // risorse remote (font, API) tengono i loro header: onHeadersReceived
    // intercetta anche file:// e una CSP aggiunta qui si sommerebbe in
    // intersezione con quella dei meta tag, bloccando gli script locali.
    const isBackend = details.url.startsWith(`http://127.0.0.1:${API_PORT}/`)
                   || details.url.startsWith(`http://localhost:${API_PORT}/`);
    if (!isBackend) { callback({}); return; }
    callback({
      responseHeaders: {
        ...details.responseHeaders,
        'Content-Security-Policy': [
          "default-src 'self'; script-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; object-src 'self'",
        ],
      },
    });
  });

  await backendChosen;
  startTimer.mark('backend_chosen');
  const backendReady = await waitForBackend();
  startTimer.mark('backend_ready');
  if (!backendReady) console.error('[GIGAMAIL] Backend non raggiungibile entro 20s — apro comunque la finestra');
  startBridge();
  consoleReady = true;
  tellNotesReady(backendReady);   // false: the button works, but nobody is told it is ready
  const url = pendingUrl; pendingUrl = '';
  if (url && !OpenUrl.needsMainWindow(OpenUrl.parse(url))) { handleOpenUrl(url); closeSplash(); }
  else if (!url && splashNotes && splashAlive()) { /* its button opens the console */ }
  else ensureMainWindow(url ? () => handleOpenUrl(url) : undefined);
  timeFirstMainWindow();   // no main window (a request's window only): nothing to time

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) ensureMainWindow();
  });
});

app.on('window-all-closed', () => {
  stopPolling();
  // The bridge goes; how to start the app stays, so a toast button pressed
  // while the console is closed (the CLI reads this file) can open it.
  try {
    bridgeServer?.close();
    const info = { exe: appPaths.launcherPath(), args: app.isPackaged ? [] : [path.resolve(process.argv[1] || '.')] };
    fs.writeFileSync(path.join(appPaths.dataRoot(), 'console.json'), JSON.stringify(info), { mode: 0o600 });
  } catch (_) { /* best effort */ }
  // The backend is asked to stop on the way out (before-quit, below).
  if (process.platform !== 'darwin') app.quit();
});

// Tranne quando sta per partire l'installer dell'aggiornamento: il backend
// tiene aperti python.exe e le sue DLL in resources/python, l'installer non
// li puo' sovrascrivere e lascia la cartella a meta' (la 0.6.1 ripartiva
// senza il modulo gigamail). Prima di passare la mano all'installer il
// backend va terminato, in modo sincrono: dopo before-quit non c'e' tempo.
let updateDownloaded = false;
function stopBackendSync() {
  const pid = backendPid();
  if (!pid) return;
  if (process.platform === 'win32') {
    try { execFileSync('taskkill', ['/PID', String(pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore' }); } catch (_) { /* gone */ }
  } else {
    try { process.kill(pid); } catch (_) { /* gone */ }
  }
}
// Windows, before an update is installed: the watcher too. One started at
// login is nobody's child, so ending the backend's process tree leaves it
// running from the python.exe the installer is about to replace. Named by
// the pid in its lock file and by its command line (watcher_lock.js). On
// macOS and Linux the files of a running process can be replaced, and the
// new version's backend replaces the old watcher when it starts.
function stopWatcherSync() {
  if (process.platform !== 'win32') return;
  try {
    const pid = watcherLock.watcherPid({
      fs, appRoot: appPaths.dataRoot(), commandLineOf, ownPid: process.pid });
    if (pid) execFileSync('taskkill', ['/PID', String(pid), '/T', '/F'], { windowsHide: true, stdio: 'ignore' });
  } catch (_) { /* gone, or not there */ }
}
// Any other quit: the backend is asked to finish and goes with the console
// (backend_stop.js). The quit waits for the answer, a second and a half at
// most, then goes on.
let backendStopAsked = false;
app.on('before-quit', (event) => {
  if (updateDownloaded) { stopWatcherSync(); stopBackendSync(); return; }
  if (!backendStop.shouldAsk({ consoleReady, updateDownloaded, asked: backendStopAsked })) return;
  backendStopAsked = true;
  event.preventDefault();
  backendStop.ask({ http, api: API, headers: { 'X-ADE-Token': API_TOKEN, 'X-ADE-Human': HUMAN_SECRET } })
    .then(() => app.quit());
});

ipcMain.on('mail-opened',  () => {});
ipcMain.on('window-close',    () => mainWindow?.close());
ipcMain.on('window-minimize', () => mainWindow?.minimize());
ipcMain.on('window-maximize', () => {
  if (mainWindow?.isMaximized()) mainWindow.unmaximize();
  else mainWindow?.maximize();
});

// ── FOLLOWUP IPC ──────────────────────────────────────────────────────────────
ipcMain.handle('followup-save', async (event, { message_id, account_id, subject, to_addr, hours }) => {
  try {
    if (await followupToBoard({ subject: subject || '', to_addr: to_addr || '', hours })) return { ok: true };
    const db = getFollowupDb();
    const deadline = Math.floor(Date.now() / 1000) + (hours * 3600);
    db.prepare(
      'INSERT INTO followups (message_id, account_id, subject, to_addr, deadline) VALUES (?,?,?,?,?)'
    ).run(message_id || '', account_id || 0, subject || '', to_addr || '', deadline);
    db.close();
    return { ok: true };
  } catch(e) { return { ok: false, error: e.message }; }
});

ipcMain.handle('followup-count', () => {
  try {
    const db = getFollowupDb();
    const now = Math.floor(Date.now() / 1000);
    const row = db.prepare('SELECT COUNT(*) as n FROM followups WHERE done=0 AND deadline <= ?').get(now);
    db.close();
    return { count: row?.n || 0 };
  } catch(e) { return { count: 0 }; }
});

ipcMain.handle('followup-done', (event, { id }) => {
  try {
    const db = getFollowupDb();
    db.prepare('UPDATE followups SET done=1 WHERE id=?').run(id);
    db.close();
    return { ok: true };
  } catch(e) { return { ok: false }; }
});

ipcMain.handle('followup-list-pending', () => {
  try {
    const db = getFollowupDb();
    const now = Math.floor(Date.now() / 1000);
    const rows = db.prepare('SELECT * FROM followups WHERE done=0 ORDER BY deadline ASC').all();
    db.close();
    return rows.map(r => ({ ...r, overdue: r.deadline <= now }));
  } catch(e) { return []; }
});

// ── COMPACT MODE ──────────────────────────────────────────────────────────────
let isCompact = false;
let savedBounds = null;
const COMPACT_WIDTH = 350;

// Documenti per le regole di risposta (0.2.1): file picker nativo, il
// renderer riceve solo i percorsi assoluti scelti dall'utente.
// `opts.any` (the agent bar: files to attach to a mail, plans and pictures
// included) lists every kind of file first.
ipcMain.handle('pick-files', async (_event, opts) => {
  const filters = [{ name: mt('files_documents'), extensions: ['pdf', 'docx', 'xlsx', 'txt', 'md', 'csv'] },
                   { name: mt('files_all'), extensions: ['*'] }];
  if (opts && opts.any) filters.reverse();
  const r = await dialog.showOpenDialog(mainWindow, {
    properties: ['openFile', 'multiSelections'],
    filters,
  });
  return r.canceled ? [] : r.filePaths;
});

ipcMain.handle('toggle-compact', () => {
  if (!mainWindow) return { compact: isCompact };
  if (!isCompact) {
    savedBounds = mainWindow.getBounds();
    mainWindow.setAlwaysOnTop(true);
    mainWindow.setBounds({ x: savedBounds.x, y: savedBounds.y, width: COMPACT_WIDTH, height: savedBounds.height }, true);
    isCompact = true;
  } else {
    mainWindow.setAlwaysOnTop(false);
    mainWindow.setBounds(savedBounds, true);
    isCompact = false;
  }
  return { compact: isCompact };
});


// ── FINESTRE MAIL FIGLIE ──────────────────────────────────────────────────────
const mailWindows = new Map(); // id -> BrowserWindow

// The main window tells which language it applied: notifications, menus and
// dialogs shown from here follow it.
ipcMain.on('set-lang', (_event, lang) => { setLang(lang); });

ipcMain.on('open-mail-window', (event, data) => {
  const key = `${data.account_id}:${data.id}`;

  if (mailWindows.has(key)) {
    const w = mailWindows.get(key);
    if (!w.isDestroyed()) { w.focus(); return; }
  }

  const win = new BrowserWindow({
    width: 680,
    height: 700,
    minWidth: 480,
    minHeight: 400,
    frame: false,
    transparent: true,
    backgroundColor: '#00000000',
    title: 'GigaMail',
    webPreferences: {
      additionalArguments: [`--gigamail-api=${API}`],  // ADE_CONSOLE_PORT fino ai renderer
      preload: path.join(__dirname, 'preload_mail.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  win.loadFile(path.join(__dirname, 'mail_window.html'));

  hardenWindow(win);

  win.webContents.once('did-finish-load', () => {
    win.webContents.send('load-mail', data);
  });

  win.on('closed', () => mailWindows.delete(key));
  mailWindows.set(key, win);
});

ipcMain.on('mail-window-close',    (event) => { BrowserWindow.fromWebContents(event.sender)?.close(); });
ipcMain.on('mail-window-dock-back', (event, data) => {
  mainWindow?.webContents.send('dock-mail-back', data);
  const win = BrowserWindow.fromWebContents(event.sender);
  setTimeout(() => win?.close(), 300);
});
ipcMain.on('mail-window-minimize', (event) => { BrowserWindow.fromWebContents(event.sender)?.minimize(); });
ipcMain.on('mail-window-maximize', (event) => {
  const w = BrowserWindow.fromWebContents(event.sender);
  if (w?.isMaximized()) w.unmaximize(); else w?.maximize();
});
ipcMain.on('mail-window-open-reply', (event, data) => {
  const senderWin = BrowserWindow.fromWebContents(event.sender);
  const bounds = senderWin?.getBounds() || { x:200, y:100, width:680, height:700 };

  const win = new BrowserWindow({
    x: bounds.x + bounds.width + 10,
    y: bounds.y,
    width: bounds.width,
    height: bounds.height,
    minWidth: 420,
    minHeight: 400,
    frame: false,
    transparent: true,
    backgroundColor: '#00000000',
    title: mt('title_reply'),
    parent: childParent(),   // resta sopra la principale: non finisce dietro
    webPreferences: {
      additionalArguments: [`--gigamail-api=${API}`],  // ADE_CONSOLE_PORT fino ai renderer
      preload: path.join(__dirname, 'preload_reply.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  win.loadFile(path.join(__dirname, 'reply_window.html'));
  hardenWindow(win);
  win.webContents.once('did-finish-load', () => {
    win.webContents.send('load-reply', data);
  });
});

ipcMain.on('reply-window-close',    (event) => { BrowserWindow.fromWebContents(event.sender)?.close(); });
ipcMain.on('reply-window-minimize', (event) => { BrowserWindow.fromWebContents(event.sender)?.minimize(); });
ipcMain.on('reply-window-maximize', (event) => {
  const w = BrowserWindow.fromWebContents(event.sender);
  if (w?.isMaximized()) w.unmaximize(); else w?.maximize();
});

// ── FINESTRA NUOVA MAIL ───────────────────────────────────────────────────────
function openNewMailWindow(data) {
  const main = mainWindow?.getBounds() || { x:100, y:100, width:1280, height:820 };
  const win = new BrowserWindow({
    x: main.x + Math.floor((main.width - 600) / 2),
    y: main.y + Math.floor((main.height - 700) / 2),
    width: 600, height: 700,
    minWidth: 480, minHeight: 500,
    frame: false, transparent: false, backgroundColor: '#EBF2FA',
    resizable: true,
    title: mt('title_new_mail'),
    parent: childParent(),
    webPreferences: {
      additionalArguments: [`--gigamail-api=${API}`],  // ADE_CONSOLE_PORT fino ai renderer
      preload: path.join(__dirname, 'preload_new_mail.js'),
      contextIsolation: true, nodeIntegration: false,
    },
  });
  win.loadFile(path.join(__dirname, 'new_mail_window.html'));
  hardenWindow(win);
  win.webContents.once('did-finish-load', () => {
    win.webContents.send('load-new-mail', data || {});
  });
  return win;
}
ipcMain.on('open-new-mail-window', (_event, data) => { openNewMailWindow(data); });
ipcMain.on('new-mail-window-close',    (event) => { BrowserWindow.fromWebContents(event.sender)?.close(); });
ipcMain.on('new-mail-window-minimize', (event) => { BrowserWindow.fromWebContents(event.sender)?.minimize(); });
ipcMain.on('new-mail-window-maximize', (event) => {
  const w = BrowserWindow.fromWebContents(event.sender);
  if (w?.isMaximized()) w.unmaximize(); else w?.maximize();
});

// ── FINESTRA RISPOSTA DALLA CONSOLE ──────────────────────────────────────────
ipcMain.on('open-reply-window', (event, data) => {
  const main = mainWindow?.getBounds() || { x:100, y:100, width:1280, height:820 };
  const win = new BrowserWindow({
    x: main.x + Math.floor((main.width - 600) / 2),
    y: main.y + Math.floor((main.height - 700) / 2),
    width: 600, height: 700,
    minWidth: 420, minHeight: 400,
    frame: false, transparent: false, backgroundColor: '#EBF2FA',
    resizable: true,
    title: mt('title_reply'),
    parent: childParent(),   // resta sopra la principale: non finisce dietro
    webPreferences: {
      additionalArguments: [`--gigamail-api=${API}`],  // ADE_CONSOLE_PORT fino ai renderer
      preload: path.join(__dirname, 'preload_reply.js'),
      contextIsolation: true, nodeIntegration: false,
    },
  });
  win.loadFile(path.join(__dirname, 'reply_window.html'));
  hardenWindow(win);
  win.webContents.once('did-finish-load', () => {
    win.webContents.send('load-reply', data);
  });
});
ipcMain.handle('mail-window-open-external', (_event, url) => openExternalSafe(url));
ipcMain.handle('open-external', (_event, url) => openExternalSafe(url));

// ── Allegati mail: apri / salva con nome ──
const os = require('os');

ipcMain.handle('mail-attachment-open', async (_evt, { name, bytes }) => {
  try {
    const safe = (name || 'allegato').replace(/[\\/:*?"<>|]/g, '_');
    // Opening a program means running it: never from here, whichever
    // window asks. "Save as" stays (attachment_guard.js).
    if (isExecutableName(name) || isExecutableName(safe)) {
      return { ok: false, blocked: true, error: mt('attachment_exec_blocked') };
    }
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ade-att-'));
    const filePath = path.join(dir, safe);
    fs.writeFileSync(filePath, Buffer.from(bytes));
    const err = await shell.openPath(filePath);   // '' = ok
    return { ok: !err, error: err || null, path: filePath };
  } catch (e) {
    return { ok: false, error: String(e) };
  }
});

ipcMain.handle('mail-attachment-save-as', async (_evt, { name, bytes }) => {
  try {
    const safe = (name || 'allegato').replace(/[\\/:*?"<>|]/g, '_');
    const { canceled, filePath } = await dialog.showSaveDialog({ defaultPath: safe });
    if (canceled || !filePath) return { ok: false, canceled: true };
    fs.writeFileSync(filePath, Buffer.from(bytes));
    return { ok: true, path: filePath };
  } catch (e) {
    return { ok: false, error: String(e) };
  }
});

// ── PRINT button: the mail goes to the system print dialog ──
// The mail's own iframe cannot print (sandboxed, no scripts), so the page
// sends a document already sanitized (MailRender.printableHtml) and it is
// written into a hidden window. That window stays on about:blank: a file://
// page would get the click secret on its requests to the backend, and the
// mail's images may point there. No preload, sandboxed, and the document's
// own CSP (default-src 'none') forbids any script in it.
ipcMain.handle('print-mail', async (event, { html } = {}) => {
  const win = new BrowserWindow({
    show: false,
    parent: BrowserWindow.fromWebContents(event.sender) || undefined,
    webPreferences: { sandbox: true, contextIsolation: true, nodeIntegration: false },
  });
  hardenWindow(win);
  try {
    await win.loadURL('about:blank');
    // resolves when the images have arrived, or after 5 s whatever is missing
    await win.webContents.executeJavaScript(`new Promise((done) => {
      document.open(); document.write(${JSON.stringify(String(html || ''))}); document.close();
      if (document.readyState === 'complete') done();
      else { window.addEventListener('load', () => done()); setTimeout(done, 5000); }
    })`);
    return await new Promise((resolve) => {
      win.webContents.print({ printBackground: true }, (ok, reason) => {
        resolve(ok ? { ok: true } : { ok: false, canceled: reason === 'cancelled', error: reason || null });
      });
    });
  } catch (e) {
    return { ok: false, error: String(e) };
  } finally {
    if (!win.isDestroyed()) win.destroy();
  }
});

ipcMain.on('window-resize', (event, { w, h }) => {
  BrowserWindow.fromWebContents(event.sender)?.setSize(
    Math.max(380, Math.round(w)),
    Math.max(380, Math.round(h))
  );
});

// ── FINESTRA CALENDARIO ──────────────────────────────────────────────────────
let calendarWindow = null;
ipcMain.on('open-calendar-window', () => {
  if (calendarWindow && !calendarWindow.isDestroyed()) { calendarWindow.focus(); return; }
  calendarWindow = new BrowserWindow({
    width: 900, height: 700, minWidth: 700, minHeight: 500,
    frame: false, transparent: true, backgroundColor: '#00000000',
    title: mt('title_calendar'),
    webPreferences: {
      additionalArguments: [`--gigamail-api=${API}`],  // ADE_CONSOLE_PORT fino ai renderer
      preload: path.join(__dirname, 'preload_calendar.js'),
      contextIsolation: true, nodeIntegration: false,
    },
  });
  calendarWindow.loadFile(path.join(__dirname, 'calendar_window.html'));
  hardenWindow(calendarWindow);
  calendarWindow.on('closed', () => { calendarWindow = null; });
});
ipcMain.on('calendar-window-close',    (event) => { BrowserWindow.fromWebContents(event.sender)?.close(); });
ipcMain.on('calendar-window-minimize', (event) => { BrowserWindow.fromWebContents(event.sender)?.minimize(); });
ipcMain.on('calendar-window-maximize', (event) => {
  const w = BrowserWindow.fromWebContents(event.sender);
  if (w?.isMaximized()) w.unmaximize(); else w?.maximize();
});

// ── FINESTRA MARKETING ───────────────────────────────────────────────────────
// (la personalizzazione AI del bulk verra' delegata all'agente)
let marketingWindow = null;
ipcMain.on('open-marketing-window', () => {
  if (marketingWindow && !marketingWindow.isDestroyed()) { marketingWindow.focus(); return; }
  marketingWindow = new BrowserWindow({
    width: 1000, height: 680, minWidth: 700, minHeight: 500,
    frame: false, transparent: true, backgroundColor: '#00000000',
    title: mt('title_marketing'),
    webPreferences: {
      additionalArguments: [`--gigamail-api=${API}`],  // ADE_CONSOLE_PORT fino ai renderer
      preload: path.join(__dirname, 'preload_marketing.js'),
      contextIsolation: true, nodeIntegration: false,
    },
  });
  marketingWindow.loadFile(path.join(__dirname, 'marketing_window.html'));
  hardenWindow(marketingWindow);
  marketingWindow.on('closed', () => { marketingWindow = null; });
});
ipcMain.on('marketing-window-close',    (event) => { BrowserWindow.fromWebContents(event.sender)?.close(); });
ipcMain.on('marketing-window-minimize', (event) => { BrowserWindow.fromWebContents(event.sender)?.minimize(); });
ipcMain.on('marketing-window-maximize', (event) => {
  const w = BrowserWindow.fromWebContents(event.sender);
  if (w?.isMaximized()) w.unmaximize(); else w?.maximize();
});

// "Chiedi alle mail": la domanda ora va all'AGENTE (endpoint /mail_ask →
// agent_bridge), non piu' all'LLM interno.

// ------ ASK MAIL (delegato all'agente) ----------------------------------
let askWindow = null;
ipcMain.on('open-ask-window', (event, data) => {
  if (askWindow && !askWindow.isDestroyed()) { askWindow.focus(); return; }
  const main = mainWindow?.getBounds() || { x:100, y:100, width:1280, height:820 };
  askWindow = new BrowserWindow({
    width: 760, height: 720, minWidth: 480, minHeight: 500,
    x: main.x + Math.floor((main.width - 760) / 2),
    y: main.y + Math.floor((main.height - 720) / 2),
    frame: false, transparent: true, backgroundColor: '#00000000',
    title: mt('title_ask'),
    webPreferences: {
      additionalArguments: [`--gigamail-api=${API}`],  // ADE_CONSOLE_PORT fino ai renderer
      preload: path.join(__dirname, 'preload_ask.js'),
      contextIsolation: true, nodeIntegration: false,
    },
  });
  askWindow.loadFile(path.join(__dirname, 'ask_window.html'));
  hardenWindow(askWindow);
  askWindow.webContents.once('did-finish-load', () => {
    askWindow.webContents.send('load-ask', data || {});
  });
  askWindow.on('closed', () => { askWindow = null; });
});
ipcMain.on('ask-window-close',    (event) => { BrowserWindow.fromWebContents(event.sender)?.close(); });
ipcMain.on('ask-window-minimize', (event) => { BrowserWindow.fromWebContents(event.sender)?.minimize(); });
ipcMain.on('ask-window-maximize', (event) => {
  const w = BrowserWindow.fromWebContents(event.sender);
  if (w?.isMaximized()) w.unmaximize(); else w?.maximize();
});

// ── AUTO-UPDATER ──────────────────────────────────────────────────────────────
autoUpdater.on('update-available', () => mainWindow?.webContents.send('update-available'));
autoUpdater.on('update-downloaded', (info) => {
  updateDownloaded = true;
  // Niente quitAndInstall a tempo: l'utente puo' essere a meta' di una
  // risposta. electron-updater installa da solo alla prossima chiusura
  // (autoInstallOnAppQuit); qui si avvisa e basta.
  mainWindow?.webContents.send('update-downloaded', { version: info?.version });
  if (Notification.isSupported()) {
    new Notification({
      title: 'GigaMail',
      body: mt('update_ready', { version: info?.version || '' }),
      silent: true,
    }).show();
  }
});
autoUpdater.on('error', (err) => console.error('[UPDATER]', err.message));
