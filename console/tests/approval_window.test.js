// The popup a toast button opens for a request (approval_window.html):
// renders the request, approves and rejects through the backend, and edits
// by closing the request with a note.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { JSDOM } = require('jsdom');

const NOW = Date.now() / 1000;
const REQ = {
  request_id: 'req_1', tool: 'reply_mail', status: 'pending', expires_at: NOW + 600,
  args: { message_id: 'm1', body: 'Gentile Bruna,\nla consegna è prevista nel 2028.' },
  preview: { replying_to: { from: 'bruna@example.com', subject: 'Richiesta informazioni' },
    body: 'Gentile Bruna,\nla consegna è prevista nel 2028.', attachments: [{ name: 'A.1.pdf' }] },
};

function open(responses, timing = {}) {
  const html = fs.readFileSync(path.join(__dirname, '..', 'approval_window.html'), 'utf-8')
    .replace(/<script src="[^"]+"><\/script>/g, '').replace(/<link[^>]+>/g, '');
  const dom = new JSDOM(html, { runScripts: 'outside-only', url: 'http://localhost/' });
  const w = dom.window;
  Object.assign(w, timing);
  const calls = [];
  let loaded = null;
  w.fetch = async (url, opts = {}) => {
    const p = String(url).replace('http://127.0.0.1:8002', '');
    calls.push(`${opts.method || 'GET'} ${p}${opts.body ? ' ' + opts.body : ''}`);
    const r = await responses(p, opts);   // a test may hold the answer back
    return { ok: r.status === 200, status: r.status, json: async () => r.body };
  };
  w.GM_CLOSE_DELAY = 0;   // the window closes itself after a decision: at once here
  w.approvalWindowAPI = { onLoad: (cb) => { loaded = cb; }, close() { calls.push('close'); }, minimize() {} };
  vm.runInContext(fs.readFileSync(path.join(__dirname, '..', 'approval_window_page.js'), 'utf-8'), dom.getInternalVMContext());
  const tick = () => new Promise((r) => setTimeout(r, 20));
  return { w, calls, load: async (d) => { await loaded(d); await tick(); }, tick };
}

test('shows who, what and the text, and approves through the backend as executed', async () => {
  let rec = REQ;
  const { w, calls, load, tick } = open((p) => {
    if (p === '/approvals/req_1') return { status: 200, body: rec };
    if (p === '/approvals/req_1/approve') { rec = { ...rec, status: 'executed', execution_outcome: 'ok' }; return { status: 200, body: { status: 'executed', outcome: 'ok' } }; }
    return { status: 404, body: { detail: 'no' } };
  });
  await load({ request_id: 'req_1', action: 'show' });
  const d = w.document;
  assert.equal(d.getElementById('to').textContent, 'bruna@example.com');
  assert.equal(d.getElementById('subject').textContent, 'Richiesta informazioni');
  assert.match(d.getElementById('body').textContent, /consegna è prevista/);
  assert.equal(d.getElementById('attachments').textContent, 'A.1.pdf');
  assert.match(d.getElementById('state').textContent, /in attesa/);
  d.getElementById('btnApprove').click();
  await tick();
  assert.ok(calls.includes('POST /approvals/req_1/approve'));
  assert.match(d.getElementById('status').textContent, /eseguita/);
  assert.match(d.getElementById('state').textContent, /inviata/);
  assert.equal(d.getElementById('btnApprove').disabled, true);
  await tick();
  assert.ok(calls.includes('close'), 'the window closes by itself once decided');
});

test('Edit closes the request with a note; Reject from the toast rejects at once', async () => {
  let rec = REQ;
  const { w, calls, load, tick } = open((p) => {
    if (p === '/approvals/req_1') return { status: 200, body: rec };
    if (p === '/approvals/req_1/edit') { rec = { ...rec, status: 'rejected' }; return { status: 200, body: { requeued: true } }; }
    if (p === '/approvals/req_1/reject') { rec = { ...rec, status: 'rejected' }; return { status: 200, body: { success: true } }; }
    return { status: 404, body: { detail: 'no' } };
  });
  await load({ request_id: 'req_1', action: 'edit' });
  const d = w.document;
  assert.ok(d.getElementById('editBox').classList.contains('visible'));
  d.getElementById('note').value = 'più breve';
  d.getElementById('note').dispatchEvent(new w.Event('input'));
  d.getElementById('btnNote').click();
  await tick();
  assert.ok(calls.some((c) => c.startsWith('POST /approvals/req_1/edit') && c.includes('più breve')));
  assert.match(d.getElementById('status').textContent, /rimessa in coda/);
  assert.equal(d.getElementById('btnApprove').disabled, true, 'the old text cannot be sent any more');

  rec = REQ;
  const second = open((p) => {
    if (p === '/approvals/req_1') return { status: 200, body: rec };
    if (p === '/approvals/req_1/reject') { rec = { ...rec, status: 'rejected' }; return { status: 200, body: { success: true } }; }
    return { status: 404, body: { detail: 'no' } };
  });
  await second.load({ request_id: 'req_1', action: 'reject' });
  assert.ok(second.calls.includes('POST /approvals/req_1/reject'));
  assert.match(second.w.document.getElementById('state').textContent, /rifiutata/);
  await second.tick();
  assert.ok(second.calls.includes('close'));
});

