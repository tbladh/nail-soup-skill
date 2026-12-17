'use strict';
const PasswordTools = (() => {
  const alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789!@#$%_-';
  let fieldNumber = 0;
  function generate(length = 24, random = globalThis.crypto) {
    if (!Number.isInteger(length) || length < 16 || length > 64) throw new RangeError('Choose 16–64 characters.');
    if (!random?.getRandomValues) throw new Error('Secure password generation is unavailable.');
    const limit = 256 - (256 % alphabet.length);
    let result = '';
    while (result.length < length) {
      const bytes = random.getRandomValues(new Uint8Array(64));
      for (const value of bytes) {
        if (value < limit) result += alphabet[value % alphabet.length];
        if (result.length === length) break;
      }
    }
    return result;
  }
  function enhance(root = document) {
    root.querySelectorAll('input[type="password"]').forEach(input => {
      if (input.dataset.enhanced) return;
      input.dataset.enhanced = 'true';
      input.spellcheck = false;
      const row = document.createElement('span'); row.className = 'password-field';
      input.parentNode.insertBefore(row, input); row.append(input);
      const button = document.createElement('button'); button.type = 'button'; button.className = 'password-toggle';
      input.id ||= 'password-field-'+(++fieldNumber);button.setAttribute('aria-controls',input.id);
      const eye = '<svg aria-hidden="true" viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>';
      button.innerHTML = eye; button.setAttribute('aria-label', 'Show password'); button.setAttribute('aria-pressed', 'false');
      button.addEventListener('click', () => {
        const show = input.type === 'password'; input.type = show ? 'text' : 'password';
        button.innerHTML = show ? eye.replace('</svg>','<path d="M3 3l18 18"/></svg>') : eye;
        button.setAttribute('aria-label', show ? 'Hide password' : 'Show password'); button.setAttribute('aria-pressed', String(show));
      }); row.append(button);
      if (input.autocomplete === 'new-password' && !input.readOnly && input.name !== 'confirmation') {
        const create = document.createElement('button'); create.type = 'button'; create.className = 'secondary generate-inline'; create.textContent = 'Generate password';
        create.addEventListener('click', () => {
          try {
            input.value = generate(); input.dispatchEvent(new Event('input', {bubbles:true}));
            const confirmation = input.form?.querySelector('[name="confirmation"]'); if (confirmation) confirmation.value = input.value;
            const status = document.querySelector('#status'); if (status) status.textContent = 'Password generated on this device. Save or submit the form to keep it.';
          } catch { document.querySelector('#status').textContent = 'Secure generation is unavailable. Use a trusted password manager.'; }
        }); (row.closest('label') || row).after(create);
      }
    });
  }
  return {generate, enhance};
})();
if (typeof module !== 'undefined') module.exports = PasswordTools;
if (typeof document !== 'undefined') {
  PasswordTools.enhance();
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) document.querySelectorAll('input[data-enhanced]').forEach(input => {
      input.type = 'password'; const button = input.parentElement.querySelector('.password-toggle');
      button?.setAttribute('aria-label', 'Show password'); button?.setAttribute('aria-pressed', 'false');
    });
  });
}
