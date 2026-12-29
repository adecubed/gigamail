// smoke_packaged.mjs — l'app INSTALLATA parte davvero?
//
// L'e2e (tests/e2e.mjs) gira sull'Electron di sviluppo con il backend dal
// venv. Questo script lancia invece l'exe prodotto dall'installer, su un
// %APPDATA% vergine, e verifica l'ultimo miglio che nessun test copriva:
// il Python embedded parte dai percorsi di resources/, il token generato dal
// main arriva al backend e ai renderer, la finestra si apre, l'onboarding
// compare (zero account), la versione del backend e' quella del repo.
//
//   GIGAMAIL_EXE="C:\Program Files\GigaMail\GigaMail.exe" node tests/smoke_packaged.mjs
//
// Il backend, per design, sopravvive alla chiusura dell'app (detached):
// qui viene fermato esplicitamente a fine prova.
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import WebSocket from 'ws';
import { pressOpen } from './welcome_window.mjs';

const EXE = process.env.GIGAMAIL_EXE;
const PORT = 9555;                       // debugger
const API_PORT = process.env.ADE_CONSOLE_PORT || '8002';
const EXPECTED_VERSION = process.env.GIGAMAIL_EXPECTED_VERSION || '';

let failures = 0;
function check(cond, msg) {
  if (cond) console.log('  ✓', msg);
  else { failures += 1; console.log('  ✗', msg); }
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function getJson(url, headers = {}, timeoutMs = 5000) {
  // Con un timeout: una porta che accetta e non risponde (visto dal vivo sul
  // debugger dell'app impacchettata) non deve appendere lo script per sempre.
  return new Promise((resolve, reject) => {
    const req = http.get(url, { headers, timeout: timeoutMs }, (res) => {
      let b = '';
      res.on('data', (d) => { b += d; });
      res.on('end', () => { try { resolve({ status: res.statusCode, body: JSON.parse(b) }); } catch (e) { reject(e); } });
    });
    req.on('timeout', () => { req.destroy(new Error('timeout')); });
    req.on('error', reject);
  });
}

// Watchdog: qualunque cosa succeda, lo script termina (e pulisce) entro 5 minuti.
const WATCHDOG_MS = 5 * 60 * 1000;
let watchdogFired = false;
setTimeout(() => { watchdogFired = true; console.log('  ✗ watchdog: 5 minuti, prova interrotta'); }, WATCHDOG_MS).unref();

async function waitUntil(fn, timeoutMs, every = 500) {
  const end = Date.now() + timeoutMs;
  while (Date.now() < end && !watchdogFired) {
    try { const v = await fn(); if (v) return v; } catch (_) { /* non ancora */ }
    await sleep(every);
  }
  return null;
}

class Cdp {
  constructor(url) { this.ws = new WebSocket(url); this.id = 0; this.pending = new Map(); }
  open() { return new Promise((res, rej) => { this.ws.on('open', res); this.ws.on('error', rej); this.ws.on('message', (m) => this._onMsg(m)); }); }
  _onMsg(raw) { const m = JSON.parse(raw.toString()); if (m.id && this.pending.has(m.id)) { this.pending.get(m.id)(m); this.pending.delete(m.id); } }
  call(method, params = {}) { const id = ++this.id; this.ws.send(JSON.stringify({ id, method, params })); return new Promise((res) => this.pending.set(id, res)); }
  async evaluate(expression) {
    const r = await this.call('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (r.result?.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails.exception?.description || r.result.exceptionDetails.text));
    return r.result?.result?.value;
  }
  close() { this.ws.close(); }
}

function killPort(port) {
  if (process.platform !== 'win32') {
    // macOS / Linux: the pids listening on the port, from lsof
    try {
      const out = spawnSync('lsof', ['-nP', '-iTCP:' + port, '-sTCP:LISTEN', '-t'], { encoding: 'utf-8' }).stdout || '';
      for (const pid of out.split('\n').map((l) => l.trim()).filter((l) => /^\d+$/.test(l))) {
        try { process.kill(Number(pid)); console.log(`  – backend sulla porta ${port} fermato (pid ${pid})`); } catch (_) { /* gone */ }
      }
    } catch (_) { /* lsof assente */ }
    return;
  }
  try {
    const out = spawnSync('netstat', ['-ano', '-p', 'tcp'], { encoding: 'utf-8' }).stdout || '';
    const pids = new Set(out.split('\n').filter((l) => l.includes(`:${port} `) && l.includes('LISTENING')).map((l) => l.trim().split(/\s+/).pop()));
    // argomenti come array, mai una riga di shell composta con dati
    for (const pid of pids) if (/^\d+$/.test(pid) && pid !== '0') { spawnSync('taskkill', ['/PID', pid, '/T', '/F'], { stdio: 'ignore' }); console.log(`  – backend sulla porta ${port} fermato (pid ${pid})`); }
  } catch (_) { /* netstat assente */ }
}


// Linux: is Chromium's sandbox really on? From /proc, without trusting the
// app. /proc/<pid>/status is readable for every process of the user; the
// cmdline of a sandboxed process is not (Chromium makes it non-dumpable),
// so processes are found by status and the cmdline is read where it can be.
// On: no process of the app carries --no-sandbox, the renderers run in
// their own PID namespace (namespace or setuid sandbox: NSpid with two
// values) under a seccomp-bpf filter (Seccomp: 2), and no readable renderer
// runs outside one. The zygote shares their namespace without a filter of
// its own (it applies the filter to each child it forks): it is counted
// apart, not as a failure.
function linuxSandboxReport(rootPid) {
  const procs = [];
  for (const d of fs.readdirSync('/proc')) {
    if (!/^\d+$/.test(d)) continue;
    let status;
    try { status = fs.readFileSync(`/proc/${d}/status`, 'utf-8'); } catch (_) { continue; }
    let cmd = null;
    try { cmd = fs.readFileSync(`/proc/${d}/cmdline`, 'utf-8').split('\0').filter(Boolean); } catch (_) { cmd = null; }
    const ppid = Number((status.match(/^PPid:\s+(\d+)/m) || [])[1]);
    procs.push({ pid: Number(d), ppid, status, cmd });
  }
  const kids = new Map();
  for (const p of procs) { if (!kids.has(p.ppid)) kids.set(p.ppid, []); kids.get(p.ppid).push(p); }
  const tree = []; const todo = [rootPid];
  const root = procs.find((p) => p.pid === rootPid);
  if (root) tree.push(root);
  while (todo.length) { for (const k of kids.get(todo.pop()) || []) { tree.push(k); todo.push(k.pid); } }
  const nested = (p) => ((p.status.match(/^NSpid:\s+(.+)$/m) || [])[1] || '').trim().split(/\s+/).length >= 2;
  const seccomp = (p) => (p.status.match(/^Seccomp:\s+(\d+)/m) || [])[1] === '2';
  const sandboxed = tree.filter(nested);
  const openRenderers = tree.filter((p) => p.cmd && p.cmd.includes('--type=renderer') && !nested(p));
  return {
    processes: tree.length,
    noSandboxFlag: tree.some((p) => p.cmd && p.cmd.includes('--no-sandbox')),
    filtered: sandboxed.filter(seccomp).length,
    unfiltered: sandboxed.filter((p) => !seccomp(p)).length,
    openRenderers: openRenderers.length,
  };
}

async function main() {
  if (!EXE || !fs.existsSync(EXE)) {
    console.log(`  ✗ GIGAMAIL_EXE non trovato: ${EXE}`);
    process.exit(1);
  }
  const fresh = path.join(os.tmpdir(), `gigamail-smoke-${Date.now()}`);
  fs.mkdirSync(path.join(fresh, 'ADE'), { recursive: true });
  const env = { ...process.env, APPDATA: fresh, ADE_ROOT: path.join(fresh, 'ADE'), GIGAMAIL_NOTIFY_DESKTOP: '0', ADE_CONSOLE_PORT: API_PORT };
  // Niente template literal a ridosso di spawn: lo scanner di sicurezza lo
  // legge come "comando composto con dati" (falso positivo di forma).
  console.log('[app installata] ' + EXE + '\n  profilo: ' + fresh);
  const debugArg = '--remote-debugging-port=' + PORT;
  // L'output dell'app va in un file: se la finestra non si apre e' l'unica
  // traccia di cosa e' successo nel main process.
  const appLog = path.join(os.tmpdir(), `gigamail-smoke-app-${Date.now()}.log`);
  const logFd = fs.openSync(appLog, 'w');
  // Su Windows un exe GUI non scrive su stdout: il log di Electron va su file.
  const chromeLog = appLog.replace(/\.log$/, '-electron.log');
  const child = spawn(EXE, [debugArg, '--enable-logging=file', '--log-file=' + chromeLog], {
    env: { ...env, ELECTRON_ENABLE_LOGGING: '1' }, stdio: ['ignore', logFd, logFd], detached: false,
  });
  let exitInfo = '';
  child.on('exit', (code, signal) => { exitInfo = `processo uscito: code=${code} signal=${signal}`; });
  let cdp; let welcomed = false;
  try {
    const page = await waitUntil(async () => {
      const t = (await getJson(`http://127.0.0.1:${PORT}/json`)).body;
      if (await pressOpen(t)) welcomed = true;
      return t.find((x) => x.type === 'page' && x.url.includes('index_v2')) || null;
    }, 60000);
    check(!!page, 'finestra principale aperta (CDP raggiungibile)');
    check(welcomed, 'first start: the welcome was shown and its button opened the console');
    if (!page) throw new Error('nessuna finestra');
    cdp = new Cdp(page.webSocketDebuggerUrl); await cdp.open();

    // token generato dal main nel profilo vergine → backend embedded
    const tokenPath = path.join(fresh, 'ADE', '.console_token');
    const token = await waitUntil(() => (fs.existsSync(tokenPath) ? fs.readFileSync(tokenPath, 'utf-8').trim() : null), 20000);
    check(!!token, 'token di sessione scritto nel profilo vergine');
    const health = await waitUntil(async () => {
      const r = await getJson(`http://127.0.0.1:${API_PORT}/health`, { 'X-ADE-Token': token });
      return r.status === 200 ? r.body : null;
    }, 90000);
    check(!!health && health.service === 'gigamail-console', 'backend embedded avviato da resources/python (health ok)');
    if (EXPECTED_VERSION) check(health && health.version === EXPECTED_VERSION, `versione del backend = ${EXPECTED_VERSION} (era ${health && health.version})`);
    const unauth = await getJson(`http://127.0.0.1:${API_PORT}/health`);
    check(unauth.status === 401, 'senza token il backend rifiuta (401)');

    const booted = await waitUntil(() => cdp.evaluate("typeof Features === 'object' && Features.known === true && !!document.getElementById('ade-dashboard')"), 60000);
    check(!!booted, 'renderer avviato: openapi letto dal backend embedded, dashboard montata');
    check((await cdp.evaluate('window.GIGAMAIL_API')) === `http://127.0.0.1:${API_PORT}`, 'window.GIGAMAIL_API dal main impacchettato');
    check((await cdp.evaluate("typeof require === 'undefined' && typeof process === 'undefined'")), 'renderer senza Node');
    const ob = await waitUntil(() => cdp.evaluate("!document.getElementById('onboardingOverlay').classList.contains('hidden')"), 15000);
    check(!!ob, 'primo avvio da installato: onboarding aperto da solo');
    check(await cdp.evaluate("document.getElementById('btnShowMarketing').classList.contains('hidden')"), 'gate di capability attivo anche impacchettato');
    const cspOk = await cdp.evaluate("fetch('file:///C:/Windows/win.ini').then(() => 'READ').catch(() => 'BLOCKED')");
    check(cspOk === 'BLOCKED', 'webSecurity attivo nell app impacchettata');
    if (process.platform === 'linux') {
      const sb = linuxSandboxReport(child.pid);
      check(sb.processes > 1 && !sb.noSandboxFlag, `Linux: nessun processo avviato con --no-sandbox (${sb.processes} processi)`);
      check(sb.filtered > 0 && sb.openRenderers === 0,
        `Linux: sandbox Chromium attiva (${sb.filtered} processi in PID namespace propri con seccomp, ${sb.unfiltered} zygote senza filtro, ${sb.openRenderers} renderer fuori)`);
    }
  } catch (e) {
    failures += 1;
    console.log('  ✗ errore fatale:', e.message);
  } finally {
    try { cdp?.close(); } catch (_) { /* */ }
    try {
      const v = (await getJson(`http://127.0.0.1:${PORT}/json/version`)).body;
      const b = new Cdp(v.webSocketDebuggerUrl); await b.open();
      await Promise.race([b.call('Browser.close'), sleep(5000)]);
      b.close();
      await sleep(1500);
    } catch (_) { /* gia' chiusa o muta */ }
    try { if (process.platform === 'win32') spawnSync('taskkill', ['/PID', String(child.pid), '/T', '/F'], { stdio: 'ignore' }); else child.kill(); } catch (_) { /* */ }
    killPort(API_PORT);
    try { fs.rmSync(fresh, { recursive: true, force: true }); } catch (_) { /* file in uso */ }
  }
  if (failures) {
    try {
      const lines = fs.readFileSync(appLog, 'utf-8').split(/\r?\n/).filter((l) => l.trim());
      console.log('\n[log dell\'app, ultime righe]\n' + lines.slice(-30).join('\n'));
    } catch (_) { /* nessun log */ }
    try {
      const lines = fs.readFileSync(chromeLog, 'utf-8').split(/\r?\n/).filter((l) => l.trim());
      console.log('\n[log di Electron, ultime righe]\n' + lines.slice(-30).join('\n'));
    } catch (_) { console.log('\n[log di Electron assente]'); }
    console.log(exitInfo || 'processo ancora vivo alla fine della prova');
  }
  console.log(failures ? `\n${failures} controlli falliti` : '\ntutti i controlli passati');
  process.exit(failures ? 1 : 0);
}

main();