test('Edit opens the text in place: Approve is off until it changes, then sends the corrected version', async () => {
  let rec = REQ;
  const { w, calls, load, tick } = open((p, opts) => {
    if (p === '/approvals/req_1') return { status: 200, body: rec };
    if (p === '/approvals/req_1/amend') {
      const body = JSON.parse(opts.body).body;
      rec = { ...rec, args: { ...rec.args, body }, preview: { ...rec.preview, body } };
      return { status: 200, body: { success: true, status: 'pending', preview: rec.preview } };
    }
    if (p === '/approvals/req_1/approve') { rec = { ...rec, status: 'executed', execution_outcome: 'ok' }; return { status: 200, body: { status: 'executed', outcome: 'ok' } }; }
    return { status: 404, body: { detail: 'no' } };
  });
  await load({ request_id: 'req_1', action: 'show' });
  const d = w.document;
  assert.equal(d.getElementById('btnApprove').disabled, false);
  d.getElementById('btnEdit').click();
  await tick();
  assert.ok(d.getElementById('editBox').classList.contains('visible'));
  assert.equal(d.getElementById('bodyEdit').style.display, '', 'the text is there to correct');
  assert.match(d.getElementById('bodyEdit').value, /2028/);
  assert.equal(d.getElementById('btnEdit').textContent, 'Annulla modifica');
  assert.equal(d.getElementById('btnApprove').disabled, true, 'untouched text: nothing to send from here');
  assert.equal(d.getElementById('btnSave').disabled, true);
  // Approve clicked anyway sends nothing
  d.getElementById('btnApprove').click();
  await tick();
  assert.ok(!calls.some((c) => c.includes('/approve')));
  d.getElementById('bodyEdit').value = 'Gentile Bruna,\nla consegna è prevista nel 2027.';
  d.getElementById('bodyEdit').dispatchEvent(new w.Event('input'));
  assert.equal(d.getElementById('btnApprove').disabled, false);
  assert.equal(d.getElementById('btnApprove').textContent, 'Invia modificata');
  d.getElementById('btnApprove').click();
  await tick();
  const amend = calls.findIndex((c) => c.startsWith('POST /approvals/req_1/amend') && c.includes('2027'));
  const approve = calls.indexOf('POST /approvals/req_1/approve');
  assert.ok(amend >= 0 && approve > amend, `the text goes first, then the approval: ${calls.join(' | ')}`);
  assert.match(d.getElementById('status').textContent, /eseguita/);
  assert.match(d.getElementById('state').textContent, /inviata/);
  await tick();
  assert.ok(calls.includes('close'));
});

test('Edit takes files from anywhere: they go with the amend, then the approval sends', async () => {
  let rec = { ...REQ, tool: 'reply_mail' };
  const { w, calls, load, tick } = open((p, opts) => {
    if (p === '/approvals/req_1') return { status: 200, body: rec };
    if (p === '/approvals/req_1/amend') {
      const names = JSON.parse(opts.body).attachments.map((f) => ({ name: f.name }));
      rec = { ...rec, preview: { ...rec.preview, attachments: [...rec.preview.attachments, ...names] } };
      return { status: 200, body: { success: true, status: 'pending', preview: rec.preview } };
    }
    if (p === '/approvals/req_1/approve') { rec = { ...rec, status: 'executed', execution_outcome: 'ok' }; return { status: 200, body: { status: 'executed', outcome: 'ok' } }; }
    return { status: 404, body: { detail: 'no' } };
  });
  w.GMAttachmentGuard = { isExecutableName: (n) => /\.exe$/i.test(n) };
  await load({ request_id: 'req_1', action: 'show' });
  const d = w.document;
  assert.ok(!d.getElementById('editBox').classList.contains('visible'), 'no attaching outside the edit box');
  d.getElementById('btnEdit').click();
  assert.equal(d.getElementById('attachRow').style.display, '');
  assert.equal(d.getElementById('btnApprove').disabled, true);
  // Files are read one after the other, asynchronously: wait for what the
  // pick must lead to, not for a fixed time (a slow runner read one file
  // of two in it).
  const pick = async (files, done) => {
    const input = d.getElementById('fileInput');
    Object.defineProperty(input, 'files', { value: files, configurable: true });
    input.dispatchEvent(new w.Event('change'));
    const limit = Date.now() + 5000;
    while (!done() && Date.now() < limit) await tick();
  };
  await pick([new w.File(['MZ'], 'setup.exe')], () => /setup\.exe/.test(d.getElementById('status').textContent));
  assert.equal(d.getElementById('addedBox').children.length, 0, 'a program is not attached');
  assert.match(d.getElementById('status').textContent, /setup\.exe/);
  await pick([new w.File(['terms'], 'terms.txt'), new w.File(['plan'], 'floor plan.pdf')],
    () => d.getElementById('addedBox').children.length === 2);
  assert.equal(d.getElementById('addedBox').children.length, 2);
  assert.equal(d.getElementById('btnApprove').disabled, false, 'a file alone is a change to send');
  assert.equal(d.getElementById('btnApprove').textContent, 'Invia modificata');
  // the cross on a chip takes the file away
  d.getElementById('addedBox').children[0].querySelector('button').click();
  assert.equal(d.getElementById('addedBox').children.length, 1);
  d.getElementById('btnApprove').click();
  await tick();
  const amend = calls.find((c) => c.startsWith('POST /approvals/req_1/amend'));
  const sent = JSON.parse(amend.slice(amend.indexOf('{')));
  assert.deepEqual(sent, { attachments: [{ name: 'floor plan.pdf', data_b64: Buffer.from('plan').toString('base64') }] });
  assert.ok(calls.indexOf('POST /approvals/req_1/approve') > calls.indexOf(amend));
  assert.equal(d.getElementById('attachments').textContent, 'A.1.pdf, floor plan.pdf');
});

