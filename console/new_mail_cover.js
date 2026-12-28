// new_mail_cover.js — who says "new mail" for an account: the watcher or
// the console.
//
// The watcher notifies new mail for the accounts the user chose
// (src/gigamail/core/new_mail_notice.py), console open or closed. The
// console has its own notice, which works only while it is open and
// covers every account. For an account the watcher covers the console
// stays quiet, or the same mail would be announced twice; it goes on
// announcing the others, and all of them when the watcher is not running.
// Pure: tests/new_mail_cover.test.js.
'use strict';

/** The ids of the accounts the watcher announces now, from the answer of
 *  GET /watch/new-mail. Empty when the watcher is not running, or when
 *  the answer is missing (an older backend, a failed request). */
function coveredByWatcher(answer) {
  const covered = new Set();
  if (!answer || answer.watcher_running !== true || !Array.isArray(answer.accounts)) return covered;
  for (const account of answer.accounts) {
    if (account && (account.mode === 'all' || account.mode === 'replied')) covered.add(Number(account.id));
  }
  return covered;
}

module.exports = { coveredByWatcher };
