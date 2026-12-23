'use strict';

(() => {
  const toggle = document.querySelector('#member-toggle');
  const panel = document.querySelector('#member-panel');
  if (toggle && panel) {
    function open(value, focus = false) {
      toggle.setAttribute('aria-expanded', String(value));
      panel.hidden = !value;
      if (focus) toggle.focus();
    }
    toggle.addEventListener('click', () => open(panel.hidden));
    toggle.addEventListener('keydown', event => {
      if (event.key === 'ArrowDown') {
        event.preventDefault();
        open(true);
        panel.querySelector('a').focus();
      }
    });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && !panel.hidden) {
        event.preventDefault();
        open(false, true);
      }
    });
    document.addEventListener('pointerdown', event => {
      if (!panel.hidden && !toggle.contains(event.target) && !panel.contains(event.target)) open(false);
    });
    panel.addEventListener('focusout', event => {
      if (event.relatedTarget && event.relatedTarget !== toggle && !panel.contains(event.relatedTarget)) open(false);
    });
  }

  const form = document.querySelector('#auth-form');
  if (!form) return;
  for (const button of form.querySelectorAll('[data-password-toggle]')) {
    button.addEventListener('click', () => {
      const input = document.getElementById(button.getAttribute('aria-controls'));
      const visible = input.type === 'password';
      const label = visible ? 'Ẩn' : 'Hiện';
      input.type = visible ? 'text' : 'password';
      button.setAttribute('aria-pressed', String(visible));
      button.setAttribute('aria-label', label + ' ' + button.dataset.fieldLabel);
      button.querySelector('span').textContent = label;
    });
  }
  const confirm = form.elements.confirm;
  const password = form.elements.password || form.elements.new;
  function validateMatch() {
    confirm?.setCustomValidity(confirm.value && confirm.value !== password.value ? 'Mật khẩu xác nhận chưa khớp.' : '');
  }
  confirm?.addEventListener('input', validateMatch);
  password.addEventListener('input', validateMatch);
  let pending = false;
  const submit = form.querySelector('button[type=submit]');
  const status = form.querySelector('.auth-status');
  form.addEventListener('submit', event => {
    validateMatch();
    if (pending || !form.reportValidity()) {
      event.preventDefault();
      return;
    }
    pending = true;
    submit.disabled = true;
    form.setAttribute('aria-busy', 'true');
    status.textContent = 'Đang xử lý…';
  });
  window.addEventListener('pageshow', () => {
    pending = false;
    submit.disabled = false;
    form.removeAttribute('aria-busy');
    status.textContent = '';
  });
  form.querySelector('[aria-invalid=true]')?.focus();
})();
