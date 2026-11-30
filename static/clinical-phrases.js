(() => {
  'use strict';
  for (const drawer of document.querySelectorAll('[data-clinical-phrases]')) {
    const form = drawer.closest('form[data-clinical-edit]');
    if (!form || drawer.dataset.ready) continue;
    const names = drawer.dataset.clinicalPhrases.split(' ');
    const status = drawer.querySelector('[data-phrase-status]');
    const buttons = drawer.querySelectorAll('[data-phrase]');
    let target = null;
    function eligible(field) {
      return field instanceof HTMLTextAreaElement && field.form === form && names.includes(field.name) &&
        field.isConnected && !field.matches(':disabled, [readonly]');
    }
    if (![...form.elements].some(eligible)) continue;
    drawer.dataset.ready = 'true';
    drawer.hidden = false;
    function update(field) {
      target = eligible(field) ? field : null;
      for (const button of buttons) button.disabled = !target;
      status.textContent = target ? '插入到「' + (target.labels[0]?.textContent.trim() || '当前记录栏') + '」的光标处。' :
        '先将光标放在要填写的记录栏。';
    }
    update(null);
    document.addEventListener('focusin', ({target: field}) => {
      if (drawer.contains(field)) return;
      update(field);
    });
    drawer.addEventListener('click', event => {
      const button = event.target.closest('button[data-phrase]');
      if (!button || !eligible(target)) return;
      const field = target;
      const caret = field.selectionEnd ?? field.value.length;
      const text = button.dataset.phrase;
      if (field.maxLength >= 0 && field.value.length + text.length > field.maxLength) {
        status.textContent = '记录栏剩余字数不足，请调整后再插入。';
        return;
      }
      field.setRangeText(text, caret, caret, 'end');
      field.dispatchEvent(new Event('input', {bubbles: true}));
      field.focus();
    });
  }
})();
