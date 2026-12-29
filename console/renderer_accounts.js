// renderer_accounts.js — selettore account, aggiunta IMAP dalla modale,
// eliminazione con menu contestuale. Estratto da renderer.js (stesso scope
// globale: activeAccountId, mailFolderCache restano dichiarati la').
// Le parti pure stanno in window.AccountsView (tests/accounts_view.test.js).

const AccountsView = (() => {
  /** <option> del selettore: nome e tipo escapati, quello attivo selezionato. */
  function optionsHtml(accounts) {
    if (!Array.isArray(accounts) || !accounts.length) {
      return '<option value="">' + T('no_account', 'Nessun account') + '</option>';
    }
    return accounts.map(a =>
      `<option value="${esc(a.id)}"${a.active ? ' selected' : ''}>${esc(a.name)} (${esc(a.type)})</option>`).join('');
  }

  /** L'account da mostrare come attivo: quello marcato, altrimenti il primo. */
  function activeOf(accounts) {
    return Array.isArray(accounts) ? (accounts.find(a => a.active) || accounts[0] || null) : null;
  }

  /** Ports typed in the add-account form. Only a custom provider sends
   *  them: the presets carry their own. An empty or invalid field gives
   *  null and the server uses its default (993 / 465). */
  function customPorts(provider, imapPort, smtpPort) {
    if (provider !== 'custom') return { imapPort: null, smtpPort: null };
    const port = v => {
      const n = Number(String(v == null ? '' : v).trim());
      return Number.isInteger(n) && n > 0 && n < 65536 ? n : null;
    };
    return { imapPort: port(imapPort), smtpPort: port(smtpPort) };
  }

  /** Servers typed in the add-account form. Only a custom provider sends
   *  them: the fields stay filled, hidden, after the user moves to a known
   *  provider, and the backend lets a typed host win over the provider's.
   *  Sent with "Yahoo" selected, they made GigaMail log in with the Yahoo
   *  address and password on the server typed before. */
  function customHosts(provider, imapHost, smtpHost) {
    if (provider !== 'custom') return { imapHost: null, smtpHost: null };
    const host = v => String(v == null ? '' : v).trim() || null;
    return { imapHost: host(imapHost), smtpHost: host(smtpHost) };
  }

  /** The known provider of an address, by its domain: "anna@yahoo.it"
   *  gives "yahoo". `providers` is the backend's list (/accounts/providers).
   *  Null when the domain is not one of theirs. */
  function providerForEmail(email, providers) {
    const at = String(email || '').trim().toLowerCase().split('@');
    if (at.length !== 2 || !at[0] || !at[1]) return null;
    const hit = (Array.isArray(providers) ? providers : [])
      .find(p => Array.isArray(p.domains) && p.domains.includes(at[1]));
    return hit ? hit.key : null;
  }

  /** What the backend had to change to connect (another port), as one text. */
  function notesText(result) {
    const notes = result && Array.isArray(result.notes) ? result.notes : [];
    return notes.filter(n => typeof n === 'string' && n.trim()).join(' ');
  }

  return { optionsHtml, activeOf, customPorts, customHosts, providerForEmail, notesText };
})();
if (typeof window !== 'undefined') window.AccountsView = AccountsView;


async function loadAccounts() {
  const started = performance.now();
  try {
    const accounts = await api.getAccounts();
    const select = byId('accountSelect');
    if (!select) return;
    select.innerHTML = AccountsView.optionsHtml(accounts);
    const active = AccountsView.activeOf(accounts);
    // A group whose accounts are gone is no longer a group.
    const ids = new Set((Array.isArray(accounts) ? accounts : []).map(a => Number(a.id)));
    if (activeGroup && !activeGroup.account_ids.every(id => ids.has(Number(id)))) leaveGroup();
    // In a merged view the active account is the one of the mail last
    // opened: keep it, the backend's may lag behind.
    if (activeGroup && ids.has(Number(activeAccountId))) select.value = String(activeAccountId);
    else activeAccountId = active?.id ?? null;
    mailFolderCache = [];
    renderCustomFolders();
    if (activeAccountId) {
      loadMailFolders(false).catch(e => console.error('loadMailFolders:', e));
    }
    console.log(`[ADE MAIL UI TIMING] loadAccounts=${Math.round(performance.now() - started)}ms count=${Array.isArray(accounts) ? accounts.length : 0}`);
  } catch (e) { console.error('loadAccounts:', e); }
}