test('files are not offered on a request that sends no mail, and leaving Edit drops them', async () => {
  const other = { ...REQ, tool: 'create_event' };
  const first = open((p) => (p === '/approvals/req_1' ? { status: 200, body: other } : { status: 404, body: {} }));
  await first.load({ request_id: 'req_1', action: 'edit' });
  assert.equal(first.w.document.getElementById('attachRow').style.display, 'none');

  const { w, calls, load, tick } = open((p) => (p === '/approvals/req_1' ? { status: 200, body: REQ } : { status: 404, body: {} }));
  await load({ request_id: 'req_1', action: 'edit' });
  const d = w.document;
  const input = d.getElementById('fileInput');
  Object.defineProperty(input, 'files', { value: [new w.File(['terms'], 'terms.txt')], configurable: true });
  input.dispatchEvent(new w.Event('change'));
  await tick();
  await tick();
  assert.equal(d.getElementById('addedBox').children.length, 1);
  d.getElementById('btnEdit').click();   // "Annulla modifica"
  assert.equal(d.getElementById('addedBox').children.length, 0);
  assert.equal(d.getElementById('btnApprove').textContent, 'Approva');
  assert.ok(!calls.some((c) => c.includes('/amend')));
});

test('a note for the agent keeps Approve off, even with the text changed; Escape and Edit again leave the box', async () => {
  let rec = REQ;
  const { w, calls, load, tick } = open((p) => {
    if (p === '/approvals/req_1') return { status: 200, body: rec };
    if (p === '/approvals/req_1/edit') { rec = { ...rec, status: 'rejected' }; return { status: 200, body: { requeued: false } }; }
    return { status: 404, body: { detail: 'no' } };
  });
  await load({ request_id: 'req_1', action: 'show' });
  const d = w.document;
  d.getElementById('btnEdit').click();
  d.getElementById('bodyEdit').value = 'altro testo';
  d.getElementById('bodyEdit').dispatchEvent(new w.Event('input'));
  assert.equal(d.getElementById('btnApprove').disabled, false);
  d.getElementById('note').value = 'metti il prezzo';
  d.getElementById('note').dispatchEvent(new w.Event('input'));
  assert.equal(d.getElementById('btnApprove').disabled, true, 'a note is being written: the agent rewrites it');
  assert.equal(d.getElementById('btnNote').disabled, false);
  // Escape closes the box, not the window; Edit again reopens it clean
  d.dispatchEvent(new w.KeyboardEvent('keydown', { key: 'Escape' }));
  assert.ok(!d.getElementById('editBox').classList.contains('visible'));
  assert.ok(!calls.includes('close'));
  assert.equal(d.getElementById('btnApprove').disabled, false, 'out of the box the request is approvable as it is');
  d.getElementById('btnEdit').click();
  assert.equal(d.getElementById('note').value, '');
  d.getElementById('note').value = 'metti il prezzo';
  d.getElementById('note').dispatchEvent(new w.Event('input'));
  d.getElementById('btnNote').click();
  await tick();
  assert.ok(calls.some((c) => c.startsWith('POST /approvals/req_1/edit') && c.includes('metti il prezzo')));
  assert.ok(!calls.some((c) => c.includes('/amend') || c.includes('/approve')), 'nothing was sent');
  assert.match(d.getElementById('status').textContent, /nuova bozza/);
  assert.equal(d.getElementById('btnApprove').disabled, true);
  await tick();
  assert.ok(calls.includes('close'));
});

