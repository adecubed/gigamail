// gigamail:// links, as the toast buttons, the CLI's forward and a second
// launch hand them to the console.
const test = require('node:test');
const assert = require('node:assert/strict');
const OpenUrl = require('../open_url');

test('approval links carry the action and the request id', () => {
  assert.deepEqual(OpenUrl.parse('gigamail://approve/req_ab12'), { kind: 'approval', action: 'approve', id: 'req_ab12' });
  assert.deepEqual(OpenUrl.parse('GIGAMAIL://Show/req_AB12/'), { kind: 'approval', action: 'show', id: 'req_AB12' });
  assert.equal(OpenUrl.parse('gigamail://delete/req_ab12'), null);
  assert.equal(OpenUrl.parse('gigamail://approve/nope'), null);
  assert.equal(OpenUrl.parse('http://evil/gigamail://approve/req_1'), null);
});

test('the summary toast opens Waiting for you', () => {
  assert.deepEqual(OpenUrl.parse('gigamail://pending'), { kind: 'pending' });
  assert.deepEqual(OpenUrl.parse('GIGAMAIL://pending/'), { kind: 'pending' });
  assert.equal(OpenUrl.parse('gigamail://pending/req_1'), null);
});

test('reply and mail links', () => {
  assert.deepEqual(OpenUrl.parse('gigamail://reply/0a1b2c3d'), { kind: 'reply', key: '0a1b2c3d' });
  assert.equal(OpenUrl.parse('gigamail://reply/zz'), null);
  assert.deepEqual(OpenUrl.parse('gigamail://mail/6/AAMk%3D?folder=INBOX'), { kind: 'mail', account_id: 6, id: 'AAMk=', folder: 'INBOX' });
});

test('the URL is found in a process argv, as --open-url= or bare', () => {
  assert.equal(OpenUrl.fromArgv(['GigaMail.exe', '--open-url=gigamail://approve/req_1']), 'gigamail://approve/req_1');
  assert.equal(OpenUrl.fromArgv(['GigaMail.exe', 'gigamail://reply/0a1b2c3d']), 'gigamail://reply/0a1b2c3d');
  assert.equal(OpenUrl.fromArgv(['GigaMail.exe', '--inspect']), '');
  assert.equal(OpenUrl.fromArgv(undefined), '');
});

test('an approval or a reply opens its own window, everything else the main one', () => {
  assert.equal(OpenUrl.needsMainWindow(OpenUrl.parse('gigamail://show/req_1')), false);
  assert.equal(OpenUrl.needsMainWindow(OpenUrl.parse('gigamail://edit/req_1')), false);
  assert.equal(OpenUrl.needsMainWindow(OpenUrl.parse('gigamail://reply/0a1b2c3d')), false);
  assert.equal(OpenUrl.needsMainWindow(OpenUrl.parse('gigamail://pending')), true);
  assert.equal(OpenUrl.needsMainWindow(OpenUrl.parse('gigamail://mail/6/AAMk')), true);
  assert.equal(OpenUrl.needsMainWindow(null), true);
});

test('a console started by a toast button opens only that window', () => {
  const src = require('node:fs').readFileSync(require('node:path').join(__dirname, '..', 'main.js'), 'utf8');
  const ready = src.slice(src.indexOf('app.whenReady().then(async'));
  // at start-up the main window (and with it the update check) waits for a
  // link that needs it; the mail polling starts with the main window
  assert.match(ready, /if \(url && !OpenUrl\.needsMainWindow\(OpenUrl\.parse\(url\)\)\) \{ handleOpenUrl\(url\);[^}]*\}\s*else if \(!url && splashNotes[^}]*\}\s*else ensureMainWindow\(/);
  assert.doesNotMatch(ready.slice(0, ready.indexOf("app.on('activate'")), /\bcreateWindow\(\);|\bstartPolling\(\);/);
  const create = src.slice(src.indexOf('function createWindow()'), src.indexOf('function waitForBackend'));
  assert.match(create, /checkForUpdatesAndNotify/);
  const ensure = src.slice(src.indexOf('function ensureMainWindow'), src.indexOf('function handleOpenUrl'));
  assert.match(ensure, /createWindow\(\);[\s\S]*?startPolling\(\);/);
});

test('a notice link opens its own window, with no main window', () => {
  assert.deepEqual(OpenUrl.parse('gigamail://notice/srv-2026_12'), { kind: 'notice', id: 'srv-2026_12' });
  assert.equal(OpenUrl.parse('gigamail://notice/'), null);
  assert.equal(OpenUrl.parse('gigamail://notice/a/b'), null);
  assert.equal(OpenUrl.parse('gigamail://notice/..%2Fx'), null);
  assert.equal(OpenUrl.needsMainWindow(OpenUrl.parse('gigamail://notice/srv-1')), false);
  const src = require('node:fs').readFileSync(require('node:path').join(__dirname, '..', 'main.js'), 'utf8');
  assert.match(src, /req\.kind === 'notice'\) openNoticeWindow\(req\.id\);/);
  // the console looks for a waiting notice with its other polls
  assert.match(src, /await checkTasks\(\);\s*await checkNotice\(\);/);
});

test('the board reminder opens the board, in the main window', () => {
  assert.deepEqual(OpenUrl.parse('gigamail://board'), { kind: 'board' });
  assert.deepEqual(OpenUrl.parse('GIGAMAIL://board/'), { kind: 'board' });
  assert.equal(OpenUrl.parse('gigamail://board/1'), null);
  assert.equal(OpenUrl.needsMainWindow(OpenUrl.parse('gigamail://board')), true);
});
