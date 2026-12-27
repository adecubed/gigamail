// Unit tests for watcher_lock.js: the watcher to end before an update.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const wl = require('../watcher_lock');

const WATCH = 'C:\\GigaMail\\resources\\python\\python.exe -u -m gigamail.cli watch --verbose --interval 60';

function root(content) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'gm-wlock-'));
  if (content !== undefined) fs.writeFileSync(path.join(dir, wl.LOCK_FILE), content);
  return dir;
}

test('the pid is what follows the first byte of the lock file', () => {
  assert.equal(wl.pidInLock(fs, root(Buffer.from('\u00004321', 'latin1'))), 4321);
  assert.equal(wl.pidInLock(fs, root(Buffer.from('\u00004321\n', 'latin1'))), 4321);
});

test('no file, an empty one, or no pid in it: nobody', () => {
  assert.equal(wl.pidInLock(fs, root()), 0);
  assert.equal(wl.pidInLock(fs, root(Buffer.from('\u0000', 'latin1'))), 0);
  assert.equal(wl.pidInLock(fs, root(Buffer.from('\u0000abc', 'latin1'))), 0);
  assert.equal(wl.pidInLock(fs, root(Buffer.from('\u0000-5', 'latin1'))), 0);
});

test('the locked first byte is never read', () => {
  const appRoot = root(Buffer.from('\u00004321', 'latin1'));
  const positions = [];
  const watching = { ...fs,
    readFileSync: () => { throw new Error('the whole file was read'); },
    readSync: (fd, buf, off, len, pos) => { positions.push(pos); return fs.readSync(fd, buf, off, len, pos); } };
  assert.equal(wl.pidInLock(watching, appRoot), 4321);
  assert.deepEqual(positions, [1]);
});

test('only the watch command is a watcher', () => {
  assert.equal(wl.isWatcherCommandLine(WATCH), true);
  assert.equal(wl.isWatcherCommandLine('/opt/GigaMail/python3 -u -m gigamail.cli watch --interval 45\n'), true);
  assert.equal(wl.isWatcherCommandLine('python.exe -m gigamail.cli index'), false);
  assert.equal(wl.isWatcherCommandLine('python.exe -c "from gigamail.http_api import main; main()"'), false);
  assert.equal(wl.isWatcherCommandLine('watch -n 1 dir'), false);
  assert.equal(wl.isWatcherCommandLine(''), false);
  assert.equal(wl.isWatcherCommandLine(undefined), false);
});

test('the pid in the file is used only when that process is a watcher', () => {
  const appRoot = root(Buffer.from('\u00004321', 'latin1'));
  const asked = [];
  const is = (line) => wl.watcherPid({ fs, appRoot, ownPid: 1, commandLineOf: (pid) => { asked.push(pid); return line; } });
  assert.equal(is(WATCH), 4321);
  // the watcher is gone and the number is another program's now
  assert.equal(is('C:\\Windows\\System32\\notepad.exe'), 0);
  // or the command line cannot be read
  assert.equal(is(''), 0);
  assert.deepEqual(asked, [4321, 4321, 4321]);
});

test('with no lock file nothing is asked and nobody is named', () => {
  let asked = 0;
  assert.equal(wl.watcherPid({ fs, appRoot: root(), ownPid: 1, commandLineOf: () => { asked += 1; return WATCH; } }), 0);
  assert.equal(asked, 0);
});

test('the console never names itself', () => {
  const appRoot = root(Buffer.from('\u00004321', 'latin1'));
  assert.equal(wl.watcherPid({ fs, appRoot, ownPid: 4321, commandLineOf: () => WATCH }), 0);
});

test('before an update is installed on Windows the watcher goes, then the backend', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf-8');
  assert.match(main, /app\.on\('before-quit', \(\) => \{ if \(updateDownloaded\) \{ stopWatcherSync\(\); stopBackendSync\(\); \} \}\);/);
  const body = main.slice(main.indexOf('function stopWatcherSync()'), main.indexOf("app.on('before-quit'"));
  assert.match(body, /process\.platform !== 'win32'/);
  assert.match(body, /watcherLock\.watcherPid\(/);
  assert.match(body, /taskkill/);
});

test('the lock file has the name the Python side gives it', () => {
  const py = fs.readFileSync(path.join(__dirname, '..', '..', 'src', 'gigamail', 'core', 'process_lock.py'), 'utf-8');
  assert.match(py, /f"\.\{name\}\.lock"/);
  const rules = fs.readFileSync(path.join(__dirname, '..', '..', 'src', 'gigamail', 'http_api', 'rules.py'), 'utf-8');
  assert.match(rules, /WATCHER_ALIVE_LOCK = "watcher-alive"/);
  assert.equal(wl.LOCK_FILE, '.watcher-alive.lock');
});
