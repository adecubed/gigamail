// Unit tests for login_start.js: the watcher starts at login.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const ls = require('../login_start');

const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'gm-login-'));

test('only the login argument makes a login start', () => {
  assert.equal(ls.isLoginStart(['GigaMail.exe', ls.ARG]), true);
  assert.equal(ls.isLoginStart(['GigaMail.exe']), false);
  assert.equal(ls.isLoginStart(['GigaMail.exe', '--open-url', 'gigamail://x']), false);
  assert.equal(ls.isLoginStart(undefined), false);
});

test('it is on until the user switches it off, and nobody has been told yet', () => {
  const dir = tmp();
  assert.deepEqual(ls.readSettings(fs, dir), { enabled: true, noticed: false, registered: false });
  ls.writeSettings(fs, dir, { enabled: false, noticed: true, registered: true });
  assert.deepEqual(ls.readSettings(fs, dir), { enabled: false, noticed: true, registered: true });
});

test('a broken settings file is the default, not an error', () => {
  const dir = tmp();
  fs.writeFileSync(ls.settingsFile(dir), '{not json');
  assert.deepEqual(ls.readSettings(fs, dir), { enabled: true, noticed: false, registered: false });
});

test('Windows: the login item carries the argument, on and off', () => {
  const calls = [];
  const app = { setLoginItemSettings: (s) => calls.push(s) };
  assert.equal(ls.apply({ enabled: true, platform: 'win32', app, fs }).ok, true);
  assert.equal(ls.apply({ enabled: false, platform: 'win32', app, fs }).ok, true);
  assert.deepEqual(calls, [
    { openAtLogin: true, args: [ls.ARG] }, { openAtLogin: false, args: [ls.ARG] }]);
});

test('macOS: a LaunchAgent that runs the app with the argument at login', () => {
  const home = tmp();
  const exe = '/Applications/GigaMail.app/Contents/MacOS/GigaMail';
  const done = ls.apply({ enabled: true, platform: 'darwin', fs, home, exe });
  assert.equal(done.ok, true);
  const plist = fs.readFileSync(ls.macPlistPath(home), 'utf-8');
  assert.match(plist, new RegExp(`<string>${exe}</string><string>${ls.ARG}</string>`));
  assert.match(plist, /<key>RunAtLoad<\/key><true\/>/);
  assert.equal(ls.apply({ enabled: false, platform: 'darwin', fs, home, exe }).ok, true);
  assert.equal(fs.existsSync(ls.macPlistPath(home)), false);
});

test('macOS: a path with & or < stays valid XML', () => {
  assert.match(ls.macPlist('/Users/a&b/<x>/GigaMail'), /<string>\/Users\/a&amp;b\/&lt;x&gt;\/GigaMail<\/string>/);
});

test('Linux: an autostart entry, in XDG_CONFIG_HOME when that is set', () => {
  const home = tmp();
  const exe = '/home/mario/Applications/GigaMail-1.0-x86_64.AppImage';
  assert.equal(ls.apply({ enabled: true, platform: 'linux', fs, home, exe }).ok, true);
  const file = path.join(home, '.config', 'autostart', 'gigamail-watch.desktop');
  const text = fs.readFileSync(file, 'utf-8');
  assert.match(text, new RegExp(`^Exec="${exe}" ${ls.ARG}$`, 'm'));
  assert.match(text, /^NoDisplay=true$/m);
  assert.equal(ls.linuxDesktopPath(home, { XDG_CONFIG_HOME: '/x/cfg' }), '/x/cfg/autostart/gigamail-watch.desktop');
  assert.equal(ls.apply({ enabled: false, platform: 'linux', fs, home, exe }).ok, true);
  assert.equal(fs.existsSync(file), false);
});

test('Linux: a path cannot break out of the Exec line', () => {
  assert.equal(ls.desktopArg('/opt/Giga Mail/app'), '"/opt/Giga Mail/app"');
  assert.equal(ls.desktopArg('/a"b$c`d\\e%f'), '"/a\\"b\\$c\\`d\\\\e%%f"');
});

