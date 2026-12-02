'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function execute(filename, context) {
  const script = path.join(__dirname, '..', 'static', filename);
  vm.runInNewContext(fs.readFileSync(script, 'utf8'), context, {filename: script});
}

function verifyLiveChart() {
  const mark = {};
  const choice = {};
  const tooth = {
    dataset: {dentalMarks: '', dentalTooth: '36', dentalLabel: '36'},
    querySelector: () => mark,
    querySelectorAll: () => [],
    setAttribute() {},
    addEventListener() {},
  };
  const draft = {value: '当前 #36[MO]', defaultValue: '首次载入 #16'};
  const inputs = [];
  const timers = new Map();
  let timerId = 0;
  const form = {
    dataset: {dentalNote: 'examination'},
    elements: {namedItem: name => name === 'examination' ? draft : null},
    closest: () => scope,
    addEventListener: (event, callback) => {
      assert.equal(event, 'input');
      inputs.push(callback);
    },
  };
  const scope = {
    querySelector: () => null,
    querySelectorAll: selector => selector === 'form[data-dental-note]' ? [form] : [],
    addEventListener() {},
  };
  const chart = {
    dataset: {dentalMode: 'MIXED'},
    closest: () => scope,
    hasAttribute: attr => attr === 'data-dental-editable',
    querySelector: selector => selector === '[data-selected-tooth]' ? choice : null,
    querySelectorAll: selector => selector === '[data-dental-tooth]' ? [tooth] : [],
  };
  execute('dental-chart.js', {
    document: {querySelectorAll: () => [chart]},
    setTimeout(callback) {
      timers.set(++timerId, callback);
      return timerId;
    },
    clearTimeout(id) { timers.delete(id); },
  });
  assert.equal(mark.textContent, '查', 'the current textarea value is read on initialization');
  assert.equal(inputs.length, 1);
  inputs[0]({target: {value: '#36'}});
  assert.equal(timers.size, 0, 'unrelated input is ignored');
  draft.value = '已移除原标注';
  inputs[0]({target: draft});
  draft.value = '已移除原标注，保留 #16[MO]';
  inputs[0]({target: draft});
  assert.equal(timers.size, 1, 'rapid input coalesces to a single refresh');
  assert.equal(mark.textContent, '查');
  const [clearId, clearMark] = timers.entries().next().value;
  timers.delete(clearId);
  clearMark();
  assert.equal(mark.textContent, '', 'the removed live mark is cleared');
  assert.equal(tooth.dataset.dentalStatus, '');
  draft.value += '，补充 #36[MO]';
  inputs[0]({target: draft});
  timers.values().next().value();
  assert.equal(mark.textContent, '查', 'a newly typed tooth reference appears immediately after debounce');
  assert.equal(tooth.dataset.dentalStatus, 'finding');
}

function verifyPhraseTargets() {
  const focused = {};
  const clicked = {};
  class Textarea {
    constructor(name, label, readOnly = false) {
      this.name = name;
      this.labels = [{textContent: label}];
      this.readOnly = readOnly;
      this.form = form;
      this.isConnected = true;
      this.value = '';
      this.maxLength = -1;
      this.events = [];
    }
    matches() { return this.readOnly; }
    setRangeText(value, start, end) { this.value = this.value.slice(0, start) + value + this.value.slice(end); }
    dispatchEvent(event) { this.events.push([event.type, event.bubbles]); }
    focus() { focused.focusin({target: this}); }
  }
  const form = {addEventListener: (event, callback) => { focused[event] = callback; }};
  const excluded = new Textarea('audit_note', '内部字段');
  const disabled = new Textarea('chief_complaint', '不可写主诉', true);
  const first = new Textarea('chief_complaint', '主诉');
  const second = new Textarea('examination', '检查说明');
  form.elements = [excluded, disabled, first, second];
  const phrase = {dataset: {phrase: '检查所见：'}, disabled: true};
  const status = {};
  const drawer = {
    hidden: true,
    dataset: {clinicalPhrases: 'chief_complaint examination'},
    closest: () => form,
    querySelector: () => status,
    querySelectorAll: () => [phrase],
    addEventListener: (event, callback) => { clicked[event] = callback; },
  };
  const event = {target: {closest: () => phrase}};
  execute('clinical-phrases.js', {
    document: {querySelectorAll: () => [drawer]},
    HTMLTextAreaElement: Textarea,
    Event: class {
      constructor(type, options) { this.type = type; this.bubbles = options.bubbles; }
    },
  });
  assert.equal(drawer.hidden, false);
  assert.equal(phrase.disabled, false);
  assert.match(status.textContent, /「主诉」/);
  clicked.click(event);
  assert.equal(first.value, '检查所见：');
  assert.deepEqual(first.events, [['input', true]]);
  second.focus();
  focused.focusin({target: excluded});
  assert.match(status.textContent, /「检查说明」/);
  clicked.click(event);
  assert.equal(second.value, '检查所见：');
  assert.equal(excluded.value, '');
  assert.equal(disabled.value, '');
}

verifyLiveChart();
verifyPhraseTargets();
console.log('Live FDI markers and scoped phrase targets passed.');
