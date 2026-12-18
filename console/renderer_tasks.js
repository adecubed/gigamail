// renderer_tasks.js — today's board: a kanban of the user's to-dos and of
// the mails still waiting for an answer (backend: core/tasks.py, routes
// /tasks). Cards are written from one quick field in free text ("call Mario
// tomorrow at 10"): the backend reads day, time and priority, the user fixes
// the card after. The reminders come from main.js (GET /tasks/tick every
// minute); the morning one opens the brief here, with the same field.
//
// The pure parts are in window.TasksView, covered by tests/tasks_view.test.js.

const TasksView = (() => {
  const COLUMNS = ['todo', 'doing', 'done', 'reply'];

  function todayIso(now) {
    const d = now || new Date();
    const p = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
  }

  /** Which column a card goes to: the open mails to answer have their own,
   *  cards of a later day go under "Later". */
  function columnOf(task, today) {
    if (task.status === 'done') return 'done';
    if (task.status === 'doing') return 'doing';
    if ((task.due_date || today) > today) return 'later';
    return task.kind === 'reply' ? 'reply' : 'todo';
  }

  /** Most urgent first: late, important, with a time (earliest), oldest. */
  function compare(a, b, today) {
    const key = (t) => [
      (t.due_date || today) < today ? 0 : 1,
      t.priority ? 0 : 1,
      t.due_time || '99:99',
      t.position || 0,
      t.id,
    ];
    const ka = key(a), kb = key(b);
    for (let i = 0; i < ka.length; i++) {
      if (ka[i] < kb[i]) return -1;
      if (ka[i] > kb[i]) return 1;
    }
    return 0;
  }

  function group(tasks, today) {
    const out = { todo: [], doing: [], done: [], reply: [], later: [] };
    for (const t of tasks || []) out[columnOf(t, today)].push(t);
    for (const k of Object.keys(out)) out[k].sort((a, b) => compare(a, b, today));
    return out;
  }

  function whenText(task, today) {
    const parts = [];
    if (task.due_date && task.due_date !== today) {
      const late = task.due_date < today;
      parts.push(late ? T('tasks_late', 'in ritardo') + ' · ' + task.due_date : task.due_date);
    }
    if (task.due_time) parts.push(task.due_time);
    return parts.join(' · ');
  }

  function addDays(iso, n) {
    const [y, m, d] = String(iso).split('-').map(Number);
    return todayIso(new Date(y, m - 1, d + n));
  }

  /** The quick choices of "Move": tomorrow, and next Monday unless that is
   *  tomorrow. Any other day comes from the date field beside them. */
  function moveOptions(today) {
    const [y, m, d] = String(today).split('-').map(Number);
    const toMonday = ((8 - new Date(y, m - 1, d).getDay()) % 7) || 7;
    const out = [{ key: 'tomorrow', date: addDays(today, 1) }];
    if (toMonday > 1) out.push({ key: 'monday', date: addDays(today, toMonday) });
    return out;
  }

  const MOVE_KEYS = {
    tomorrow: ['tasks_move_tomorrow', 'Domani'],
    monday: ['tasks_move_monday', 'Lunedì'],
  };

  /** The row a card opens under its buttons for "Move". */
  function moveHtml(today) {
    const label = T('tasks_move_other', 'Altro giorno');
    return `<div class="tk-move">${moveOptions(today).map((o) =>
      `<button class="chip-btn tk-act" data-act="move-to" data-date="${esc(o.date)}">${esc(T(MOVE_KEYS[o.key][0], MOVE_KEYS[o.key][1]))}</button>`).join('')}
      <input type="date" class="tk-input tk-move-day" title="${esc(label)}" aria-label="${esc(label)}"/></div>`;
  }

  const SOURCE_KEYS = {
    agent: ['tasks_src_agent', 'agente'],
    telegram: ['tasks_src_telegram', 'Telegram'],
    gigamail: ['tasks_src_gigamail', 'GigaMail'],
    followup: ['tasks_src_followup', 'follow-up'],
  };

  /** One card. Every text comes from the user, a mail or the agent: escaped. */
  function cardHtml(task, today, opts) {
    const o = opts || {};
    const done = task.status === 'done';
    const when = whenText(task, today);
    const src = SOURCE_KEYS[task.source];
    const mail = task.kind === 'reply' || task.message_id;
    const icon = (name) => (typeof GMIcons !== 'undefined' ? GMIcons.svg(name, 13) : '');
    const btn = (act, label, extra) =>
      `<button class="chip-btn tk-act${extra ? ' ' + extra : ''}" data-act="${act}" title="${esc(label)}">${label}</button>`;
    let actions;
    if (task.proposed) {
      actions = btn('keep', T('tasks_keep', 'Tieni')) + btn('delete', T('tasks_discard', 'Scarta'), 'danger');
    } else if (done) {
      actions = btn('undo', T('tasks_undo', 'Riapri'));
    } else {
      actions = btn('done', icon('check') + ' ' + T('tasks_done_btn', 'Fatto'))
        + (o.propose ? btn('agent', icon('sparkles') + ' ' + (task.kind === 'reply'
          ? T('tasks_agent_reply', 'Prepara risposta') : T('tasks_agent_help', "Chiedi all'agente"))) : '')
        + (mail && task.account_id != null ? btn('open-mail', icon('mail') + ' ' + T('tasks_open_mail', 'Apri mail')) : '')
        + btn('move', icon('calendar') + ' ' + T('tasks_move', 'Sposta'));
    }
    return `
      <div class="tk-card${task.priority ? ' important' : ''}${task.proposed ? ' proposed' : ''}${done ? ' is-done' : ''}"
           draggable="true" data-id="${esc(task.id)}">
        <div class="tk-title" data-act="edit">${task.priority ? '<span class="tk-prio">!</span> ' : ''}${esc(task.title)}</div>
        ${task.kind === 'reply' && task.mail_from ? `<div class="tk-meta">${icon('mail')} ${esc(task.mail_from)}</div>` : ''}
        <div class="tk-meta">
          ${when ? `<span class="tk-when">${icon('clock')} ${esc(when)}</span>` : ''}
          ${src ? `<span class="tk-src">${esc(T(src[0], src[1]))}</span>` : ''}
          ${task.proposed ? `<span class="tk-src warn">${esc(T('tasks_proposed', 'proposta'))}</span>` : ''}
        </div>
        ${task.notes ? `<div class="tk-notes">${esc(task.notes)}</div>` : ''}
        <div class="tk-actions">${actions}
          ${task.proposed ? '' : `<button class="icon-btn-sm tk-del" data-act="delete" title="${esc(T('delete', 'Elimina'))}">${icon('trash')}</button>`}
        </div>
      </div>`;
  }

  /** The morning popup: the day's cards, the mails to answer, and the field
   *  to add more. */
  function briefHtml(tick) {
    const tasks = (tick && tick.tasks) || [];
    const replies = (tick && tick.replies) || [];
    const line = (t) => `<li>${t.due_time ? `<b>${esc(t.due_time)}</b> ` : ''}${esc(t.title)}${t.priority ? ' <span class="tk-prio">!</span>' : ''}</li>`;
    return `
    <div class="modal" style="max-width:460px">
      <div class="modal-hdr">
        <span class="modal-title">${esc(T('tasks_morning_title', 'Buongiorno!'))}</span>
        <button class="icon-btn" data-act="close" title="${esc(T('close', 'Chiudi'))}">${typeof GMIcons !== 'undefined' ? GMIcons.svg('x', 16) : '×'}</button>
      </div>
      <div class="modal-body">
        <div class="field-label">${esc(tasks.length ? T('tasks_morning_today', 'Oggi hai da fare') : T('tasks_morning_empty', 'Per oggi non hai ancora niente in lista.'))}</div>
        ${tasks.length ? `<ul class="tk-brief">${tasks.map(line).join('')}</ul>` : ''}
        ${replies.length ? `<div class="field-label">${esc(T('tasks_morning_replies', 'Mail a cui rispondere'))}: ${replies.length}</div>
          <ul class="tk-brief">${replies.slice(0, 5).map(line).join('')}</ul>` : ''}
        <label class="field-label" for="tasksBriefInput">${esc(T('tasks_morning_add', 'Vuoi aggiungere qualcosa?'))}</label>
        <input type="text" id="tasksBriefInput" class="tk-input" placeholder="${esc(T('tasks_quick_ph', 'Es. chiamare Mario domani alle 10'))}"/>
      </div>
      <div class="modal-ftr">
        <span class="ob-spacer" style="flex:1"></span>
        <button class="chip-btn" data-act="board">${esc(T('tasks_open_board', 'Apri la lista'))}</button>
        <button class="compose-btn ob-cta-inline" data-act="add">${esc(T('tasks_add', 'Aggiungi'))}</button>
      </div>
    </div>`;
  }

  /** What the agent bar receives for "Ask the agent": the card, in the
   *  user's language, as if they had typed it. */
  function agentPrompt(task) {
    // The subject and the sender are written by whoever sent the mail: they
    // go in as quoted text only. One pass with a function, so that a "$&"
    // or a "{f}" inside them is not read as part of the template, and no
    // double quote of theirs can close ours.
    const quoted = (v) => String(v || '').replace(/["“”«»]/g, "'");
    const fill = (template, values) => template.replace(/\{([sft])\}/g, (_, k) => quoted(values[k]));
    if (task.kind === 'reply') {
      return fill(T('tasks_agent_reply_prompt', 'Prepara la risposta a questa mail che aspetta da me: "{s}" ({f}).'),
        { s: task.mail_subject || task.title, f: task.mail_from });
    }
    return fill(T('tasks_agent_help_prompt', 'Ho questa cosa da fare: "{t}". Come mi puoi aiutare con quello che hai (mail, calendario, file)? Proponi, e non inviare niente senza la mia approvazione.'),
      { t: task.title });
  }

  /** The mail a card's question is about, for the agent bar; null for a
   *  card with no mail behind it. */
  function agentMail(task) {
    if (!task.message_id || task.account_id == null) return null;
    return { id: task.message_id, account_id: task.account_id,
      subject: task.mail_subject || task.title || '' };
  }

  return { COLUMNS, todayIso, columnOf, compare, group, whenText, moveOptions, moveHtml, cardHtml, briefHtml, agentPrompt, agentMail };
})();
if (typeof window !== 'undefined') window.TasksView = TasksView;

(function () {
  if (typeof document === 'undefined' || !document.getElementById('view-tasks')) return;
  const API = () => window.GIGAMAIL_API || 'http://127.0.0.1:8002';
  let state = { tasks: [], settings: {} };

  async function call(path, opts) {
    const o = opts || {};
    const r = await fetch(API() + path, {
      method: o.method || 'GET',
      headers: { 'Content-Type': 'application/json' },
      body: o.body ? JSON.stringify(o.body) : undefined,
    });
    let data = null;
    try { data = await r.json(); } catch (_) { /* no body */ }
    if (!r.ok) throw new Error((data && data.detail) || `HTTP ${r.status}`);
    return data;
  }

  function toast(msg, kind) { if (typeof showToast === 'function') showToast(msg, kind); }

  // ── view ────────────────────────────────────────────────────────────────
  function showView() {
    document.querySelectorAll('.view').forEach((v) => v.classList.remove('active'));
    byId('view-tasks').classList.add('active');
    document.querySelectorAll('.s-item').forEach((i) => i.classList.remove('active'));
    byId('btnShowTasks')?.classList.add('active');
    load();
    setTimeout(() => byId('tasksQuickInput')?.focus(), 50);
  }

  function leaveView() {
    const v = byId('view-tasks');
    if (v && v.classList.contains('active')) {
      v.classList.remove('active');
      byId('view-mail')?.classList.add('active');
      byId('btnShowTasks')?.classList.remove('active');
    }
  }

  async function load() {
    try {
      // opened=1: the user is looking at the board, GigaMail keeps it from now on
      state = await call('/tasks?opened=1');
    } catch (e) {
      toast(T('tasks_load_error', 'Lista non caricata') + `: ${e.message || e}`);
      return;
    }
    render();
  }

  function render() {
    const today = TasksView.todayIso();
    const propose = (state.settings || {}).initiative !== 'remind';
    const g = TasksView.group(state.tasks, today);
    for (const col of [...TasksView.COLUMNS, 'later']) {
      const host = byId('tasksCol-' + col);
      if (!host) continue;
      host.innerHTML = g[col].map((t) => TasksView.cardHtml(t, today, { propose })).join('')
        || `<div class="tk-empty">${esc(T('tasks_col_empty', 'Niente qui.'))}</div>`;
      const count = byId('tasksCount-' + col);
      if (count) count.textContent = g[col].length ? String(g[col].length) : '';
    }
    byId('tasksLaterWrap').hidden = g.later.length === 0;
    const badge = byId('tasksBadge');
    const open = g.todo.length + g.reply.filter((t) => !t.proposed).length;
    if (badge) { badge.textContent = open ? String(open) : ''; badge.hidden = !open; }
  }

  const byIdTask = (id) => state.tasks.find((t) => String(t.id) === String(id));

  async function change(id, body) {
    try { await call(`/tasks/${encodeURIComponent(id)}`, { method: 'PATCH', body }); }
    catch (e) { toast(T('error', 'Errore') + `: ${e.message || e}`); }
    await load();
  }

  async function addFromText(text) {
    const t = String(text || '').trim();
    if (!t) return null;
    try {
      const card = await call('/tasks', { method: 'POST', body: { text: t } });
      await load();
      return card;
    } catch (e) { toast(T('error', 'Errore') + `: ${e.message || e}`); return null; }
  }

  // ── card actions ────────────────────────────────────────────────────────
  async function onAction(ev) {
    const el = ev.target.closest('[data-act]');
    const card = ev.target.closest('.tk-card');
    if (!el || !card) return;
    const id = card.dataset.id;
    const task = byIdTask(id);
    switch (el.dataset.act) {
      case 'done': return change(id, { status: 'done' });
      case 'undo': return change(id, { status: 'todo' });
      case 'keep':
        try { await call(`/tasks/${encodeURIComponent(id)}/confirm`, { method: 'POST' }); } catch (e) { toast(String(e.message || e)); }
        return load();
      case 'delete':
        if (task && !task.proposed && !(await GMDialog.confirm(T('tasks_delete_confirm', 'Eliminare questa card?'), { danger: true }))) return;
        try { await call(`/tasks/${encodeURIComponent(id)}`, { method: 'DELETE' }); } catch (e) { toast(String(e.message || e)); }
        return load();
      case 'edit': return task && openEditor(task);
      case 'agent': return task && askAgent(task);
      case 'open-mail': return task && openMailOf(task);
      case 'move': return toggleMove(card);
      case 'move-to': return task && moveTo(task, el.dataset.date);
    }
  }

  // ── move to another day ─────────────────────────────────────────────────
  function toggleMove(card) {
    const open = card.querySelector('.tk-move');
    if (open) { open.remove(); return; }
    card.insertAdjacentHTML('beforeend', TasksView.moveHtml(TasksView.todayIso()));
  }

  async function moveTo(task, date) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(String(date || ''))) return;
    const body = { due_date: date };
    // a card being worked on that goes to a later day leaves "In progress"
    if (task.status === 'doing' && date > TasksView.todayIso()) body.status = 'todo';
    await change(task.id, body);
    toast(T('tasks_moved', 'Spostata al {d}').replace('{d}', date), 'success');
  }

  /** The date field of "Move": the day picked there. */
  function onMoveDay(ev) {
    const input = ev.target;
    if (!input.classList || !input.classList.contains('tk-move-day')) return;
    const card = input.closest('.tk-card');
    const task = card && byIdTask(card.dataset.id);
    if (task) moveTo(task, input.value);
  }

  // The agent bar is one: it sits under the open mail, and under the board
  // while the board is in front, with its thread and what is being typed.
  function placeAgentBar() {
    const bar = byId('agentBar');
    const view = byId('view-tasks');
    if (!bar || !view) return;
    const home = view.classList.contains('active') ? view.querySelector('.auto-wrap') : byId('detailCol');
    if (home && bar.parentElement !== home) home.appendChild(bar);
    if (window.AgentBar && window.AgentBar.refresh) window.AgentBar.refresh();
  }

  function askAgent(task) {
    // The question goes out with the card's own mail and account, not with
    // the mail that happens to be open in the pane (a plain to-do: with none).
    // Sent at once: a question left in the box at the bottom of the board,
    // waiting for Enter, looked like a button that did nothing.
    if (window.AgentBar) window.AgentBar.askNow(TasksView.agentPrompt(task), TasksView.agentMail(task));
  }

  function openMailOf(task) {
    if (window.electronAPI?.openMailWindow) {
      window.electronAPI.openMailWindow({ id: task.message_id, account_id: task.account_id });
    }
  }

  // ── drag and drop between columns ───────────────────────────────────────
  function bindDrag() {
    const board = byId('tasksBoard');
    // cards start from the columns and from "Later" (dropped on a column,
    // a later card comes to today)
    for (const from of [board, byId('tasksLater')]) {
      from.addEventListener('dragstart', (ev) => {
        const card = ev.target.closest && ev.target.closest('.tk-card');
        if (!card) return;
        ev.dataTransfer.setData('text/plain', card.dataset.id);
        ev.dataTransfer.effectAllowed = 'move';
        card.classList.add('dragging');
      });
      from.addEventListener('dragend', (ev) => ev.target.classList?.remove('dragging'));
    }
    board.querySelectorAll('.tk-col').forEach((col) => {
      col.addEventListener('dragover', (ev) => { ev.preventDefault(); col.classList.add('over'); });
      col.addEventListener('dragleave', () => col.classList.remove('over'));
      col.addEventListener('drop', (ev) => {
        ev.preventDefault();
        col.classList.remove('over');
        const id = ev.dataTransfer.getData('text/plain');
        const task = byIdTask(id);
        if (!task) return;
        const target = col.dataset.col;
        // "To answer" holds mails: a plain to-do dropped there goes back to "To do"
        const status = target === 'reply' ? 'todo' : target;
        const today = TasksView.todayIso();
        const later = (task.due_date || today) > today;
        if (status === task.status && !later) return;
        change(id, { status, due_date: today });
      });
    });
  }

  // ── editor ──────────────────────────────────────────────────────────────
  function openEditor(task) {
    byId('tasksEditor')?.remove();
    const ov = document.createElement('div');
    ov.id = 'tasksEditor';
    ov.className = 'overlay';
    ov.innerHTML = `
      <div class="modal" style="max-width:440px">
        <div class="modal-hdr"><span class="modal-title">${esc(T('tasks_edit', 'Modifica card'))}</span></div>
        <div class="modal-body">
          <label class="field-label">${esc(T('tasks_f_title', 'Cosa'))}</label>
          <input type="text" class="tk-input" id="tkTitle" value="${esc(task.title)}"/>
          <div style="display:flex;gap:8px">
            <div style="flex:1"><label class="field-label">${esc(T('tasks_f_day', 'Giorno'))}</label>
              <input type="date" class="tk-input" id="tkDay" value="${esc(task.due_date || '')}"/></div>
            <div style="flex:1"><label class="field-label">${esc(T('tasks_f_time', 'Ora'))}</label>
              <input type="time" class="tk-input" id="tkTime" value="${esc(task.due_time || '')}"/></div>
          </div>
          <label class="tk-check"><input type="checkbox" id="tkPrio" ${task.priority ? 'checked' : ''}/> ${esc(T('tasks_f_prio', 'Importante'))}</label>
          <label class="field-label">${esc(T('tasks_f_notes', 'Note'))}</label>
          <textarea class="tk-input" id="tkNotes" rows="3">${esc(task.notes || '')}</textarea>
        </div>
        <div class="modal-ftr"><span style="flex:1"></span>
          <button class="chip-btn" data-act="close">${esc(T('cancel', 'Annulla'))}</button>
          <button class="compose-btn ob-cta-inline" data-act="save">${esc(T('save', 'Salva'))}</button>
        </div>
      </div>`;
    document.body.appendChild(ov);
    const close = () => ov.remove();
    ov.addEventListener('mousedown', (e) => { if (e.target === ov) close(); });
    ov.querySelector('[data-act="close"]').addEventListener('click', close);
    ov.querySelector('[data-act="save"]').addEventListener('click', async () => {
      const time = byId('tkTime').value;
      await change(task.id, {
        title: byId('tkTitle').value, due_date: byId('tkDay').value || undefined,
        due_time: time || undefined, clear_time: !time,
        priority: byId('tkPrio').checked ? 1 : 0, notes: byId('tkNotes').value,
      });
      close();
    });
    byId('tkTitle').focus();
  }

  // ── settings ────────────────────────────────────────────────────────────
  function openSettings() {
    const s = state.settings || {};
    byId('tasksSettings')?.remove();
    const ov = document.createElement('div');
    ov.id = 'tasksSettings';
    ov.className = 'overlay';
    const opt = (v, label, cur) => `<option value="${v}" ${String(cur) === String(v) ? 'selected' : ''}>${esc(label)}</option>`;
    ov.innerHTML = `
      <div class="modal" style="max-width:440px">
        <div class="modal-hdr"><span class="modal-title">${esc(T('tasks_settings', 'Promemoria'))}</span></div>
        <div class="modal-body">
          <label class="tk-check"><input type="checkbox" id="tsEnabled" ${s.enabled !== false ? 'checked' : ''}/> ${esc(T('tasks_s_enabled', 'Buongiorno e promemoria attivi'))}</label>
          <div style="display:flex;gap:8px">
            <div style="flex:1"><label class="field-label">${esc(T('tasks_s_morning', 'Buongiorno alle'))}</label>
              <input type="time" class="tk-input" id="tsMorning" value="${esc(s.morning_time || '09:00')}"/></div>
            <div style="flex:1"><label class="field-label">${esc(T('tasks_s_evening', 'Niente promemoria dopo'))}</label>
              <input type="time" class="tk-input" id="tsEvening" value="${esc(s.evening_time || '19:00')}"/></div>
          </div>
          <label class="field-label">${esc(T('tasks_s_interval', 'Ricordami cosa resta'))}</label>
          <select class="account-select" id="tsInterval">
            ${opt(0, T('tasks_s_never', 'mai'), s.interval_minutes)}${opt(60, T('tasks_s_1h', 'ogni ora'), s.interval_minutes)}
            ${opt(120, T('tasks_s_2h', 'ogni 2 ore'), s.interval_minutes)}${opt(240, T('tasks_s_4h', 'ogni 4 ore'), s.interval_minutes)}
          </select>
          <label class="field-label">${esc(T('tasks_s_initiative', "Cosa fa l'agente"))}</label>
          <select class="account-select" id="tsInitiative">
            ${opt('remind', T('tasks_s_remind', 'Solo ricordare'), s.initiative)}
            ${opt('propose', T('tasks_s_propose', 'Ricordare e proporre come aiutarti'), s.initiative)}
          </select>
          <label class="tk-check"><input type="checkbox" id="tsTelegram" ${s.telegram ? 'checked' : ''}/> ${esc(T('tasks_s_telegram', 'Anche su Telegram'))}</label>
          <label class="tk-check"><input type="checkbox" id="tsBackground" ${s.background !== false ? 'checked' : ''}/> ${esc(T('tasks_s_background', 'Promemoria anche con la console chiusa'))}</label>
          <label class="tk-check"><input type="checkbox" id="tsFollowups" ${s.followups !== false ? 'checked' : ''}/> ${esc(T('tasks_s_followups', 'I follow-up delle mail inviate diventano card'))}</label>
          <div class="hint">${esc(T('tasks_s_hint', "Su Telegram puoi anche aggiungere: /todo chiamare Mario domani alle 10. Con la console chiusa i promemoria arrivano come notifica (e su Telegram) finché GigaMail lavora in background. L'agente non invia niente senza la tua approvazione."))}</div>
        </div>
        <div class="modal-ftr"><span style="flex:1"></span>
          <button class="chip-btn" data-act="close">${esc(T('cancel', 'Annulla'))}</button>
          <button class="compose-btn ob-cta-inline" data-act="save">${esc(T('save', 'Salva'))}</button>
        </div>
      </div>`;
    document.body.appendChild(ov);
    const close = () => ov.remove();
    ov.addEventListener('mousedown', (e) => { if (e.target === ov) close(); });
    ov.querySelector('[data-act="close"]').addEventListener('click', close);
    ov.querySelector('[data-act="save"]').addEventListener('click', async () => {
      try {
        state.settings = await call('/tasks/settings', { method: 'POST', body: {
          enabled: byId('tsEnabled').checked, morning_time: byId('tsMorning').value,
          evening_time: byId('tsEvening').value, interval_minutes: parseInt(byId('tsInterval').value, 10),
          initiative: byId('tsInitiative').value, telegram: byId('tsTelegram').checked,
          background: byId('tsBackground').checked, followups: byId('tsFollowups').checked,
        } });
        close();
        render();
      } catch (e) { toast(T('error', 'Errore') + `: ${e.message || e}`); }
    });
  }

  // ── morning popup (asked by main.js) ────────────────────────────────────
  function showBrief(tick) {
    byId('tasksBrief')?.remove();
    const ov = document.createElement('div');
    ov.id = 'tasksBrief';
    ov.className = 'overlay';
    ov.innerHTML = TasksView.briefHtml(tick);
    document.body.appendChild(ov);
    const input = byId('tasksBriefInput');
    const close = () => ov.remove();
    const add = async () => {
      if (await addFromText(input.value)) {
        toast(T('tasks_added', 'Aggiunto'), 'success');
        input.value = '';
        input.focus();
      }
    };
    ov.querySelector('[data-act="close"]').addEventListener('click', close);
    ov.querySelector('[data-act="add"]').addEventListener('click', add);
    ov.querySelector('[data-act="board"]').addEventListener('click', () => { close(); showView(); });
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); add(); } });
    input.focus();
  }

  /** "Add to today" on an open mail (renderer_mail.js). */
  async function addFromMail(m) {
    try {
      await call('/tasks', { method: 'POST', body: {
        account_id: m.account_id, message_id: m.message_id,
        mail_subject: m.subject || T('no_subject', '(nessun oggetto)'), mail_from: m.from || null,
      } });
      toast(T('tasks_added_mail', 'Aggiunta alle cose da fare di oggi'), 'success');
      if (byId('view-tasks').classList.contains('active')) load(); else refreshBadge();
    } catch (e) { toast(T('error', 'Errore') + `: ${e.message || e}`); }
  }

  async function refreshBadge() {
    try { state = await call('/tasks'); render(); } catch (_) { /* backend not ready yet */ }
  }

  function init() {
    byId('btnShowTasks')?.addEventListener('click', showView);
    document.querySelectorAll('.sidebar .s-item').forEach((item) => {
      if (!['btnShowTasks', 'langSwitch', 'themeSwitch', 'accentSwitch'].includes(item.id)) {
        item.addEventListener('click', leaveView, true);
      }
    });
    byId('tasksBoard').addEventListener('click', onAction);
    byId('tasksLater').addEventListener('click', onAction);
    byId('tasksBoard').addEventListener('change', onMoveDay);
    byId('tasksLater').addEventListener('change', onMoveDay);
    byId('btnTasksSettings')?.addEventListener('click', openSettings);
    byId('btnTasksRefresh')?.addEventListener('click', load);
    const quick = byId('tasksQuickInput');
    const addQuick = async () => { if (await addFromText(quick.value)) quick.value = ''; };
    quick.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); addQuick(); } });
    byId('btnTasksAdd')?.addEventListener('click', addQuick);
    bindDrag();
    // whoever shows or hides the board (the sidebar, main.js, another view)
    new MutationObserver(placeAgentBar).observe(byId('view-tasks'), { attributes: true, attributeFilter: ['class'] });
    placeAgentBar();
    // the agent can add, move and close cards: after each of its answers
    // the board (or, from another view, its badge) shows them
    document.addEventListener('agent-answered', () => {
      if (byId('view-tasks').classList.contains('active')) load(); else refreshBadge();
    });
    if (window.electronAPI?.onTasksBrief) window.electronAPI.onTasksBrief(showBrief);
    if (window.electronAPI?.onShowTasks) window.electronAPI.onShowTasks(showView);
    setTimeout(refreshBadge, 3000);
  }

  window.TasksBoard = { addFromMail, showView, showBrief, reload: load };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
