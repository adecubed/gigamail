// unread_filter.js — the "To read" tab of the mail list: only unread mail.
//
// The tab applies where unread means something to do: the inbox and the
// personal folders. Sent, drafts, spam and trash keep their full list and
// the tab is hidden there; the choice is kept for when the user comes back.
// The backend does the filtering (GET /mail/unread), so the list is not
// limited to the unread among the mails already on screen.
// Tests: tests/unread_filter.test.js.

const UnreadFilter = (() => {
  /** No age limit worth the name: an old unread mail is still to read. */
  const DAYS = 3650;

  function applies(folder) {
    const f = String(folder || 'inbox');
    return f === 'inbox' || f.startsWith('custom:');
  }

  /** The folder as the backend wants it. */
  function folderParam(folder) {
    const f = String(folder || 'inbox');
    return f.startsWith('custom:') ? f.slice('custom:'.length) : 'inbox';
  }

  /** Is the list filtered right now? */
  function active(on, folder) {
    return !!on && applies(folder);
  }

  /** Show the tab's state; hidden where it does not apply. */
  function syncTab(tab, on, folder) {
    if (!tab) return;
    tab.hidden = !applies(folder);
    tab.classList.toggle('active', active(on, folder));
    tab.setAttribute('aria-pressed', active(on, folder) ? 'true' : 'false');
  }

  return { DAYS, applies, folderParam, active, syncTab };
})();

if (typeof window !== 'undefined') window.UnreadFilter = UnreadFilter;
