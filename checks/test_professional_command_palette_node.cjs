'use strict';

const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {runInNewContext} = require('node:vm');

const source = readFileSync('static/command-palette.js', 'utf8');

class Element {
  constructor(editing = false) {
    this.editing = editing;
    this.listeners = {};
    this.attributes = {};
  }
  closest() { return this.editing ? this : null; }
  addEventListener(type, listener) { this.listeners[type] = listener; }
  setAttribute(name, value) { this.attributes[name] = value; }
  removeAttribute(name) { delete this.attributes[name]; }
  focus() { this.focused = true; }
}

function start(navigator) {
  const trigger = new Element();
  trigger.hidden = true;
  const field = new Element(true);
  const close = new Element();
  const list = new Element();
  list.children = [];
  list.replaceChildren = () => { list.children = []; };
  const status = new Element();
  const labels = [new Element(), new Element()];
  const dialog = new Element();
  dialog.open = false;
  dialog.showModal = () => { dialog.open = true; };
  dialog.querySelector = selector => ({
    '[role="combobox"]': field,
    '[role="listbox"]': list,
    '[role="status"]': status,
    '[data-command-close]': close,
  })[selector];
  const doc = new Element();
  doc.activeElement = trigger;
  doc.querySelector = selector => ({
    '[data-command-open]': trigger,
    '#staff-command-palette': dialog,
    'dialog[open]': dialog.open ? dialog : null,
  })[selector];
  doc.querySelectorAll = selector => selector === '[data-command-key]' ? labels : [];
  runInNewContext(source, {document: doc, Element, navigator});
  function press(key, modifiers = {}) {
    const event = {key, target: trigger, ...modifiers};
    event.preventDefault = () => { event.defaultPrevented = true; };
    doc.listeners.keydown(event);
    return event.defaultPrevented;
  }
  return {trigger, field, dialog, labels, press};
}

for (const [navigator, label, aria, modifier] of [
  [{userAgentData: {platform: 'macOS'}, platform: 'Win32'}, '⌘K', 'Meta+K /', {metaKey: true}],
  [{platform: 'Win32'}, 'Ctrl+K', 'Control+K /', {ctrlKey: true}],
  [{platform: 'Linux x86_64'}, 'Ctrl+K', 'Control+K /', {ctrlKey: true}],
]) {
  const page = start(navigator);
  assert.equal(page.trigger.hidden, false);
  assert.equal(page.trigger.attributes['aria-keyshortcuts'], aria);
  assert.deepEqual(page.labels.map(key => key.textContent), [label, label]);
  assert.ok(page.press('k', modifier));
  assert.equal(page.dialog.open, true);
  assert.equal(page.field.focused, true);
}

const page = start({platform: 'Linux'});
assert.equal(page.press('/', {target: page.field}), undefined);
assert.equal(page.dialog.open, false);
assert.equal(page.press('/', {isComposing: true}), undefined);
assert.equal(page.dialog.open, false);
assert.ok(page.press('/'));
assert.equal(page.dialog.open, true);