test('Edit on a request without a body takes only the note', async () => {
  const moveReq = { request_id: 'req_2', tool: 'move_message', status: 'pending', expires_at: NOW + 600,
    args: { message_id: 'm1', folder_id: 'Archive' }, preview: { from: 'bruna@example.com', folder: 'Archive' } };
  const { w, load } = open((p) => (p === '/approvals/req_2' ? { status: 200, body: moveReq } : { status: 404, body: {} }));
  await load({ request_id: 'req_2', action: 'edit' });
  const d = w.document;
  assert.ok(d.getElementById('editBox').classList.contains('visible'));
  assert.equal(d.getElementById('bodyEdit').style.display, 'none');
  assert.equal(d.getElementById('body').style.display, '');
  assert.equal(d.getElementById('btnApprove').disabled, true);
});

test('Save keeps the request waiting: it says for how long and the window closes', async () => {
  let rec = REQ;
  const { w, calls, load, tick } = open((p) => {
    if (p === '/approvals/req_1') return { status: 200, body: rec };
    if (p === '/approvals/req_1/save') { rec = { ...rec, saved_at: NOW, expires_at: NOW + 7 * 86400 }; return { status: 200, body: { status: 'pending' } }; }
    return { status: 404, body: { detail: 'no' } };
  });
  await load({ request_id: 'req_1', action: 'show' });
  const d = w.document;
  assert.equal(d.getElementById('btnSave').disabled, false);
  d.getElementById('btnSave').click();
  await tick();
  assert.ok(calls.includes('POST /approvals/req_1/save'));
  assert.ok(!calls.some((c) => c.includes('/approve') || c.includes('/reject')), 'saving decides nothing');
  assert.match(d.getElementById('status').textContent, /7 giorni/);
  assert.match(d.getElementById('state').textContent, /salvata · scade tra 7 giorni/);
  assert.equal(d.getElementById('btnApprove').disabled, false, 'still approvable');
  await tick();
  assert.ok(calls.includes('close'));
});

test('Save is off for a request that is no longer waiting', async () => {
  const { w, load } = open((p) => (p === '/approvals/req_1'
    ? { status: 200, body: { ...REQ, status: 'rejected' } } : { status: 404, body: {} }));
  await load({ request_id: 'req_1', action: 'show' });
  assert.equal(w.document.getElementById('btnSave').disabled, true);
});

test('a request that is gone stays on screen: nothing was decided', async () => {
  const { w, calls, load, tick } = open(() => ({ status: 404, body: { detail: 'Richiesta inesistente' } }));
  await load({ request_id: 'req_9', action: 'approve' });
  await tick();
  assert.ok(!calls.includes('close'));
  assert.match(w.document.getElementById('state').textContent, /non trovata/);
});

test('an old notification: the request is gone and the buttons are off', async () => {
  const { w, load } = open(() => ({ status: 404, body: { detail: 'Richiesta inesistente' } }));
  await load({ request_id: 'req_9', action: 'approve' });
  assert.match(w.document.getElementById('state').textContent, /non trovata/);
  assert.equal(w.document.getElementById('btnApprove').disabled, true);
});

const RULE_REQ = {
  request_id: 'req_r', tool: 'create_rule', status: 'pending', expires_at: NOW + 600,
  editable: false, verified: true, args: { trigger_kind: 'senders', trigger_values: ['mario.rossi@example.com'] },
  preview: { subject: 'Nuova regola AUTO per mario.rossi@example.com', body: 'Account: info@example.com\nMittenti:\n  • mario.rossi@example.com' },
};

test('a rule request cannot be edited, noted or saved, and says it asks Windows Hello', async () => {
  const { w, calls, load, tick } = open((p) => (p === '/approvals/req_r'
    ? { status: 200, body: RULE_REQ } : { status: 404, body: { detail: 'no' } }));
  await load({ request_id: 'req_r', action: 'edit' });
  const d = w.document;
  assert.ok(!d.getElementById('editBox').classList.contains('visible'), 'Edit from the toast opens nothing');
  for (const id of ['btnEdit', 'btnSave', 'btnNote']) {
    assert.equal(d.getElementById(id).disabled, true, id);
  }
  assert.equal(d.getElementById('btnEdit').style.display, 'none');
  assert.equal(d.getElementById('btnSave').style.display, 'none');
  assert.equal(d.getElementById('btnApprove').disabled, false, 'it can still be approved');
  assert.equal(d.getElementById('btnReject').disabled, false, 'and rejected');
  assert.equal(d.getElementById('helloHint').style.display, '');
  assert.match(d.getElementById('helloHint').textContent, /Windows Hello/);
  d.getElementById('btnSave').click();
  d.getElementById('btnEdit').click();
  await tick();
  assert.ok(!calls.some((c) => c.includes('/save') || c.includes('/edit') || c.includes('/amend')));
  assert.ok(!d.getElementById('editBox').classList.contains('visible'));
});

