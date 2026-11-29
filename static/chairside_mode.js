(() => {
  'use strict';

  const root = document.querySelector('[data-chairside-root]');
  if (!root) return;
  const trigger = root.querySelector('[data-chairside-open]');
  const panel = root.querySelector('[data-chairside-panel]');
  const exit = panel?.querySelector('[data-chairside-close]');
  if (!trigger || !exit || typeof panel.showModal !== 'function') return;

  let scrollLeft = 0;
  let scrollTop = 0;
  trigger.hidden = false;
  trigger.addEventListener('click', () => {
    scrollLeft = window.scrollX;
    scrollTop = window.scrollY;
    panel.hidden = false;
    panel.showModal();
    document.body.classList.add('chairside-mode');
    trigger.setAttribute('aria-expanded', 'true');
    panel.scrollTop = 0;
    exit.focus();
  });
  exit.addEventListener('click', () => panel.close());
  panel.addEventListener('close', () => {
    document.body.classList.remove('chairside-mode');
    panel.hidden = true;
    trigger.setAttribute('aria-expanded', 'false');
    window.scrollTo(scrollLeft, scrollTop);
    trigger.focus({preventScroll: true});
  });
})();
