/* Deliberate keyboard and input events against the actual draft guard script. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../static/clinical-draft-guard.js'), 'utf8');
const handlers = new Map();
const lifecycle = new Map();
const microtasks = [];
vm.runInNewContext(source, {
  document: {addEventListener: (type, callback) => handlers.set(type, callback)},
  window: {
    addEventListener: (type, callback) => lifecycle.set(type, callback),
    removeEventListener: (type, callback) => { if (lifecycle.get(type) === callback) lifecycle.delete(type); },
  },
  queueMicrotask: (callback) => microtasks.push(callback),
});

const draft = {matches: (selector) => selector === 'form[data-clinical-edit]'};
const otherDraft = {...draft};
const unrelated = {matches: () => false};
const field = (form, overrides = {}) => ({form, matches: () => true, ...overrides});
const fire = (type, target, flags = {}) => {
  const event = {target, defaultPrevented: false, ...flags};
  handlers.get(type)(event);
  return event;
};
const warns = () => lifecycle.has('beforeunload');
const flush = () => { while (microtasks.length) microtasks.shift()(); };

fire('input', field(unrelated));
fire('input', field(draft, {matches: () => false}));
fire('input', field(draft, {readOnly: true}));
fire('input', field(draft, {disabled: true}));
assert.equal(warns(), false, 'an unrelated or ineligible control never arms navigation');

fire('change', field(draft));
assert.equal(warns(), true);
const unload = {preventDefault() { this.prevented = true; }};
lifecycle.get('beforeunload')(unload);
assert.equal(unload.prevented, true);
fire('submit', unrelated);
assert.equal(warns(), true, 'submitting an unrelated action preserves the draft warning');
fire('submit', draft, {defaultPrevented: true});
assert.equal(warns(), true, 'a cancelled submission remains dirty');

fire('input', field(otherDraft));
fire('submit', draft);
flush();
assert.equal(warns(), true, 'saving one form does not silence a different dirty form');
fire('reset', otherDraft);
flush();
assert.equal(warns(), false);

fire('input', field(draft));
const blocked = fire('submit', draft);
blocked.defaultPrevented = true;
flush();
assert.equal(warns(), true, 'a later listener cancelling submission restores the guard');
fire('submit', draft);
flush();
assert.equal(warns(), false, 'the ordinary submit is allowed');
console.log('Clinical draft guard: scoped input, simultaneous drafts, cancel, reset and submit passed.');
