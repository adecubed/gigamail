/**
 * unread_watch.js — when to announce new mail from the unread count.
 *
 * The console polls GET /mail/unread_count for each account and announces
 * the difference when the count goes up. An answer with no count (the mail
 * server did not answer and the backend said 502, or the backend was busy)
 * used to be read as zero: the next good answer then looked like every
 * unread mail had just arrived, and all of them were announced again.
 * An answer with no count now changes nothing.
 * Tests: tests/unread_watch.test.js.
 */

'use strict';

/** The count in the backend's answer, or null when it carries none. */
function readCount(data) {
  const n = data && typeof data === 'object' ? data.count : undefined;
  return (typeof n === 'number' && Number.isFinite(n) && n >= 0) ? n : null;
}

/** One poll of one account. `prev` is the count remembered from the last
 *  good poll (undefined before the first). Returns the count to remember
 *  and how many mails to announce. */
function step(prev, data) {
  const count = readCount(data);
  if (count === null) return { count: prev, fresh: 0 };
  const fresh = (typeof prev === 'number' && count > prev) ? count - prev : 0;
  return { count, fresh };
}

module.exports = { readCount, step };
