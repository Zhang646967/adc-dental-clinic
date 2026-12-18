/* The server supplies clinic-scoped records and a readable no-script list. */
(() => {
  'use strict';

  const board = document.querySelector('[data-calendar-board]');
  if (!board) return;

  const first = Number(board.dataset.fromMinute);
  const last = Number(board.dataset.toMinute);
  const minuteSize = 3.3;
  const topOf = minute => (minute - first) * minuteSize;
  const lanes = [...board.querySelectorAll('.calendar-lane')];
  const cards = [...board.querySelectorAll('[data-calendar-card]')];

  function setIntervalPosition(node) {
    const top = topOf(Number(node.dataset.calendarFrom));
    const end = topOf(Number(node.dataset.calendarTo));
    node.style.insetBlockStart = top + 'px';
    node.style.blockSize = Math.max(1, end - top) + 'px';
  }

  // Nearby short visits and released bookings are given separate tracks
  // when their readable cards would overlap each other at the same time.
  function planTracks(lane) {
    const visibleCards = [...lane.querySelectorAll('[data-calendar-card]:not([hidden])')];
    visibleCards.sort((left, right) => Number(left.dataset.calendarFrom) - Number(right.dataset.calendarFrom));
    const ends = [];
    const placements = visibleCards.map(card => {
      const start = topOf(Number(card.dataset.calendarFrom));
      const end = Math.max(topOf(Number(card.dataset.calendarTo)), start + card.getBoundingClientRect().height + 3);
      let track = ends.findIndex(time => time <= start);
      if (track < 0) track = ends.length;
      ends[track] = end;
      return {card, track, start, end};
    });
    return {lane, placements, columnCount: Math.max(1, ends.length)};
  }

  board.style.setProperty('--calendar-tick-spacing', (30 * minuteSize) + 'px');
  for (const tick of board.querySelectorAll('[data-calendar-at]')) {
    tick.style.insetBlockStart = topOf(Number(tick.dataset.calendarAt)) + 'px';
  }
  board.querySelectorAll('.calendar-shift').forEach(setIntervalPosition);
  function layoutCards() {
    // Measure at the narrowest track width, including wrapped labels. Prior
    // track widths and minimum heights must not affect a filtered layout.
    board.classList.remove('calendar-board-positioned');
    board.classList.add('calendar-board-measuring');
    for (const card of cards) {
      card.style.inlineSize = '';
      card.style.minBlockSize = '';
    }
    const plans = lanes.map(planTracks);
    const height = plans.reduce((maximum, plan) =>
      plan.placements.reduce((end, entry) => Math.max(end, entry.end), maximum), topOf(last));
    board.style.setProperty('--calendar-height', (height + 24) + 'px');
    for (const {lane, placements, columnCount} of plans) {
      lane.style.minInlineSize = (columnCount * 15) + 'rem';
      for (const {card, track, start, end} of placements) {
        card.style.insetInlineStart = (track * 100 / columnCount) + '%';
        card.style.inlineSize = 'calc(' + (100 / columnCount) + '% - .25rem)';
        card.style.insetBlockStart = start + 'px';
        card.style.minBlockSize = (end - start - 3) + 'px';
      }
    }
    board.classList.remove('calendar-board-measuring');
    board.classList.add('calendar-board-positioned');
    return plans;
  }

  const plans = layoutCards();
  const releaseControl = board.querySelector('[data-calendar-release-control]');
  const releaseStatus = board.querySelector('[data-calendar-release-status]');
  const scroller = board.querySelector('.calendar-board-scroll');
  const hideReleased = releaseControl?.querySelector('[data-calendar-hide-released]');
  if (hideReleased) {
    const releasedCards = cards.filter(card => card.classList.contains('calendar-card-released'));
    hideReleased.checked = false;
    hideReleased.addEventListener('change', () => {
      const top = scroller.scrollTop;
      const left = scroller.scrollLeft;
      for (const card of releasedCards) card.hidden = hideReleased.checked;
      if (releaseStatus) {
        if (!hideReleased.checked) {
          releaseStatus.textContent = '';
          releaseStatus.hidden = true;
        } else if (releasedCards.length === 0) {
          releaseStatus.textContent = '当日无已取消或已改期记录';
          releaseStatus.hidden = false;
        } else {
          releaseStatus.textContent = '已隐藏 ' + releasedCards.length + ' 条已取消／已改期记录';
          releaseStatus.hidden = false;
        }
      }
      layoutCards();
      scroller.scrollTop = top;
      scroller.scrollLeft = left;
    });
    releaseControl.hidden = false;
  }

  const firstAppointment = plans.flatMap(plan => plan.placements).reduce((top, entry) => Math.min(top, entry.start), Infinity);
  const clock = [...board.querySelectorAll('[data-calendar-now]')];
  const initialMinute = Number(board.dataset.currentMinute);
  const anchor = clock.length && first <= initialMinute && initialMinute <= last ? topOf(initialMinute) : firstAppointment;
  if (Number.isFinite(anchor)) scroller.scrollTop = Math.max(0, anchor - 165);
  if (!clock.length) return;
  const startedAt = performance.now();
  function moveCurrentTime() {
    const minute = initialMinute + Math.floor((performance.now() - startedAt) / 60000);
    const withinRange = first <= minute && minute <= last;
    for (const line of clock) {
      line.hidden = !withinRange;
      if (withinRange) line.style.insetBlockStart = topOf(minute) + 'px';
      if (line.classList.contains('calendar-now-label') && withinRange) {
        const hours = String(Math.floor(minute / 60)).padStart(2, '0');
        const minutes = String(minute % 60).padStart(2, '0');
        line.textContent = hours + ':' + minutes;
      }
    }
  }
  moveCurrentTime();
  window.setInterval(moveCurrentTime, 30000);
})();
