// start_notes.js — which notes the startup window shows, if any.
//
// Main process. The answer is needed before the backend is up, so it comes
// from two files of the data folder: whats_new.json, the last version whose
// notes were shown, and the accounts database, opened read-only and only to
// count its rows (an install with no mailbox is a new one).
'use strict';

const fs = require('fs');
const path = require('path');
const whatsNew = require('./whats_new');

const seenFile = (dataRoot) => path.join(dataRoot, 'whats_new.json');

function readSeen(dataRoot) {
  try { return String(JSON.parse(fs.readFileSync(seenFile(dataRoot), 'utf8')).seen || ''); }
  catch (_) { return ''; }
}

/** Never throws: at worst the notes are shown again at the next start. */
function markSeen(dataRoot, version) {
  try {
    fs.mkdirSync(dataRoot, { recursive: true });
    fs.writeFileSync(seenFile(dataRoot), JSON.stringify({ seen: String(version) }));
    return true;
  } catch (_) { return false; }
}

/** How many mailboxes are connected; null when the file is there but
 *  cannot be read. `Database` is better-sqlite3. */
function countAccounts(mailRoot, Database) {
  const file = path.join(mailRoot, '.accounts.db');
  if (!fs.existsSync(file)) return 0;
  let db = null;
  try {
    db = new Database(file, { readonly: true, fileMustExist: true });
    return Number(db.prepare('SELECT COUNT(*) AS n FROM accounts').get().n) || 0;
  } catch (_) { return null; } finally {
    try { db?.close(); } catch (_) { /* already closed */ }
  }
}

/** 'update' (what is new), 'welcome' (a first install), 'mark' (nothing to
 *  show: remember the version) or 'none'. `accounts` null means not known:
 *  asked again at the next start. */
function decide({ version, seen, accounts }) {
  if (!version || seen === version || accounts === null) return 'none';
  if (!seen && accounts === 0) return 'welcome';
  return whatsNew.notesFor(version, 'en', true).length ? 'update' : 'mark';
}

/** The notes for this start: 'update', 'welcome' or ''. */
function forThisStart({ dataRoot, mailRoot, version, Database }) {
  const seen = readSeen(dataRoot);
  if (seen === version) return '';
  const what = decide({ version, seen, accounts: countAccounts(mailRoot, Database) });
  if (what === 'mark') markSeen(dataRoot, version);
  return what === 'update' || what === 'welcome' ? what : '';
}

module.exports = { seenFile, readSeen, markSeen, countAccounts, decide, forThisStart };
