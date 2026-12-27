// ms_login_view.js — what the console does with the backend's answer to
// "I entered the code" (POST /auth/complete), for both places that ask:
// the Microsoft 365 dialog and the first-run setup. Pure: no DOM, no
// network (tests/ms_login_view.test.js).
(function (root) {
  'use strict';

  /** next(result) -> { action, key, fallback }
   *  action: 'done'    signed in
   *          'wait'    the code is not in yet: the same code is still good
   *          'restart' the code is gone (expired, refused, or the backend
   *                    no longer has it): show a new one
   *  key/fallback: the message for the user (i18n key and Italian text). */
  function next(result) {
    if (result && result.success) return { action: 'done', key: 'ob_account_ok', fallback: 'Account collegato' };
    const reason = result && result.reason;
    // An answer with no reason is an older backend: as before, try again.
    if (!reason || reason === 'pending') {
      return { action: 'wait', key: 'ob_ms_retry',
        fallback: 'Login non completato. Inserisci il codice nel browser, poi riprova.' };
    }
    return { action: 'restart', key: 'ms_login_new_code',
      fallback: 'Il codice non è più valido: eccone uno nuovo. Inseriscilo nel browser, poi premi di nuovo.' };
  }

  const api = { next };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.MsLoginView = api;
})(typeof window !== 'undefined' ? window : globalThis);