test('an identity change request is fixed like a rule and its Windows Hello line does not say rule', async () => {
  const rec = {
    request_id: 'req_r', tool: 'update_identity', status: 'pending', expires_at: NOW + 600,
    editable: false, verified: true, args: { account_id: 1, changes: { tone: 'Warm' } },
    preview: { action: 'identity_update', subject: 'Change the identity of info@example.com [Tone]', body: 'Tone\n  Before:\n    | Formal\n  After:\n    | Warm', account_id: 1 },
  };
  const { w, calls, load, tick } = open((p) => (p === '/approvals/req_r'
    ? { status: 200, body: rec } : { status: 404, body: { detail: 'no' } }));
  await load({ request_id: 'req_r', action: 'edit' });
  const d = w.document;
  assert.equal(d.getElementById('btnEdit').style.display, 'none');
  assert.equal(d.getElementById('btnSave').style.display, 'none');
  assert.equal(d.getElementById('btnApprove').disabled, false);
  assert.equal(d.getElementById('helloHint').style.display, '');
  assert.match(d.getElementById('helloHint').textContent, /Windows Hello/);
  assert.doesNotMatch(d.getElementById('helloHint').textContent, /regola|rule/i);
  assert.ok(d.getElementById('body').textContent.includes('| Warm'));
  await tick();
  assert.ok(!calls.some((c) => c.includes('/save') || c.includes('/edit') || c.includes('/amend')));
});

test('deleting a rule is not editable either, and has no Windows Hello line', async () => {
  const rec = { ...RULE_REQ, tool: 'delete_rule', verified: false };
  const { w, load } = open((p) => (p === '/approvals/req_r' ? { status: 200, body: rec } : { status: 404, body: {} }));
  await load({ request_id: 'req_r', action: 'show' });
  const d = w.document;
  assert.equal(d.getElementById('btnEdit').disabled, true);
  assert.equal(d.getElementById('helloHint').style.display, 'none');
});

test('a PC file search is fixed, shows its whole text and has no Windows Hello line', async () => {
  const body = 'Words: invoice 2026\nSearches in: C:/Users/mario/Documents\nNo search starts until you approve.';
  const rec = {
    request_id: 'req_f', tool: 'search_files', status: 'pending', expires_at: NOW + 600,
    editable: false, verified: false, args: { query: 'invoice 2026', roots: ['C:/Users/mario/Documents'] },
    preview: { action: 'file_search', subject: 'Search the PC files: «invoice 2026»', body },
  };
  const { w, calls, load, tick } = open((p) => (p === '/approvals/req_f'
    ? { status: 200, body: rec } : { status: 404, body: { detail: 'no' } }));
  await load({ request_id: 'req_f', action: 'edit' });
  const d = w.document;
  assert.equal(d.getElementById('btnEdit').style.display, 'none');
  assert.equal(d.getElementById('btnSave').style.display, 'none');
  assert.equal(d.getElementById('btnApprove').disabled, false, 'it can be approved');
  assert.equal(d.getElementById('btnReject').disabled, false);
  assert.equal(d.getElementById('helloHint').style.display, 'none');
  assert.equal(d.getElementById('body').textContent, body);
  await tick();
  assert.ok(!calls.some((c) => c.includes('/save') || c.includes('/edit') || c.includes('/amend')));
});

test('a mail request keeps Edit and Save, without the Windows Hello line', async () => {
  const { w, load } = open((p) => (p === '/approvals/req_1'
    ? { status: 200, body: { ...REQ, editable: true, verified: false } } : { status: 404, body: {} }));
  await load({ request_id: 'req_1', action: 'show' });
  const d = w.document;
  assert.equal(d.getElementById('btnEdit').disabled, false);
  assert.equal(d.getElementById('btnSave').disabled, false);
  assert.equal(d.getElementById('btnEdit').style.display, '');
  assert.equal(d.getElementById('helloHint').style.display, 'none');
});

// An internet search runs when the request is approved, and the approve call
// waits for it: up to two minutes. The window says so, keeps every button
// off meanwhile and does not read as a failure.
const WEB_REQ = {
  request_id: 'req_w', tool: 'web_search', status: 'pending', expires_at: NOW + 600,
  editable: false, verified: false, args: { question: 'opening hours of the town hall' },
  preview: { action: 'web_search', subject: 'Search the internet: «opening hours of the town hall»',
    body: 'opening hours of the town hall\nThis question is the only thing that leaves the PC: no mail, no files.' },
};

