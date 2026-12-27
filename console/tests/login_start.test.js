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
  assert.deepEqual(ls.readSettings(fs, dir), { enabled: true, noticed: false });
  ls.writeSettings(fs, dir, { enabled: false, noticed: true });
  assert.deepEqual(ls.readSettings(fs, dir), { enabled: false, noticed: true });
});

test('a broken settings file is the default, not an error', () => {
  const dir = tmp();
  fs.writeFileSync(ls.settingsFile(dir), '{not json');
  assert.deepEqual(ls.readSettings(fs, dir), { enabled: true, noticed: false });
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
