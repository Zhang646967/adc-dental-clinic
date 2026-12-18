'use strict';

const FACE_ORDER = 'MDBLOI';
const MARKS = {
  missing: ['缺', '已记录牙齿缺失'],
  done: ['完', '实际处置已完成'],
  plan: ['计', '治疗计划'],
  finding: ['查', '检查发现'],
};

function validTooth(number) {
  if (!/^[1-8][1-8]$/.test(number)) return false;
  return Number(number[0]) < 5 || Number(number[1]) <= 5;
}

function availableFaces(number) {
  if (!validTooth(number)) return '';
  return FACE_ORDER.replace(Number(number[1]) <= 3 ? 'O' : 'I', '');
}

function toothNotation(number, faces = []) {
  if (!validTooth(number)) return '';
  const selected = [...availableFaces(number)].filter(face => faces.includes(face)).join('');
  return '#' + number + (selected ? '[' + selected + ']' : '');
}

function readToothReferences(value) {
  const references = new Map();
  function add(number, faces = '') {
    if (!validTooth(number) || [...faces].some(face => !availableFaces(number).includes(face))) return;
    const previous = references.get(number) || '';
    references.set(number, [...availableFaces(number)].filter(face => (previous + faces).includes(face)).join(''));
  }
  // Ignore bare digits inside prose, dates, ages, chart identifiers and measurements.
  // Bare numeric notation is accepted only in a standalone list of tooth references.
  const text = value.trim().toUpperCase();
  const bare = text.split(/[、,，/\s]+/);
  if (bare.every(token => /^[1-8][1-8](?:\[[MDBLOI]{1,6}\])?$/.test(token))) {
    for (const token of bare) add(token.slice(0, 2), token.includes('[') ? token.slice(3, -1) : '');
  }
  const marked = /(?:[#＃]|\bFDI\s*[:：]?|牙位\s*[:：]?)\s*([1-8][1-8])(?:\[([MDBLOI]{1,6})\])?(?![\dA-Z\[])/gu;
  for (const match of text.matchAll(marked)) add(match[1], match[2]);
  return references;
}

function insertNotation(input, notation) {
  if (!notation || input.readOnly || input.disabled) return false;
  // Insert after any selected text to preserve it. A normal caret keeps its exact place.
  const caret = input.selectionEnd ?? input.value.length;
  const before = input.value.slice(0, caret), after = input.value.slice(caret);
  const insertion = (before && !/\s$/.test(before) ? ' ' : '') + notation + (after && !/^\s/.test(after) ? ' ' : '');
  if (input.maxLength >= 0 && input.value.length + insertion.length > input.maxLength) return false;
  input.setRangeText(insertion, caret, caret, 'end');
  input.dispatchEvent(new Event('input', {bubbles: true}));
  input.focus();
  return true;
}

function textTarget(scope, field) {
  const form = field?.closest('form[data-dental-targets]');
  return Boolean(form && scope.contains(form) && field.matches('textarea, input[type="text"]') &&
    form.dataset.dentalTargets.split(' ').includes(field.name) && !field.disabled && !field.readOnly);
}

function setToothFields(form, number, faces) {
  const tooth = form?.querySelector('select[name="tooth"]');
  if (!tooth || tooth.disabled || ![...tooth.options].some(option => option.value === number && !option.disabled)) return false;
  const dentition = form.dataset.dentalAllowed;
  if (dentition && dentition !== 'MIXED' && (dentition === 'UNASSESSED' || (Number(number[0]) < 5) !== (dentition === 'PERMANENT'))) return false;
  const changes = [];
  if (tooth.value !== number) { tooth.value = number; changes.push(tooth); }
  for (const field of form.querySelectorAll('input[type="checkbox"][name="surfaces"]')) {
    const checked = faces.includes(field.value);
    if (!field.disabled && field.checked !== checked) { field.checked = checked; changes.push(field); }
  }
  for (const field of changes) field.dispatchEvent(new Event('change', {bubbles: true}));
  tooth.focus();
  return true;
}

function enhanceDentalChart(chart) {
  const scope = chart.closest('[data-dental-scope]');
  if (!scope) return;
  const toothButtons = [...chart.querySelectorAll('[data-dental-tooth]')];
  const archPanels = chart.querySelectorAll('[data-dental-arch]');
  const modeButtons = chart.querySelectorAll('[data-dental-show]');
  const modeField = scope.querySelector('select[name="dentition"]');
  const editable = chart.hasAttribute('data-dental-editable');
  const interactive = editable || chart.hasAttribute('data-dental-presentation');
  const surfaceButtons = chart.querySelectorAll('[data-dental-surface]');
  const output = chart.querySelector('[data-selected-tooth]');
  const targetOutput = chart.querySelector('[data-dental-target]');
  const insert = chart.querySelector('[data-dental-insert]');
  const fill = chart.querySelector('[data-dental-fill]');
  const form = scope.querySelector('form[data-dental-fields]');
  const defaultForm = scope.querySelector('form[data-dental-default]');
  const defaultText = defaultForm?.elements.namedItem(defaultForm.dataset.dentalDefault);
  const noteForms = [...scope.querySelectorAll('form[data-dental-note]')].filter(note =>
    note.closest('[data-dental-scope]') === scope);
  let mode = chart.dataset.dentalMode;
  let selected = null;
  let surfaces = new Set();
  let field = textTarget(scope, defaultText) ? defaultText : null;

  const updateMarkers = () => {
    const additions = {};
    const sources = [...scope.querySelectorAll('[data-dental-source]')]
      .filter(source => source.closest('[data-dental-scope]') === scope)
      .map(source => [source.dataset.dentalSource, source.textContent]);
    for (const source of noteForms) {
      const existing = source.elements.namedItem(source.dataset.dentalNote);
      if (existing) sources.push(['finding', existing.value]);
    }
    for (const [kind, value] of sources) {
      if (!Object.hasOwn(MARKS, kind)) continue;
      for (const number of readToothReferences(value).keys()) {
        if (!additions[number]) additions[number] = new Set();
        additions[number].add(kind);
      }
    }
    for (const tooth of toothButtons) {
      const marks = tooth.dataset.dentalMarks.split(' ');
      const categories = Object.keys(MARKS).filter(kind => marks.includes(kind) || additions[tooth.dataset.dentalTooth]?.has(kind));
      tooth.dataset.dentalStatus = categories[0] || '';
      tooth.querySelector('.dental-mark').textContent = categories.length ? MARKS[categories[0]][0] : '';
      const caption = categories.map(kind => MARKS[kind][1]).join('、');
      tooth.setAttribute('aria-label', [tooth.dataset.dentalLabel, caption].filter(Boolean).join('，'));
      tooth.dataset.dentalCaption = caption;
    }
  };

  const showTarget = message => {
    if (!targetOutput) return;
    const label = field?.labels?.[0]?.textContent.trim();
    targetOutput.textContent = message || (label ? '标注将写入「' + label + '」' : insert ? '先选择可填写的临床记录栏。' : '');
  };

  const updateSelection = () => {
    if (!interactive) return;
    const number = selected?.dataset.dentalTooth || '';
    const enabledFaces = availableFaces(number);
    for (const tooth of toothButtons) {
      tooth.setAttribute('aria-pressed', String(tooth === selected));
      for (const path of tooth.querySelectorAll('[data-face]')) {
        path.toggleAttribute('data-selected-face', tooth === selected && surfaces.has(path.dataset.face));
      }
    }
    for (const button of surfaceButtons) {
      const face = button.dataset.dentalSurface;
      button.disabled = !selected;
      button.hidden = Boolean(selected) && !enabledFaces.includes(face);
      button.setAttribute('aria-pressed', String(surfaces.has(face)));
    }
    output.textContent = number ? ['已选 ' + selected.dataset.dentalLabel, toothNotation(number, [...surfaces]), selected.dataset.dentalCaption].filter(Boolean).join(' · ') : '尚未选择牙位';
    if (fill) fill.disabled = !selected || !form;
    if (insert) insert.disabled = !selected || !field;
  };

  const updateMode = value => {
    mode = ['PERMANENT', 'PRIMARY', 'MIXED'].includes(value) ? value : 'MIXED';
    for (const arch of archPanels) arch.hidden = mode !== 'MIXED' && arch.dataset.dentalArch !== mode;
    for (const button of modeButtons) button.setAttribute('aria-pressed', String(button.dataset.dentalShow === mode));
    if (selected?.closest('[data-dental-arch]').hidden) { selected = null; surfaces = new Set(); }
    updateSelection();
  };

  for (const control of chart.querySelectorAll('[data-dental-controls]')) control.hidden = false;
  for (const button of modeButtons) button.addEventListener('click', () => {
    const next = button.dataset.dentalShow;
    if (editable && modeField && !modeField.disabled && modeField.value !== next) {
      modeField.value = next;
      modeField.dispatchEvent(new Event('change', {bubbles: true}));
    } else updateMode(next);
  });
  if (modeField) modeField.addEventListener('change', () => updateMode(modeField.value));
  updateMode(modeField?.value || mode);
  updateMarkers();
  if (!interactive) return;

  function toggleFace(face) {
    if (!selected || !face || !availableFaces(selected.dataset.dentalTooth).includes(face)) return;
    if (surfaces.has(face)) surfaces.delete(face);
    else surfaces.add(face);
  }
  for (const tooth of toothButtons) {
    tooth.disabled = false;
    // Native button click covers pointer, Enter and Space while keeping focus in the chart.
    tooth.addEventListener('click', event => {
      if (selected !== tooth) { selected = tooth; surfaces = new Set(); }
      toggleFace(event.target.closest('[data-face]')?.dataset.face);
      updateSelection();
    });
  }
  for (const button of surfaceButtons) button.addEventListener('click', () => {
    toggleFace(button.dataset.dentalSurface);
    updateSelection();
  });
  if (!editable) return;
  let markerRefresh;
  for (const note of noteForms) note.addEventListener('input', event => {
    if (event.target !== note.elements.namedItem(note.dataset.dentalNote)) return;
    clearTimeout(markerRefresh);
    markerRefresh = setTimeout(() => {
      updateMarkers();
      updateSelection();
    }, 120);
  });
  scope.addEventListener('focusin', event => {
    if (!textTarget(scope, event.target)) return;
    field = event.target;
    showTarget();
    updateSelection();
  });
  insert?.addEventListener('click', () => {
    if (!selected || !textTarget(scope, field)) return;
    const notation = toothNotation(selected.dataset.dentalTooth, [...surfaces]);
    showTarget(insertNotation(field, notation) ? '已写入 ' + notation : '记录栏剩余字符不足，请调整后再写入。');
  });
  fill?.addEventListener('click', () => {
    if (!selected) return;
    const number = selected.dataset.dentalTooth;
    showTarget(setToothFields(form, number, [...surfaces]) ? '已带入牙位与牙面栏，请核对后提交。' : '请先核对并保存包含该牙位的牙列。');
  });
  showTarget();
}

if (typeof document !== 'undefined') document.querySelectorAll('[data-dental-chart]').forEach(enhanceDentalChart);
if (typeof module !== 'undefined') module.exports = {availableFaces, insertNotation, readToothReferences, setToothFields, toothNotation, validTooth};