function heldApprove() {
  let release;
  const held = new Promise((r) => { release = r; });
  let rec = WEB_REQ;
  const win = open(async (p) => {
    if (p === '/approvals/req_w') return { status: 200, body: rec };
    if (p === '/approvals/req_w/approve') {
      const answer = await held;
      rec = { ...rec, status: 'executed', execution_outcome: answer.outcome };
      return { status: 200, body: { status: 'executed', ...answer } };
    }
    return { status: 404, body: { detail: 'no' } };
  });
  return { ...win, release };
}

test('approving an internet search shows that it is searching, with every button off, until it returns', async () => {
  const { w, calls, load, tick, release } = heldApprove();
  await load({ request_id: 'req_w', action: 'show' });
  const d = w.document;
  assert.equal(d.getElementById('btnApprove').disabled, false);
  d.getElementById('btnApprove').click();
  await tick();
  assert.ok(calls.includes('POST /approvals/req_w/approve'));
  assert.match(d.getElementById('status').textContent, /Ricerca su internet in corso/);
  assert.doesNotMatch(d.getElementById('status').textContent, /Windows Hello/);
  for (const id of ['btnApprove', 'btnReject', 'btnSave', 'btnEdit', 'btnNote']) {
    assert.equal(d.getElementById(id).disabled, true, `${id} is off while it searches`);
  }
  d.getElementById('note').dispatchEvent(new w.Event('input'));   // a stray event does not turn them on
  assert.equal(d.getElementById('btnApprove').disabled, true);
  assert.equal(d.getElementById('btnReject').disabled, true);
  release({ outcome: 'ok' });
  await tick();
  assert.match(d.getElementById('status').textContent, /ricerca eseguita/);
  assert.match(d.getElementById('state').textContent, /ricerca eseguita/);
  assert.equal(d.getElementById('btnApprove').disabled, true);
});

test('a search that fails says why and leaves the reason on screen', async () => {
  const { w, load, tick, release } = heldApprove();
  await load({ request_id: 'req_w', action: 'show' });
  const d = w.document;
  d.getElementById('btnApprove').click();
  await tick();
  release({ outcome: 'failed', error: 'Claude Code gave no answer.' });
  await tick();
  assert.match(d.getElementById('status').textContent, /ricerca fallita.*Claude Code gave no answer\./);
  assert.match(d.getElementById('state').textContent, /ricerca fallita/);
});

test('a backend still starting: the window says so and loads the request once it answers', async () => {
  // the console's first start after an install: the backend answers ~25s in
  let up = false;
  const { w, calls, load, tick } = open((p) => {
    if (!up) throw new TypeError('Failed to fetch');   // nothing listening yet
    if (p === '/approvals/req_1') return { status: 200, body: REQ };
    return { status: 404, body: { detail: 'no' } };
  }, { GM_LOAD_RETRY_DELAY: 10 });
  const loading = load({ request_id: 'req_1', action: 'show' });
  await tick();
  const d = w.document;
  assert.match(d.getElementById('state').textContent, /GigaMail sta partendo/);
  assert.doesNotMatch(d.getElementById('state').textContent, /non trovata/);
  assert.equal(d.getElementById('btnApprove').disabled, true);
  up = true;
  await loading;
  await tick();
  assert.equal(d.getElementById('to').textContent, 'bruna@example.com');
  assert.equal(d.getElementById('btnApprove').disabled, false);
  assert.ok(calls.filter((c) => c === 'GET /approvals/req_1').length >= 2);
});

test('a backend that never answers: the window does not stay blank, it says what to do', async () => {
  const { w, load } = open(() => new Promise(() => {}),   // accepts, never answers
    { GM_LOAD_TIMEOUT: 10, GM_LOAD_RETRY_DELAY: 5, GM_LOAD_GIVE_UP: 60 });
  await load({ request_id: 'req_1', action: 'show' });
  const d = w.document;
  assert.match(d.getElementById('state').textContent, /GigaMail non risponde/);
  assert.equal(d.getElementById('btnApprove').disabled, true);
});

test('a request the backend does not know is still reported as old, without retrying', async () => {
  const { w, calls, load } = open(() => ({ status: 404, body: { detail: 'no' } }), { GM_LOAD_RETRY_DELAY: 5 });
  await load({ request_id: 'req_1', action: 'show' });
  assert.match(w.document.getElementById('state').textContent, /non trovata/);
  assert.equal(calls.filter((c) => c === 'GET /approvals/req_1').length, 1);
});

test('no timeout of the window cuts the approve call short', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'approval_window_page.js'), 'utf-8');
  assert.doesNotMatch(src, /AbortController|AbortSignal|signal\s*:/);
});

