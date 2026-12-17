'use strict';
document.querySelectorAll('[data-passkey]').forEach(button => button.addEventListener('click', async () => {
  const status = document.querySelector('#status');
  button.disabled = true;
  try {
    const enroll = button.dataset.passkey === 'enroll';
    const prefix = enroll ? '/account/passkey/enroll' : '/account/passkey';
    const headers = {'X-CSRF-TOKEN': document.querySelector('meta[name=csrf-token]').content};
    const options = await fetch(prefix + '/options', {method:'POST', headers});
    if (!options.ok) throw new Error('Sign in again before continuing.');
    const publicKey = enroll ? PublicKeyCredential.parseCreationOptionsFromJSON(await options.json())
      : PublicKeyCredential.parseRequestOptionsFromJSON(await options.json());
    const credential = enroll ? await navigator.credentials.create({publicKey}) : await navigator.credentials.get({publicKey});
    const result = await fetch(enroll ? prefix : prefix + '/login', {
      method:'POST', headers:{...headers, 'Content-Type':'application/json'}, body:JSON.stringify(credential.toJSON())});
    if (!result.ok) throw new Error('Passkey operation failed. Sign in again or use another enrolled authenticator.');
    const continuation = document.querySelector('input[name=returnUrl]')?.value;
    location.assign(continuation?.startsWith('/connect/authorize?') ? continuation : '/account');
  } catch (error) {
    status.textContent = error.name === 'NotAllowedError' ? 'Passkey operation cancelled or not permitted.' : 'Passkey operation failed or is unsupported by this browser.';
  } finally { button.disabled = false; }
}));

document.addEventListener('keydown',event=>{if(event.key==='Escape')document.querySelectorAll('.account-menu[open]').forEach(menu=>menu.removeAttribute('open'));});
document.querySelectorAll('time[data-local-date]').forEach(time=>{
  const date=new Date(time.dateTime);if(Number.isFinite(date.getTime()))time.textContent=new Intl.DateTimeFormat(undefined,{dateStyle:'long',timeStyle:'long'}).format(date);
});

document.querySelectorAll('.lease-fields').forEach(fieldset => {
  const mode = fieldset.querySelector('[name="leaseMode"]');
  const days = fieldset.querySelector('[name="leaseDays"]');
  const date = fieldset.querySelector('[name="leaseLocal"]');
  const kind = fieldset.closest('form').querySelector('[name="kind"]');
  function update() {
    if (kind?.value === 'agent' && mode.value === 'none') mode.value = 'days';
    const none = mode.querySelector('[value="none"]'); if (none) none.disabled = kind?.value === 'agent';
    days.closest('label').hidden = mode.value !== 'days'; days.required = mode.value === 'days';
    date.closest('label').hidden = mode.value !== 'date'; date.required = mode.value === 'date';
  }
  fieldset.querySelector('.timezone-hint').textContent = 'Dates use '+Intl.DateTimeFormat().resolvedOptions().timeZone+'. The saved deadline is enforced in UTC.';
  mode.addEventListener('change', update); kind?.addEventListener('change', update); update();
  fieldset.closest('form').addEventListener('submit', event => {
    if (mode.value === 'date') {
      const value = new Date(date.value);
      if (!Number.isFinite(value.getTime()) || value <= new Date()) { event.preventDefault(); date.setCustomValidity('Choose a future date and time.'); date.reportValidity(); return; }
      fieldset.querySelector('[name="leaseUtc"]').value = value.toISOString();
    }
  });
  date.addEventListener('input', () => date.setCustomValidity(''));
});