test('the entry is not rewritten when it already says the same', () => {
  const home = tmp();
  const exe = '/opt/GigaMail/gigamail';
  ls.apply({ enabled: true, platform: 'linux', fs, home, exe });
  const file = ls.linuxDesktopPath(home);
  const before = fs.statSync(file).mtimeMs;
  const writes = [];
  const watching = { ...fs, writeFileSync: (...a) => { writes.push(a[0]); return fs.writeFileSync(...a); } };
  ls.apply({ enabled: true, platform: 'linux', fs: watching, home, exe });
  assert.deepEqual(writes, []);
  assert.equal(fs.statSync(file).mtimeMs, before);
});

test('switching off what was never switched on is fine', () => {
  assert.equal(ls.apply({ enabled: false, platform: 'linux', fs, home: tmp(), exe: '/x' }).ok, true);
});

test('a system it does not know, or a folder it cannot write, is reported and not thrown', () => {
  assert.equal(ls.apply({ enabled: true, platform: 'freebsd', fs, home: tmp(), exe: '/x' }).ok, false);
  const broken = { ...fs, mkdirSync: () => { throw new Error('read-only file system'); }, readFileSync: fs.readFileSync };
  const out = ls.apply({ enabled: true, platform: 'linux', fs: broken, home: tmp(), exe: '/x' });
  assert.deepEqual(out, { ok: false, error: 'read-only file system' });
});

// ── what the system has, and leaving it as the user set it ───────────

const FRESH = { enabled: true, noticed: false, registered: false };
const linuxTarget = (home) => ({ platform: 'linux', fs, home, env: {}, exe: '/opt/GigaMail/gigamail' });

function winApp(item) {
  const calls = [];
  return { calls, getLoginItemSettings: () => item, setLoginItemSettings: (s) => calls.push(s) };
}

test('the first start after install registers the entry and remembers that it did', () => {
  const home = tmp();
  const out = ls.sync(linuxTarget(home), FRESH);
  assert.equal(out.applied.ok, true);
  assert.equal(out.settings.registered, true);
  assert.equal(ls.status(linuxTarget(home)), 'on');
});

test('an entry the user deleted is not written back at the next start', () => {
  const home = tmp();
  const { settings } = ls.sync(linuxTarget(home), FRESH);
  fs.unlinkSync(ls.linuxDesktopPath(home));
  const again = ls.sync(linuxTarget(home), settings);
  assert.equal(again.applied, null);
  assert.equal(ls.status(linuxTarget(home)), 'off');
});

for (const line of ['Hidden=true', 'X-GNOME-Autostart-enabled=false']) {
  test(`Linux: an entry switched off in the desktop settings (${line}) stays off`, () => {
    const home = tmp();
    const { settings } = ls.sync(linuxTarget(home), FRESH);
    const file = ls.linuxDesktopPath(home);
    const text = fs.readFileSync(file, 'utf-8').replace('X-GNOME-Autostart-enabled=true\n', '') + line + '\n';
    fs.writeFileSync(file, text);
    assert.equal(ls.status(linuxTarget(home)), 'off_by_system');
    assert.equal(ls.sync(linuxTarget(home), settings).applied, null);
    assert.equal(fs.readFileSync(file, 'utf-8'), text);
  });
}

test('Windows: switched off in Task Manager, it is not switched back on', () => {
  const app = winApp({ openAtLogin: true, executableWillLaunchAtLogin: false });
  const target = { platform: 'win32', app, fs };
  assert.equal(ls.status(target), 'off_by_system');
  assert.equal(ls.sync(target, { ...FRESH, registered: true }).applied, null);
  assert.deepEqual(app.calls, []);
});