async function saveImapAccount() {
  const name     = byId('imapName')?.value.trim() || '';
  const email    = byId('imapEmail')?.value.trim() || '';
  const password = byId('imapPassword')?.value.trim() || '';
  const provider = byId('imapProvider')?.value || 'aruba';
  const { imapHost, smtpHost } = AccountsView.customHosts(
    provider, byId('imapHost')?.value, byId('smtpHost')?.value);
  const { imapPort, smtpPort } = AccountsView.customPorts(
    provider, byId('imapPort')?.value, byId('smtpPort')?.value);
  const status   = byId('imapStatus');
  if (!name || !email || !password) { if (status) status.textContent = '✕ ' + T('ob_imap_missing', 'Compila nome, email e password.'); return; }
  if (status) status.textContent = '⚡ ' + T('app_connecting', 'Connessione in corso...');
  try {
    const result = await api.addImapAccount(name, email, password, provider, imapHost, imapPort, smtpHost, smtpPort);
    if (result.success) {
      const notes = AccountsView.notesText(result);
      if (status) status.textContent = '✓ ' + T('app_account_added', 'Account aggiunto') + (notes ? '. ' + notes : '');
      activeAccountId = result.account_id;
      // A note (another port was used) stays long enough to be read.
      setTimeout(async () => {
        setHidden('imapOverlay', true);
        await loadAccounts();
        await refreshCurrentFolder();
      }, notes ? 5000 : 800);
    } else if (status) {
      status.textContent = `✕ ${T('error', 'Errore')}: ${result.detail || T('app_connection_failed', 'connessione fallita')}`;
    }
  } catch (e) { if (status) status.textContent = `✕ ${String(e).slice(0, 400)}`; }
}

// The provider follows the address: typing "anna@yahoo.it" picks Yahoo, so
// nobody has to look up servers and ports the app already knows. A provider
// the user picked by hand is left alone.
let imapProviderList = null;
async function pickProviderFromEmail(emailId, selectId) {
  const select = byId(selectId);
  if (!select || select.dataset.byUser) return;
  try {
    if (!imapProviderList) imapProviderList = await api.getProviders();
  } catch (e) { return; }
  // The list took a moment to load: a provider picked meanwhile wins.
  if (select.dataset.byUser) return;
  const key = AccountsView.providerForEmail(byId(emailId)?.value, imapProviderList);
  if (!key || select.value === key || ![...select.options].some(o => o.value === key)) return;
  select.value = key;
  select.dispatchEvent(new Event('change'));
}

// ── ELIMINA ACCOUNT (tasto destro su select account) ──────────────────────────
async function deleteCurrentAccount(accountId) {
  if (!accountId) return;
  const sel = byId('accountSelect');
  const label = sel?.selectedOptions?.[0]?.textContent || `account ${accountId}`;
  const ok = await GMDialog.confirm(
    T('app_confirm_delete_account', 'Eliminare "{name}"?').replace('{name}', () => label) + '\n\n' +
    T('app_delete_account_local', "Verranno rimossi l'account e tutte le sue mail indicizzate localmente.") + '\n' +
    T('app_delete_account_server', 'Le mail sui server (Microsoft/IMAP) NON vengono toccate.'),
    { danger: true }
  );
  if (!ok) return;

  try {
    const r = await fetch(`${window.GIGAMAIL_API}/accounts/${accountId}`, { method: 'DELETE' });
    if (!r.ok) {
      const err = await r.text();
      alert(`${T('app_delete_error', 'Errore eliminazione')}: ${err.slice(0, 200)}`);
      return;
    }
    const data = await r.json();
    const n = (data.data_deleted && data.data_deleted.threads) || 0;
    console.log('[DELETE ACCOUNT]', data);
    if (n > 0) console.log(`Account eliminato. ${n} mail indicizzate rimosse.`);
    activeAccountId = null;
    await loadAccounts();
    await refreshCurrentFolder().catch(() => {});
  } catch (e) {
    console.error('deleteCurrentAccount:', e);
    alert(`${T('error', 'Errore')}: ${String(e).slice(0, 200)}`);
  }
}

// Menu contestuale (tasto destro) sulla select degli account
(() => {
  const sel = byId('accountSelect');
  if (!sel || sel.dataset.ctxBound) return;
  sel.dataset.ctxBound = '1';
  sel.addEventListener('contextmenu', (e) => {
    e.preventDefault();
    document.getElementById('accountCtxMenu')?.remove();

    const menu = document.createElement('div');
    menu.id = 'accountCtxMenu';
    menu.style.cssText =
      'position:fixed;z-index:99999;background:#fff;border:1px solid #ccc;' +
      'border-radius:6px;box-shadow:0 4px 14px rgba(0,0,0,.18);padding:4px 0;' +
      'font-size:13px;min-width:170px';
    menu.style.left = e.clientX + 'px';
    menu.style.top = e.clientY + 'px';

    const item = document.createElement('div');
    item.textContent = (typeof T === 'function' ? T('delete_account', 'Elimina account') : 'Elimina account');
    item.style.cssText = 'padding:7px 14px;cursor:pointer;color:#c0392b';
    item.onmouseenter = () => { item.style.background = '#f5f5f5'; };
    item.onmouseleave = () => { item.style.background = ''; };
    item.onclick = () => {
      menu.remove();
      deleteCurrentAccount(sel.value || activeAccountId);
    };
    menu.appendChild(item);
    document.body.appendChild(menu);

    const close = () => { menu.remove(); document.removeEventListener('click', close); };
    setTimeout(() => document.addEventListener('click', close), 0);
  });
})();

