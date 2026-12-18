const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function script(name, globals) {
  const source = fs.readFileSync(path.join(__dirname, '../static/', name), 'utf8');
  vm.runInNewContext(source, globals);
}

function classList(...initial) {
  const values = new Set(initial);
  return {add: name => values.add(name), remove: name => values.delete(name),
    contains: name => values.has(name), toggle: (name, on) => on ? values.add(name) : values.delete(name)};
}

function calendarCard(state, start, end) {
  const released = state === 'CANCELLED' || state === 'RESCHEDULED';
  return {
    dataset: {calendarStatus: state, calendarFrom: start, calendarTo: end},
    style: {}, hidden: false, classList: released ? classList('calendar-card-released') : classList(),
    getBoundingClientRect: () => ({height: 24}),
  };
}

const booked = calendarCard('SCHEDULED', 480, 510);
const cancelled = calendarCard('CANCELLED', 480, 510);
const rescheduled = calendarCard('RESCHEDULED', 480, 510);
const noShow = calendarCard('NO_SHOW', 540, 570);
const offer = calendarCard(undefined, 580, 610);
const calendarCards = [booked, cancelled, rescheduled, noShow, offer];
const lane = {style: {}, querySelectorAll: () => calendarCards.filter(row => !row.hidden)};
const scroller = {scrollTop: 0, scrollLeft: 0};
let onChange;
const checkbox = {
  checked: true,
  addEventListener: (event, fn) => {
    assert.equal(event, 'change');
    onChange = fn;
  },
};
const releaseControl = {hidden: true, querySelector: () => checkbox};
const board = {
  dataset: {fromMinute: 480, toMinute: 1200}, classList: classList(), style: {setProperty() {}},
  querySelector: selector => ({
    '[data-calendar-release-control]': releaseControl, '.calendar-board-scroll': scroller,
  }[selector]),
  querySelectorAll: selector => ({
    '.calendar-lane': [lane], '[data-calendar-card]': calendarCards,
    '[data-calendar-at]': [], '.calendar-shift': [], '[data-calendar-now]': [],
  }[selector]),
};
script('scheduling_calendar.js', {document: {querySelector: () => board}});
assert.equal(releaseControl.hidden, false);
assert.equal(checkbox.checked, false);
assert.equal(lane.style.minInlineSize, '45rem', 'visible overlapping releases get three tracks');
scroller.scrollTop = 260;
scroller.scrollLeft = 150;
checkbox.checked = true;
onChange();
assert.deepEqual(calendarCards.filter(row => row.hidden), [cancelled, rescheduled]);
assert.equal(lane.style.minInlineSize, '15rem', 'hidden cards no longer reserve tracks');
assert.deepEqual(scroller, {scrollTop: 260, scrollLeft: 150});
checkbox.checked = false;
onChange();
assert.ok(calendarCards.every(row => !row.hidden));
assert.equal(lane.style.minInlineSize, '45rem');

const releaseStatus = {textContent: '', hidden: true};
let onEmptyChange;
const emptyCheckbox = {checked: true, addEventListener: (event, fn) => { onEmptyChange = fn; }};
const emptyControl = {hidden: true, querySelector: () => emptyCheckbox};
const emptyBoard = {
  dataset: {fromMinute: 480, toMinute: 1200}, classList: classList(), style: {setProperty() {}},
  querySelector: selector => ({
    '[data-calendar-release-control]': emptyControl,
    '[data-calendar-release-status]': releaseStatus,
    '.calendar-board-scroll': {scrollTop: 0, scrollLeft: 0},
  }[selector]),
  querySelectorAll: selector => ({
    '.calendar-lane': [{style: {}, querySelectorAll: () => [booked]}],
    '[data-calendar-card]': [booked],
    '[data-calendar-at]': [], '.calendar-shift': [], '[data-calendar-now]': [],
  }[selector]),
};
script('scheduling_calendar.js', {document: {querySelector: () => emptyBoard}});
emptyCheckbox.checked = true;
onEmptyChange();
assert.equal(releaseStatus.hidden, false);
assert.equal(releaseStatus.textContent, '当日无已取消或已改期记录');
emptyCheckbox.checked = false;
onEmptyChange();
assert.equal(releaseStatus.hidden, true);
assert.equal(releaseStatus.textContent, '');

const status = {textContent: ''};
const handlers = new Map();
let selections = 0;
const input = {
  value: '',
  addEventListener: (type, listener) => handlers.set(type, listener),
  select() { selections++; },
};
const disclosure = {open: false};
let scrolled = 0;
const barcodeRow = code => ({
  dataset: {barcodeCode: code}, classList: classList(), closest: () => disclosure,
  scrollIntoView: () => { scrolled++; },
});
const part = barcodeRow('  STERILE-B17 ');
const prefix = barcodeRow('STERILE-B170');
const barcode = {
  hidden: true, closest: selector => selector === 'form' ? null : scope,
  querySelector: selector => selector === 'input' ? input : status,
};
const scope = {querySelectorAll: () => [part, prefix]};
let delayed;
script('barcode-focus.js', {
  document: {querySelector: () => barcode}, matchMedia: () => ({matches: true}),
  setTimeout: callback => { delayed = callback; }, clearTimeout() {},
});
function enter(isComposing = false) {
  let prevented = false;
  let stopped = false;
  handlers.get('keydown')({
    key: 'Enter', isComposing,
    preventDefault() { prevented = true; },
    stopPropagation() { stopped = true; },
  });
  assert.ok(prevented && stopped, 'scanner Enter does not submit or trigger another handler');
}
assert.equal(barcode.hidden, false);
input.value = ' sterile-b17 ';
enter();
assert.equal(part.classList.contains('barcode-match'), true);
assert.equal(prefix.classList.contains('barcode-match'), false);
assert.equal(disclosure.open, true);
assert.equal(scrolled, 1);
assert.equal(selections, 1);
input.value = 'b17';
enter();
assert.equal(part.classList.contains('barcode-match'), false, 'partials cannot match');
assert.equal(selections, 1, 'misses preserve manual editing position');
input.value = 'sterile-b170';
enter(true);
assert.equal(prefix.classList.contains('barcode-match'), false, 'IME confirmation does not scan');
handlers.get('input')();
delayed();
assert.equal(prefix.classList.contains('barcode-match'), true);
assert.equal(selections, 1, 'debounced matching never selects while typing');
console.log('Verified read-only canvas filtering, exact normalized scanning and consecutive barcode entry.');