test('Windows: on, off and first registration', () => {
  assert.equal(ls.status({ platform: 'win32', app: winApp({ openAtLogin: true, executableWillLaunchAtLogin: true }) }), 'on');
  assert.equal(ls.status({ platform: 'win32', app: winApp({ openAtLogin: false }) }), 'off');
  const app = winApp({ openAtLogin: false });
  const out = ls.sync({ platform: 'win32', app, fs }, FRESH);
  assert.equal(out.settings.registered, true);
  assert.deepEqual(app.calls, [{ openAtLogin: true, args: [ls.ARG] }]);
  // registered before and gone now: the user removed it, it stays removed
  const later = winApp({ openAtLogin: false });
  assert.equal(ls.sync({ platform: 'win32', app: later, fs }, { ...FRESH, registered: true }).applied, null);
  assert.deepEqual(later.calls, []);
});

test('a first registration that fails is not remembered as done', () => {
  const broken = { ...fs, mkdirSync: () => { throw new Error('read-only file system'); } };
  const out = ls.sync({ ...linuxTarget(tmp()), fs: broken }, FRESH);
  assert.equal(out.applied.ok, false);
  assert.equal(out.settings.registered, false);
});

test('switched off in the console: the entry goes, and is not asked for again', () => {
  const home = tmp();
  ls.sync(linuxTarget(home), FRESH);
  const off = { enabled: false, noticed: true, registered: true };
  assert.equal(ls.sync(linuxTarget(home), off).applied.ok, true);
  assert.equal(ls.status(linuxTarget(home)), 'off');
  assert.equal(ls.sync(linuxTarget(home), off).applied, null);
});

test('a new AppImage file: the entry that is still on follows it', () => {
  const home = tmp();
  const { settings } = ls.sync(linuxTarget(home), FRESH);
  ls.sync({ ...linuxTarget(home), exe: '/home/mario/GigaMail-2.0.AppImage' }, settings);
  assert.match(fs.readFileSync(ls.linuxDesktopPath(home), 'utf-8'), /Exec="\/home\/mario\/GigaMail-2\.0\.AppImage"/);
});

test('a state that cannot be read is unknown, not on', () => {
  const app = { getLoginItemSettings: () => { throw new Error('no registry'); } };
  assert.equal(ls.status({ platform: 'win32', app }), 'unknown');
  assert.equal(ls.status({ platform: 'freebsd', fs, home: tmp() }), 'unknown');
});

test('the console shows what the system has and says it only when it is true', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf-8');
  assert.match(main, /active: state === 'on'/);
  assert.match(main, /if \(applied\.ok\) next = \{ \.\.\.next, enabled: change\.enabled, registered: true \}/);
  const page = fs.readFileSync(path.join(__dirname, '..', 'renderer_automations.js'), 'utf-8');
  assert.match(page, /box\.checked = !!st\.active/);
  assert.match(page, /if \(state\.active && !state\.noticed\)/);
});

test('settings that cannot be written never stop the console from opening', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf-8');
  const sync = main.slice(main.indexOf('function syncLoginStart()'), main.indexOf('function loginStartState()'));
  assert.match(sync, /try \{[\s\S]*loginStart\.writeSettings\([\s\S]*\} catch \(e\) \{/);
  const set = main.slice(main.indexOf("ipcMain.handle('login-start-set'"), main.indexOf('function startPythonServer()'));
  assert.match(set, /try \{\s*loginStart\.writeSettings\([\s\S]*\} catch \(e\) \{[\s\S]*error = error \|\| e\.message/);
  // and the function itself does throw on a folder that is not writable
  const broken = { ...fs, mkdirSync: () => {}, writeFileSync: () => { throw new Error('EACCES'); } };
  assert.throws(() => ls.writeSettings(broken, tmp(), { enabled: true }), /EACCES/);
});

test('Start and Stop of the watcher take one press at a time', () => {
  const page = fs.readFileSync(path.join(__dirname, '..', 'renderer_automations.js'), 'utf-8');
  assert.match(page, /if \(btn\.disabled\) return;\s*btn\.disabled = true;\s*try \{ await run\(\); \} finally \{ btn\.disabled = false; \}/);
  assert.match(page, /once\('btnWatchStart'/);
  assert.match(page, /once\('btnWatchStop'/);
});
