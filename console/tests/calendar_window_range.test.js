// The calendar window asks for the days of the month on screen, not only
// for today onwards (calendar_window_page.js, "EVENT RANGE").
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const SRC = fs.readFileSync(path.join(__dirname, '..', 'calendar_window_page.js'), 'utf8');

function page() {
  const a = SRC.indexOf('// ── EVENT RANGE ──');
  const b = SRC.indexOf('// ── EVENT RANGE END ──');
  assert.ok(a >= 0 && b > a);
  const calls = [];
  const ctx = vm.createContext({
    Date, Math,
    renderCalendar: () => calls.push('render'),
    loadEvents: () => calls.push('load'),
  });
  vm.runInContext('var _currentYear = 2026, _currentMonth = 2;' + SRC.slice(a, b), ctx);
  return { ctx, calls, run: (code) => vm.runInContext(code, ctx) };
}

const TODAY = new Date(2026, 2, 18, 15, 30);   // 18 March 2026, mid afternoon

test('the month of today is asked from the first day drawn in its grid', () => {
  const { ctx } = page();
  const r = ctx.eventRange(2026, 2, TODAY);
  // 1 March 2026 is a Sunday: the grid starts on Monday 23 February
  assert.equal(r.back, 23, 'back to 23 February: yesterday and last week are there');
  assert.equal(r.ahead, 60, 'and never less than the days the upcoming list reads');
});

test('an earlier month reaches back to it; a later one reaches ahead', () => {
  const { ctx } = page();
  const january = ctx.eventRange(2026, 0, TODAY);
  assert.equal(january.back, 82, 'from 26 December 2025');
  assert.equal(january.ahead, 60);
  const july = ctx.eventRange(2026, 6, TODAY);
  assert.equal(july.back, 0);
  assert.equal(july.ahead, 148, 'to 13 August, the last day the grid can draw');
});

test('a month across a year boundary is counted in days, not in month numbers', () => {
  const { ctx } = page();
  const r = ctx.eventRange(2025, 11, new Date(2026, 0, 5));
  assert.equal(r.back, 41, 'from 25 November 2025 to 5 January 2026');
});

test('a month years away asks no more than the limit', () => {
  const { ctx } = page();
  assert.equal(ctx.eventRange(2020, 0, TODAY).back, 400);
  assert.equal(ctx.eventRange(2035, 0, TODAY).ahead, 400);
});

test('another month is drawn from what is loaded, or asked for when it is not covered', () => {
  const { calls, run } = page();
  run('showMonth()');
  assert.deepEqual(calls, ['load'], 'nothing loaded yet');

  run('_loadedRange = eventRange(_currentYear, _currentMonth); showMonth()');
  assert.deepEqual(calls, ['load', 'render'], 'the same month again costs nothing');

  run('_currentMonth = 0; showMonth()');
  assert.deepEqual(calls, ['load', 'render', 'load'], 'an earlier month is asked for');

  run('_loadedRange = eventRange(_currentYear, _currentMonth); _currentMonth = 2; showMonth()');
  assert.deepEqual(calls, ['load', 'render', 'load', 'render'], 'back to today: already covered');
});

test('the window asks the backend for that range, and the month buttons go through it', () => {
  const load = SRC.match(/^async function loadEvents\(\) \{[\s\S]*?^\}/m)[0];
  assert.match(load, /eventRange\(_currentYear, _currentMonth\)/);
  assert.match(load, /\/calendar\?days=\$\{want\.ahead\}&days_back=\$\{want\.back\}/);
  assert.match(load, /_loadedRange = want;/);
  assert.match(load, /_loadedRange = null;/, 'a failed load is not taken for a loaded range');
  assert.doesNotMatch(SRC, /calendar\?days=60/);
  for (const id of ['btnPrevMonth', 'btnNextMonth', 'btnToday']) {
    const handler = SRC.slice(SRC.indexOf(`getElementById('${id}')`)).split('});')[0];
    assert.match(handler, /showMonth\(\);/, id);
  }
});
