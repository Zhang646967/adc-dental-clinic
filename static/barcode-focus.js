(() => {
  'use strict';
  const finder = document.querySelector('[data-barcode-finder]');
  if (!finder || finder.closest('form')) return;
  const scope = finder.closest('[data-barcode-scope]');
  if (!scope) return;
  const input = finder.querySelector('input');
  const status = finder.querySelector('[role="status"]');
  const rows = [...scope.querySelectorAll('[data-barcode-code]')];
  let timer;
  function locate() {
    clearTimeout(timer);
    const code = input.value.trim();
    const found = [];
    for (const row of rows) {
      const matches = Boolean(code) && row.dataset.barcodeCode === code;
      row.classList.toggle('barcode-match', matches);
      if (matches) found.push(row);
    }
    if (!code) { status.textContent = ''; return; }
    if (!found.length) { status.textContent = '当前清单未找到该编码，请核对批次或分页。'; return; }
    const disclosure = found[0].closest('details');
    if (disclosure) disclosure.open = true;
    found[0].scrollIntoView({block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth'});
    status.textContent = '已定位 ' + found.length + ' 条匹配记录。';
  }
  input.addEventListener('input', () => {
    clearTimeout(timer);
    timer = setTimeout(locate, 180);
  });
  input.addEventListener('keydown', event => {
    if (event.key === 'Enter') {
      event.preventDefault();
      event.stopPropagation();
      if (!event.isComposing) locate();
    }
  });
  finder.hidden = false;
})();
