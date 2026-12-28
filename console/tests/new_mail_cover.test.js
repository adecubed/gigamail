// Unit tests for new_mail_cover.js: one "new mail" notice per mail.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { coveredByWatcher } = require('../new_mail_cover');

const answer = (running) => ({ watcher_running: running, accounts: [
  { id: 1, mode: 'all' }, { id: 2, mode: 'off' }, { id: 3, mode: 'replied' }] });

test('the watcher covers the accounts switched on, while it runs', () => {
  assert.deepEqual([...coveredByWatcher(answer(true))].sort(), [1, 3]);
});

test('with the watcher stopped the console announces every account', () => {
  assert.equal(coveredByWatcher(answer(false)).size, 0);
});

test('no answer, or an older backend: the console announces every account', () => {
  assert.equal(coveredByWatcher(null).size, 0);
  assert.equal(coveredByWatcher({ detail: 'Not Found' }).size, 0);
  assert.equal(coveredByWatcher({ watcher_running: true }).size, 0);
});

test('"only people I replied to" is the watcher\'s too: the console would announce everyone', () => {
  assert.equal(coveredByWatcher(answer(true)).has(3), true);
});

test('the console asks once per round and skips only its own notification', () => {
  const main = fs.readFileSync(path.join(__dirname, '..', 'main.js'), 'utf-8');
  const body = main.slice(main.indexOf('async function checkNewMail()'), main.indexOf('function showMailNotification('));
  assert.equal(body.split("apiGet('/watch/new-mail')").length - 1, 1);
  assert.match(body, /if \(!covered\.has\(Number\(aid\)\)\) showMailNotification\(/);
  // the in-app banner still gets the mail
  assert.match(body, /mainWindow\?\.webContents\.send\('new-mail'/);
});
