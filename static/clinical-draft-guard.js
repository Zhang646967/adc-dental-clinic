(() => {
  'use strict';

  const selector = 'form[data-clinical-edit]';
  const elements = 'input:not([type="hidden"]):not([type="submit"]):not([type="button"]):not([type="reset"]), textarea, select';
  const dirty = new Set();

  function warn(event) {
    event.preventDefault();
    event.returnValue = true;
  }

  function mark(form, changed) {
    dirty[changed ? 'add' : 'delete'](form);
    if (dirty.size) window.addEventListener('beforeunload', warn);
    else window.removeEventListener('beforeunload', warn);
  }

  function changed(event) {
    const field = event.target;
    if (!field.matches(elements) || field.disabled || field.readOnly) return;
    const form = field.form;
    if (form && form.matches(selector)) mark(form, true);
  }

  document.addEventListener('input', changed);
  document.addEventListener('change', changed);
  document.addEventListener('reset', (event) => {
    if (!dirty.has(event.target)) return;
    queueMicrotask(() => { if (!event.defaultPrevented) mark(event.target, false); });
  });
  document.addEventListener('submit', (event) => {
    if (!dirty.has(event.target) || event.defaultPrevented) return;
    mark(event.target, false);
    queueMicrotask(() => { if (event.defaultPrevented) mark(event.target, true); });
  });
})();
