'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const {availableFaces, insertNotation, readToothReferences, setToothFields, toothNotation, validTooth} = require('../static/dental-chart.js');

assert.equal(Array.from({length: 100}, (_, index) => String(index)).filter(validTooth).length, 52);
assert.equal(Array.from({length: 50}, (_, index) => String(index)).filter(validTooth).length, 32);
assert.equal(Array.from({length: 50}, (_, index) => String(index + 50)).filter(validTooth).length, 20);
assert.equal(validTooth('58'), false);
assert.equal(validTooth('09'), false);
assert.equal(availableFaces('21'), 'MDBLI');
assert.equal(availableFaces('75'), 'MDBLO');
assert.equal(toothNotation('16', ['O', 'M', 'O']), '#16[MO]');
assert.equal(toothNotation('21', ['O', 'I']), '#21[I]');
assert.equal(toothNotation('36'), '#36');
assert.deepEqual([...readToothReferences('发现 #16[MO]、#36（左下第一磨牙）和 FDI 75；#16[B]')], [['16', 'MBO'], ['36', ''], ['75', '']]);
assert.deepEqual([...readToothReferences('36')], [['36', '']]);
assert.deepEqual([...readToothReferences('71[I] / 85[O]、 46')], [['71', 'I'], ['85', 'O'], ['46', '']]);
assert.deepEqual([...readToothReferences('牙位：26；患者 36 岁、180/90；2026-12-03 13:36；计费编号 31618')], [['26', '']]);
assert.deepEqual([...readToothReferences('#21[O] #58 #361 #36[X] FDI 37mm')], []);

function fakeTarget(value, selectionEnd, options = {}) {
  return {
    value, selectionEnd, maxLength: -1, events: [], focused: false, ...options,
    setRangeText(text, start, end) { this.value = this.value.slice(0, start) + text + this.value.slice(end); },
    dispatchEvent(event) { this.events.push([event.type, event.bubbles]); },
    focus() { this.focused = true; },
  };
}

const note = fakeTarget('已核对现病史 预计复查', 6);
assert.equal(insertNotation(note, '#36[O]'), true);
assert.equal(note.value, '已核对现病史 #36[O] 预计复查');
assert.deepEqual(note.events, [['input', true]]);
assert.equal(note.focused, true);
const selected = fakeTarget('保留选中文字 以及后文', 7, {selectionStart: 1});
assert.equal(insertNotation(selected, '#26'), true);
assert.equal(selected.value, '保留选中文字 #26 以及后文');
const limited = fakeTarget('保留', 2, {maxLength: 3});
assert.equal(insertNotation(limited, '#26'), false);
assert.equal(limited.value, '保留');
assert.equal(insertNotation(fakeTarget('病史', 2, {readOnly: true}), '#26'), false);

const tooth = fakeTarget('11', 2, {options: [{value: '11'}, {value: '16'}, {value: '75'}]});
const surfaces = [fakeTarget('M', 0, {checked: false}), fakeTarget('L', 0, {checked: true}), fakeTarget('O', 0, {checked: false})];
const form = {querySelector: () => tooth, querySelectorAll: () => surfaces, dataset: {dentalAllowed: 'UNASSESSED'}};
assert.equal(setToothFields(form, '16', ['M', 'O']), false);
assert.equal(tooth.value, '11');
form.dataset.dentalAllowed = 'PERMANENT';
assert.equal(setToothFields(form, '75', ['O']), false);
assert.equal(setToothFields(form, '16', ['M', 'O']), true);
assert.equal(tooth.value, '16');
assert.deepEqual(surfaces.map(field => field.checked), [true, false, true]);
assert(surfaces.every(field => field.events.length === 1 && field.events[0][0] === 'change' && field.events[0][1]));
assert.equal(tooth.focused, true);

if (process.argv.includes('--rendered')) {
  const html = fs.readFileSync(0, 'utf8');
  const expected = {1: '18 17 16 15 14 13 12 11', 2: '21 22 23 24 25 26 27 28',
    4: '48 47 46 45 44 43 42 41', 3: '31 32 33 34 35 36 37 38',
    5: '55 54 53 52 51', 6: '61 62 63 64 65', 8: '85 84 83 82 81', 7: '71 72 73 74 75'};
  const rendered = html.split(/data-dental-quadrant="([1-8])"/);
  const order = [];
  for (let index = 1; index < rendered.length; index += 2) {
    const quadrant = rendered[index];
    order.push(quadrant);
    const teeth = [...rendered[index + 1].matchAll(/data-dental-tooth="(\d+)"/g)].map(match => match[1]);
    assert.equal(teeth.join(' '), expected[quadrant]);
  }
  assert.deepEqual(order, ['1', '2', '4', '3', '5', '6', '8', '7']);
  assert.match(html, /role="button" tabindex="0" disabled/);
  assert.match(html, /aria-label="左上第一磨牙 26/);
  assert.match(html, /data-dental-tooth="36"[^>]*data-dental-marks="missing plan" data-dental-status="missing"/);
  assert.match(html, /data-dental-tooth="16"[^>]*data-dental-marks="done finding" data-dental-status="done"/);
  const topRight = html.slice(html.indexOf('data-dental-tooth="18"'), html.indexOf('data-dental-tooth="17"'));
  const topLeft = html.slice(html.indexOf('data-dental-tooth="21"'), html.indexOf('data-dental-tooth="22"'));
  const bottomRight = html.slice(html.indexOf('data-dental-tooth="48"'), html.indexOf('data-dental-tooth="47"'));
  const facePattern = /data-face="([MDOBLI])"/g;
  assert.deepEqual([...topRight.matchAll(facePattern)].map(match => match[1]), ['B', 'D', 'M', 'L', 'O']);
  assert.deepEqual([...topLeft.matchAll(facePattern)].map(match => match[1]), ['B', 'M', 'D', 'L', 'I']);
  assert.deepEqual([...bottomRight.matchAll(facePattern)].map(match => match[1]), ['L', 'D', 'M', 'B', 'O']);
  assert.match(html, /<noscript>.*牙位、牙面选项/);
  assert.doesNotMatch(html, /https?:\/\//);
}
console.log('FDI number ranges, notation, conservative references, caret insertion and scoped field updates passed.');
if (process.argv.includes('--rendered')) console.log('Django-rendered 32/20 chart, orientation, five-face geometry, states and no-JS reference passed.');