/** Another account is about to be shown: back to its inbox, and nothing
 *  kept of the mail and the folders of the one on screen. */
function forgetShownMail() {
  if (typeof dropPendingSearch === 'function') dropPendingSearch();   // its results are of that account
  customFolderCountsRequestId += 1;
  customFolderNewCounts = new Map();
  mailFolderCache = [];
  currentFolder = 'inbox';
  currentFolderLabel = 'inbox';
  renderCustomFolders();
  selectedMailId = null;
  currentMailIndex = -1;
  currentMailList = [];
  updateVoiceContext?.(null, -1);
  document.querySelectorAll('.mail-item').forEach(el => el.classList.remove('selected'));
}

/** A sign-in was just completed: show the mail and the calendar of that
 *  account, which the backend has made the active one. The list used to
 *  stay as it was, as if the sign-in had failed: checkAuth loads the mail
 *  only the first time, so it is told to do it again (and it tries every
 *  30 seconds until the mail loads). */
async function showSignedInAccount() {
  leaveGroup();
  forgetShownMail();
  resetMailDetail();   // now, not once the mail has loaded: it may not load
  setFolderActive('btnShowInbox');
  setFolderTitle(currentFolder, currentFolderLabel);
  bootstrappedMail = false;
  await checkAuth();
}

// ── Binding del selettore account e della modale IMAP ────────────────────────
function bindAccountEvents() {
  on('accountSelect', 'change', async (e) => {
    const id = parseInt(e.target.value, 10);
    if (!id) return;
    try {
      leaveGroup();   // one account picked: back to the single view
      await api.switchAccount(id);
      activeAccountId = id;
      forgetShownMail();
      resetMailDetail();
      await loadMailFolders(false);
      await refreshCurrentFolder();
      await loadEvents();
    }
    catch (e) { console.error('switchAccount:', e); }
  });

  on('btnAddAccount',   'click', () => setHidden('imapOverlay', false));
  on('btnCloseImap',    'click', () => setHidden('imapOverlay', true));

  // Bottone 👤 ID per configurare identity account
  const _acSel = byId('accountSelect');
  const _btnIdExisting = byId('btnIdentityAccount');
  if (_btnIdExisting && _acSel) {
    _btnIdExisting.addEventListener('click', () => {
      const selId = parseInt(_acSel.value, 10);
      const selName = _acSel.options[_acSel.selectedIndex]?.text || '';
      if (selId) openIdentityModal(selId, selName);
    });
  }

  [['imapEmail', 'imapProvider'], ['obImapEmail', 'obImapProvider']].forEach(([emailId, selectId]) => {
    on(emailId, 'change', () => pickProviderFromEmail(emailId, selectId));
    // isTrusted: a real choice, not the change this code dispatches.
    on(selectId, 'change', (e) => { if (e.isTrusted) e.target.dataset.byUser = '1'; });
  });
  on('imapProvider',    'change', (e) => {
    const custom = byId('imapCustomFields');
    if (custom) custom.style.display = e.target.value === 'custom' ? 'block' : 'none';
  });
  on('btnAddMicrosoft', 'click', () => { setHidden('imapOverlay', true); setHidden('loginOverlay', false); });

  on('btnAddGmail', 'click', () => {
    // Precompila campi IMAP per Gmail
    const prov = document.getElementById('imapProvider');
    if (prov) { prov.value = 'gmail'; prov.dispatchEvent(new Event('change')); }
    // Mostra hint password app
    const status = document.getElementById('imapStatus');
    if (status) status.innerHTML = '<span style="color:rgba(180,40,30,0.8)">' + T('app_gmail_needs', 'Gmail richiede una') +
      ' <a href="https://myaccount.google.com/apppasswords" target="_blank" style="color:var(--accent)">' + T('app_pw_for_apps', 'password per le app') +
      '</a> ' + T('app_gmail_not_normal_pw', '(non la password Google normale)') + '</span>';
    const nameEl = document.getElementById('imapName');
    if (nameEl && !nameEl.value) nameEl.placeholder = T('app_gmail_name_ph', 'Es: Gmail Lavoro');
    const emailEl = document.getElementById('imapEmail');
    if (emailEl) emailEl.focus();
  });
  on('btnSaveImap',     'click', saveImapAccount);
}