test('a reply that waited shows the new mails of its thread, and Approve stays on', async () => {
  let rec = REQ;
  const thread = {
    checked: true, token: 'tok1',
    new: [{ id: 'n1', from: 'bruna@example.com', from_name: 'Bruna', subject: 'Re: Richiesta informazioni', received: '2026-12-09T10:00:00Z', preview: 'Non serve più, grazie.', own: false }],
    own: [{ id: 's1', from: 'me@example.com', subject: 'Re: Richiesta informazioni', received: '2026-12-09T10:05:00Z', preview: '', own: true }],
  };
  const { w, calls, load, tick } = open((p) => {
    if (p === '/approvals/req_1') return { status: 200, body: rec };
    if (p === '/approvals/req_1/thread') return { status: 200, body: thread };
    if (p === '/approvals/req_1/approve?seen_thread=tok1') { rec = { ...rec, status: 'executed', execution_outcome: 'ok' }; return { status: 200, body: { status: 'executed', outcome: 'ok' } }; }
    return { status: 409, body: { detail: 'thread moved' } };
  });
  await load({ request_id: 'req_1', action: 'show' });
  const d = w.document;
  assert.notEqual(d.getElementById('thread').style.display, 'none');
  assert.match(d.getElementById('threadHead').textContent, /1 mail/);
  assert.match(d.getElementById('threadList').textContent, /Non serve più/, 'shown at once, no click to read');
  assert.match(d.getElementById('threadList').textContent, /Tu —/, 'what you wrote is shown too');
  assert.notEqual(d.getElementById('threadHint').style.display, 'none');
  assert.equal(d.getElementById('btnApprove').disabled, false, 'Approve is not held back');
  d.getElementById('btnApprove').click();
  await tick();
  assert.ok(calls.includes('POST /approvals/req_1/approve?seen_thread=tok1'), 'the approval names the mails shown');
});

test('only your own mails in the thread: shown, Approve stays on', async () => {
  const thread = { checked: true, token: '', new: [], own: [{ id: 's1', subject: 'Re: x', received: '', preview: '', own: true }] };
  const { w, load } = open((p) => {
    if (p === '/approvals/req_1') return { status: 200, body: REQ };
    if (p === '/approvals/req_1/thread') return { status: 200, body: thread };
    return { status: 404, body: { detail: 'no' } };
  });
  await load({ request_id: 'req_1', action: 'show' });
  const d = w.document;
  assert.match(d.getElementById('threadHead').textContent, /hai scritto tu/);
  assert.equal(d.getElementById('threadHint').style.display, 'none');
  assert.equal(d.getElementById('btnApprove').disabled, false);
});

test('a reply approved soon after its draft shows no thread section', async () => {
  const thread = { checked: false, token: '', new: [], own: [] };
  const { w, calls, load, tick } = open((p) => {
    if (p === '/approvals/req_1') return { status: 200, body: REQ };
    if (p === '/approvals/req_1/thread') return { status: 200, body: thread };
    if (p === '/approvals/req_1/approve') return { status: 200, body: { status: 'executed', outcome: 'ok' } };
    return { status: 404, body: { detail: 'no' } };
  });
  await load({ request_id: 'req_1', action: 'show' });
  const d = w.document;
  assert.equal(d.getElementById('thread').style.display, 'none');
  d.getElementById('btnApprove').click();
  await tick();
  assert.ok(calls.includes('POST /approvals/req_1/approve'), 'no token to send');
});

test('a mail the server refused for some recipients says so and stays on screen', async () => {
  let rec = REQ;
  const { w, calls, load, tick } = open((p) => {
    if (p === '/approvals/req_1') return { status: 200, body: rec };
    if (p === '/approvals/req_1/approve') {
      rec = { ...rec, status: 'executed', execution_outcome: 'ok' };
      return { status: 200, body: { status: 'executed', outcome: 'ok', refused: ['anna.bianchi@example.com'] } };
    }
    return { status: 404, body: { detail: 'no' } };
  });
  await load({ request_id: 'req_1', action: 'show' });
  w.document.getElementById('btnApprove').click();
  await tick(); await tick();
  const status = w.document.getElementById('status');
  assert.match(status.textContent, /anna\.bianchi@example\.com/);
  assert.match(status.className, /warn/);
  assert.doesNotMatch(status.textContent, /eseguita|executed/);
  assert.ok(!calls.includes('close'), 'the window stays open to be read');
});

test('opening Edit keeps the request as Save does: the text is not cut off by the minutes', async () => {
  const { w, calls, load, tick } = open((p) => {
    if (p === '/approvals/req_1') return { status: 200, body: REQ };
    if (p === '/approvals/req_1/save') return { status: 200, body: { status: 'pending', saved_at: NOW, expires_at: NOW + 7 * 86400 } };
    return { status: 404, body: { detail: 'no' } };
  });
  await load({ request_id: 'req_1', action: 'show' });
  const d = w.document;
  assert.ok(!calls.includes('POST /approvals/req_1/save'), 'reading a request does not keep it');
  d.getElementById('btnEdit').click();
  d.getElementById('bodyEdit').value = 'Gentile Bruna,\nla consegna è prevista nel 2029.';
  d.getElementById('bodyEdit').dispatchEvent(new w.Event('input'));
  await tick();
  assert.equal(calls.filter((c) => c === 'POST /approvals/req_1/save').length, 1);
  assert.match(d.getElementById('state').textContent, /salvata · scade tra 7 giorni/);
  assert.match(d.getElementById('bodyEdit').value, /2029/, 'the text being written stays');
  assert.equal(d.getElementById('btnApprove').disabled, false);
  assert.ok(!calls.includes('close'), 'the window stays open');
  // leaving the box and opening it again does not save a second time
  d.getElementById('btnEdit').click();
  d.getElementById('btnEdit').click();
  await tick();
  assert.equal(calls.filter((c) => c === 'POST /approvals/req_1/save').length, 1);
});

