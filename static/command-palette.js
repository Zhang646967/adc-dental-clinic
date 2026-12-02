(() => {
  'use strict';
  const trigger = document.querySelector('[data-command-open]');
  const dialog = document.querySelector('#staff-command-palette');
  if (!trigger || !dialog || typeof dialog.showModal !== 'function') return;
  const field = dialog.querySelector('[role="combobox"]');
  const list = dialog.querySelector('[role="listbox"]');
  const status = dialog.querySelector('[role="status"]');
  let entries = [], matches = [], active = -1, origin = null;

  function collectLinks() {
    const found = new Map();
    for (const link of document.querySelectorAll('#workspace-navigation a[href], .desk-shortcuts a[href]')) {
      if (link.closest('[hidden], [aria-hidden="true"]') || link.hasAttribute('download')) continue;
      const url = new URL(link.href, document.baseURI);
      if (!['http:', 'https:'].includes(url.protocol) || url.origin !== location.origin || url.username || url.password) continue;
      const label = (link.querySelector('span:first-child') || link).textContent.trim();
      const group = link.closest('details')?.querySelector('summary')?.textContent.trim() || '';
      if (label && !found.has(url.href)) found.set(url.href, {label, group, href: url.href});
    }
    return [...found.values()];
  }
  function select(index) {
    active = index;
    [...list.children].forEach((row, i) => row.setAttribute('aria-selected', String(i === active)));
    if (active < 0) { field.removeAttribute('aria-activedescendant'); return; }
    const row = list.children[active];
    field.setAttribute('aria-activedescendant', row.id);
    row.scrollIntoView({block: 'nearest'});
  }
  function filter() {
    const words = field.value.trim().toLocaleLowerCase().split(/\s+/);
    matches = entries.filter(({label, group}) => words.every(word => (label + ' ' + group).toLocaleLowerCase().includes(word)));
    list.replaceChildren();
    matches.forEach(({label, group}, i) => {
      const row = document.createElement('li');
      row.id = 'staff-command-' + i;
      row.dataset.index = i;
      row.setAttribute('role', 'option');
      row.textContent = label;
      if (group) {
        const caption = document.createElement('small');
        caption.textContent = group;
        row.append(caption);
      }
      list.append(row);
    });
    status.textContent = matches.length ? '找到 ' + matches.length + ' 个入口' : '没有匹配的入口';
    select(matches.length ? 0 : -1);
  }
  function open() {
    if (dialog.open || document.querySelector('dialog[open]')) return;
    origin = document.activeElement;
    entries = collectLinks();
    field.value = '';
    dialog.showModal();
    filter();
    field.focus();
  }
  function navigate(i) {
    const match = matches[i];
    if (match) location.assign(match.href);
  }
  const platform = navigator.userAgentData?.platform || navigator.platform || navigator.userAgent || '';
  const isMac = /mac/i.test(platform);
  const shortcutLabel = isMac ? '⌘K' : 'Ctrl+K';
  for (const key of document.querySelectorAll('[data-command-key]')) key.textContent = shortcutLabel;
  trigger.setAttribute('aria-keyshortcuts', isMac ? 'Meta+K /' : 'Control+K /');
  trigger.hidden = false;
  trigger.addEventListener('click', open);
  dialog.querySelector('[data-command-close]').addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => {
    entries = []; matches = []; list.replaceChildren(); field.value = '';
    const previous = origin; origin = null;
    if (previous?.isConnected) previous.focus();
  });
  dialog.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !event.isComposing && event.keyCode !== 229) {
      event.preventDefault();
      dialog.close();
    }
  });
  field.addEventListener('input', filter);
  field.addEventListener('keydown', event => {
    if (event.isComposing || event.keyCode === 229) return;
    if (['ArrowDown', 'ArrowUp', 'Enter'].includes(event.key)) {
      event.preventDefault();
      if (event.key === 'Enter') navigate(active);
      else if (matches.length) select((active + (event.key === 'ArrowDown' ? 1 : -1) + matches.length) % matches.length);
    }
  });
  list.addEventListener('click', event => {
    const row = event.target.closest('[role="option"]');
    if (row) navigate(Number(row.dataset.index));
  });
  document.addEventListener('keydown', event => {
    if (event.defaultPrevented || event.isComposing || event.keyCode === 229 || event.repeat || event.altKey) return;
    const shortcut = (event.metaKey || event.ctrlKey) && !event.shiftKey && event.key.toLowerCase() === 'k';
    const focused = event.target instanceof Element ? event.target : document.activeElement;
    const slash = event.key === '/' && !event.ctrlKey && !event.metaKey &&
      !focused?.closest('input, textarea, select, [role="textbox"]') && !focused?.isContentEditable;
    if ((shortcut || slash) && !dialog.open && !document.querySelector('dialog[open]')) {
      event.preventDefault();
      open();
    }
  });
})();