test('a request already saved is not saved again by Edit, and a refused save changes nothing', async () => {
  const saved = open((p) => (p === '/approvals/req_1'
    ? { status: 200, body: { ...REQ, saved_at: NOW, expires_at: NOW + 3 * 86400 } } : { status: 404, body: {} }));
  await saved.load({ request_id: 'req_1', action: 'edit' });
  assert.ok(!saved.calls.includes('POST /approvals/req_1/save'));

  const refused = open((p) => (p === '/approvals/req_1'
    ? { status: 200, body: REQ } : { status: 409, body: { detail: 'no' } }));
  await refused.load({ request_id: 'req_1', action: 'edit' });
  const d = refused.w.document;
  assert.match(d.getElementById('state').textContent, /in attesa/);
  assert.equal(d.getElementById('status').textContent, '', 'no error on screen');
  assert.ok(d.getElementById('editBox').classList.contains('visible'));
});

test('a request that expired offers its text to copy, as corrected', async () => {
  const { w, load, tick } = open((p) => (p === '/approvals/req_1'
    ? { status: 200, body: { ...REQ, expires_at: Date.now() / 1000 + 0.15 } } : { status: 409, body: { detail: 'no' } }));
  const copied = [];
  Object.defineProperty(w.navigator, 'clipboard', { value: { writeText: async (t) => { copied.push(t); } }, configurable: true });
  await load({ request_id: 'req_1', action: 'edit' });
  const d = w.document;
  assert.equal(d.getElementById('btnCopy').style.display, 'none', 'not while it can still be sent');
  await new Promise((r) => setTimeout(r, 200));
  d.getElementById('bodyEdit').value = 'Gentile Bruna,\nla consegna è prevista nel 2029.\np.s. a presto';
  d.getElementById('bodyEdit').dispatchEvent(new w.Event('input'));
  assert.equal(d.getElementById('btnApprove').disabled, true);
  assert.equal(d.getElementById('btnCopy').style.display, '');
  assert.match(d.getElementById('state').textContent, /scaduta/);
  assert.match(d.getElementById('status').textContent, /Copia il testo/);
  d.getElementById('btnCopy').click();
  await tick();
  assert.deepEqual(copied, ['Gentile Bruna,\nla consegna è prevista nel 2029.\np.s. a presto']);
  assert.match(d.getElementById('status').textContent, /copiato/i);
});

test('the notice is not squeezed by the buttons: it can take a row of its own', () => {
  // With "Copy the text" the row has five buttons: in a narrow window the
  // notice was left a column one word wide.
  const html = fs.readFileSync(path.join(__dirname, '..', 'approval_window.html'), 'utf-8');
  const toolbar = html.match(/\.toolbar\{([^}]*)\}/)[1];
  assert.match(toolbar, /flex-wrap:wrap/);
  assert.match(toolbar, /justify-content:flex-end/, 'the buttons stay on the right when alone on a row');
  assert.match(html.match(/\.status\{([^}]*)\}/)[1], /flex:1 1 \d{3}px/, 'a width under which it wraps');
  assert.match(html, /\.status:empty\{ display:none; \}/, 'no empty row when there is nothing to say');
});

test('an expired request read later offers the text it had; a decided one offers nothing', async () => {
  const gone = open((p) => (p === '/approvals/req_1'
    ? { status: 200, body: { ...REQ, expires_at: NOW - 60, expired: true } } : { status: 404, body: {} }));
  const copied = [];
  Object.defineProperty(gone.w.navigator, 'clipboard', { value: { writeText: async (t) => { copied.push(t); } }, configurable: true });
  await gone.load({ request_id: 'req_1', action: 'show' });
  assert.equal(gone.w.document.getElementById('btnCopy').style.display, '');
  gone.w.document.getElementById('btnCopy').click();
  await gone.tick();
  assert.deepEqual(copied, [REQ.args.body]);

  const rejected = open((p) => (p === '/approvals/req_1'
    ? { status: 200, body: { ...REQ, status: 'rejected' } } : { status: 404, body: {} }));
  await rejected.load({ request_id: 'req_1', action: 'show' });
  assert.equal(rejected.w.document.getElementById('btnCopy').style.display, 'none');
});
