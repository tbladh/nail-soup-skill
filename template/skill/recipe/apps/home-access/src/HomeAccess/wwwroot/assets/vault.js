'use strict';
(() => {
  const $ = selector => document.querySelector(selector);
  const editor = $('#vault-editor'), detail = $('#vault-detail'), form = $('#vault-form');
  let items = [], editing = null, dirty = false;
  const status = text => { $('#status').textContent = text; };
  function errorTarget() {
    if (editor.open) return $('#editor-error');
    if ($('#vault-export').open) return $('#export-error');
    if (detail.open) {
      let output = $('#detail-error');
      if (!output) {output=node('p');output.id='detail-error';output.setAttribute('role','alert');$('#detail-content').append(output);}
      return output;
    }
    return $('#status');
  }
  function node(tag, text, className) { const result = document.createElement(tag); if (text !== undefined) result.textContent = text; if (className) result.className = className; return result; }
  function button(text, action, className = 'secondary') { const result = node('button', text, className); result.type = 'button'; result.addEventListener('click', action); return result; }
  async function request(path, fields) {
    const response = await fetch('/vault/items'+path, fields === undefined ? {cache:'no-store'} : {
      method:'POST', headers:{'X-CSRF-TOKEN':$('meta[name="csrf-token"]').content}, body:new URLSearchParams(fields), cache:'no-store'
    });
    if (response.redirected) throw new Error('Your session ended. Sign in again.');
    let result;
    if (response.status === 401) result = {error:'Your session ended. Sign in again.',reauthenticate:true};
    else {
      try { result = await response.json(); }
      catch { throw new Error(response.status === 413 ? 'This item is too large. Shorten the contents and try again.' : response.status === 429 ? 'Too many requests. Wait a minute and try again.' : 'The service could not complete this request. Your unsaved form is still here.'); }
    }
    if (!response.ok) {
      if (result.reauthenticate) { const link = node('a','Sign in again'); link.href='/account/login?returnUrl=/vault'; errorTarget().replaceChildren(node('span',result.error+' Unsaved changes will be discarded. '),link); }
      throw new Error(result.error || 'The operation did not complete. Try again.');
    }
    return result;
  }
  async function safely(action) { try { await action(); } catch(error) { const output=errorTarget();if (!output.querySelector('a')) output.textContent=error.message || 'Operation failed.'; } }
  async function refresh() { items = await request(''); render(); }
  function render() {
    const query = $('#vault-search').value.toLocaleLowerCase();
    const deleted = $('#vault-trash').checked;
    const visible = items.filter(item => item.deleted === deleted && (item.title+' '+item.username).toLocaleLowerCase().includes(query));
    const list = $('#vault-items'); list.replaceChildren();
    if (!visible.length) {
      list.append(node('h2', query ? 'No matching items' : deleted ? 'No deleted items' : 'Your vault is ready'));
      list.append(node('p', query ? 'Try another title or username.' : deleted ? 'Deleted items are retained here until restored. Permanent deletion is not offered.' : 'Add a login, token, key, secret file or note. Only you and platform administrators can access it until you share it.'));
      return;
    }
    for (const item of visible.sort((a,b)=>a.title.localeCompare(b.title))) {
      const card = node('article',undefined,'vault-card'), content = node('div');
      content.append(node('h2',item.title),node('p',item.username||({'credential':'Login password','token':'Token','secure-note':'Secure note','key-material':'Key material','secret-file':'Secret file','offline-reference':'Offline custody reference'}[item.kind])),node('small','Updated '+new Date(item.updatedAt).toLocaleString()));
      const actions = node('div',undefined,'item-actions');
      if (!item.deleted) {
        actions.append(button('Open',()=>safely(()=>open(item))));
        if (item.canEdit) actions.append(button('Edit',()=>safely(()=>edit(item))));
      } else if (item.canManage) actions.append(button('Restore',()=>safely(async()=>{
        await request('/'+item.id+'/lifecycle',{revision:item.revision,deleted:false}); await refresh(); status('Item restored.');
      })));
      card.append(content,actions); list.append(card);
    }
  }
  function changeKind() {
    const kind = form.elements.kind.value, credential=kind==='credential', secret=credential||kind==='token', material=['key-material','secret-file'].includes(kind), offline=kind==='offline-reference';
    const fields=form.querySelector('[data-credential-fields]');fields.hidden=!secret;
    form.elements.username.closest('label').hidden=!credential;form.elements.url.closest('label').hidden=!credential;
    form.elements.password.required=secret;form.elements.note.required=kind==='secure-note';
    form.elements.note.closest('label').hidden=offline;
    form.querySelector('[data-material-fields]').hidden=!material;form.querySelector('[data-custody-fields]').hidden=!offline;
    form.elements.materialName.required=material;form.elements.custodyReference.required=offline;
  }
  function clearEditor() {
    form.reset(); editing=null; dirty=false; $('#editor-error').textContent=''; changeKind();
    form.querySelectorAll('input[data-enhanced]').forEach(input=>input.type='password');
  }
  function add() { clearEditor(); $('#editor-title').textContent='Add item'; editor.showModal(); }
  async function edit(item) {
    const payload = await request('/'+item.id+'/reveal',{});
    clearEditor(); editing=item;
    for (const name of ['kind','title','username','password','note','url']) form.elements[name].value=payload[name];
    form.elements.materialData.value=payload.material?.data||'';form.elements.materialName.value=payload.material?.name||'';
    form.elements.materialFormat.value=payload.material?.format||'raw';form.elements.unlockRecordId.value=payload.material?.unlockRecordId||'';
    form.elements.clusterId.value=payload.context?.clusterId||'';form.elements.purpose.value=payload.context?.purpose||'';
    form.elements.custodyReference.value=payload.custodyReference||'';
    $('#editor-title').textContent='Edit item'; changeKind(); editor.showModal();
  }
  async function open(item) {
    detail.querySelector('#detail-title').textContent=item.title;
    const content = $('#detail-content'); content.replaceChildren();
    content.append(node('p',item.username||'Secure item'),node('p','Reveal or copy requires a recent sign-in and is recorded in the access audit.'));
    const output = node('div',undefined,'secret-output');
    const reveal = button('Reveal contents',()=>safely(async()=>{
      const payload=await request('/'+item.id+'/reveal',{}); output.replaceChildren();
      if (['credential','token'].includes(payload.kind)) {
        const label=node('label','Password or token'), input=node('input'); input.type='password'; input.readOnly=true; input.autocomplete='off'; input.value=payload.password;
        label.append(input); output.append(label); PasswordTools.enhance(output);
      }
      if(payload.custodyReference) output.append(node('p','Offline custody: '+payload.custodyReference));
      if(payload.material) output.append(button('Download '+payload.material.name,()=>downloadMaterial(payload.material)));
      if(payload.note) output.append(node('pre',payload.note));
      if(payload.url) { const link=node('a','Open website'); link.href=payload.url; link.target='_blank'; link.rel='noopener noreferrer'; output.append(link); }
      reveal.disabled=true;
    }));
    const copy=button(item.kind==='secure-note'?'Copy secure note':'Copy password',()=>safely(async()=>{
      if (!navigator.clipboard?.writeText) throw new Error('Clipboard access unavailable. Reveal and select the value instead.');
      const payload=await request('/'+item.id+'/reveal',{}); if(payload.material||payload.custodyReference)throw new Error('Use reveal to inspect custody or download the exact bytes.');await navigator.clipboard.writeText(payload.kind==='secure-note'?payload.note:payload.password);
      status('Copied. Your clipboard may be accessible to other applications.');
    }));
    content.append(reveal);if(['credential','token','secure-note'].includes(item.kind))content.append(copy);content.append(button('Hide contents',()=>{output.replaceChildren();reveal.disabled=false;}),output);
    if(item.canManage) {
      const sharing=node('section'); sharing.append(node('h3','Share this item'));
      const grants=await request('/'+item.id+'/grants');
      sharing.append(node('p',grants.length?grants.map(g=>g.userName+' · '+(g.canEdit?'Can edit':'Can read')).join(', '):'Not shared with other household accounts.'));
      const recipients=await request('/'+item.id+'/recipients');
      const shareForm=node('form'), label=node('label','Account username'), name=node('select');
      name.name='username';name.id='share-username';name.required=true;label.htmlFor=name.id;
      const empty=node('option',recipients.length?'Select an account':'No eligible accounts');empty.value='';name.append(empty);
      for(const recipient of recipients){const option=node('option',recipient.username+(recipient.canGrant?'':' — '+recipient.state));option.value=recipient.username;name.append(option);}
      const permission=node('select'); permission.setAttribute('aria-label','Permission');
      for (const [value,text] of [['read','Can read'],['edit','Can read and edit'],['remove','Remove explicit access']]) {const option=node('option',text);option.value=value;permission.append(option);}
      const save=node('button','Save access');save.type='submit';save.disabled=true;shareForm.append(label,name,permission,save);
      function syncPermission(){const selected=recipients.find(r=>r.username===name.value);for(const option of permission.options)option.disabled=!!selected&&!selected.canGrant&&option.value!=='remove';if(selected&&!selected.canGrant)permission.value='remove';save.disabled=!selected;}
      name.addEventListener('change',syncPermission);
      sharing.append(node('p','Owners and human platform administrators retain implicit access. Create additional human accounts in Administration.'));
      shareForm.addEventListener('submit',event=>{event.preventDefault();safely(async()=>{
        await request('/'+item.id+'/grants',{username:name.value,permission:permission.value,revision:item.revision});detail.close();await refresh();status('Access updated.');
      });});
      sharing.append(shareForm);content.append(sharing,button('Move to deleted items',()=>safely(async()=>{
        if(!confirm('Move this item to deleted items? It can be restored. This does not revoke the credential at its service.'))return;
        await request('/'+item.id+'/lifecycle',{revision:item.revision,deleted:true});detail.close();await refresh();status('Item moved to deleted items. External credentials are unchanged.');
      }),'danger'));
    }
    detail.showModal();
  }
  $('#vault-add').addEventListener('click',add); $('#vault-search').addEventListener('input',render);$('#vault-trash').addEventListener('change',render);
  form.elements.kind.addEventListener('change',changeKind); form.addEventListener('input',()=>{dirty=true;});
  form.addEventListener('submit',event=>{event.preventDefault();const submit=form.querySelector('[type=submit]');submit.disabled=true;
    safely(async()=>{try {
      const values=Object.fromEntries(new FormData(form));delete values.file;
      if(!['credential','token'].includes(values.kind))values.password='';
      if(values.kind!=='credential'){values.username='';values.url='';}
      if(!['key-material','secret-file'].includes(values.kind))values.materialData='';
      if(values.kind!=='offline-reference')values.custodyReference='';else values.note='';
      if(editing)values.revision=editing.revision;
      await request(editing?'/'+editing.id+'/save':'',values);dirty=false;editor.close();await refresh();status('Item saved. Its website or service password has not been changed.');
    } finally {submit.disabled=false;}});
  });
  document.querySelectorAll('dialog [data-close]').forEach(close=>close.addEventListener('click',()=>{
    const dialog=close.closest('dialog');if(dialog===editor && dirty && !confirm('Discard unsaved changes?'))return;dialog.close();
  }));
  editor.addEventListener('cancel',event=>{if(dirty&&!confirm('Discard unsaved changes?'))event.preventDefault();});
  editor.addEventListener('close',clearEditor);detail.addEventListener('close',()=>$('#detail-content').replaceChildren());
  const generator=$('#password-generator');
  function generate(){const length=$('#generator-length');if(!length.checkValidity()){length.reportValidity();return;}try{$('#generated-password').value=PasswordTools.generate(Number(length.value));}catch(error){length.setCustomValidity(error.message);length.reportValidity();}}
  $('#generator-length').addEventListener('input',()=>$('#generator-length').setCustomValidity(''));
  $('#open-generator').addEventListener('click',()=>{generate();generator.showModal();});$('#generate-again').addEventListener('click',generate);
  $('#copy-generated').addEventListener('click',()=>safely(async()=>{await navigator.clipboard.writeText($('#generated-password').value);status('Generated password copied. Save it before leaving.');}));
  generator.addEventListener('close',()=>{$('#generated-password').value='';});
  document.addEventListener('visibilitychange',()=>{if(document.hidden){$('#detail-content').replaceChildren();if(detail.open)detail.close();$('#generated-password').value='';}});
  window.addEventListener('beforeunload',event=>{if(dirty){event.preventDefault();event.returnValue='';}});
  function downloadMaterial(material) {
    const bytes=Uint8Array.from(atob(material.data),c=>c.charCodeAt(0)),url=URL.createObjectURL(new Blob([bytes]));
    const link=node('a');link.href=url;link.download=material.name;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
    status('Downloaded plaintext secret material. Protect the file and remove it when no longer needed.');
  }
  form.elements.file.addEventListener('change',()=>safely(async()=>{
    const file=form.elements.file.files[0];if(!file)return;
    if(file.size===0||file.size>65536){form.elements.file.value='';throw new Error('Select a nonempty file of at most 64 KiB.');}
    const bytes=new Uint8Array(await file.arrayBuffer());let binary='';for(const byte of bytes)binary+=String.fromCharCode(byte);
    form.elements.materialData.value=btoa(binary);form.elements.materialName.value=file.name;dirty=true;
  }));
  const exportDialog=$('#vault-export');
  $('#vault-export-help').addEventListener('click',()=>{
    const selection=$('#export-selection');selection.replaceChildren();$('#export-command-text').textContent='';$('#copy-export-command').disabled=true;$('#export-error').textContent='';
    for(const item of items.filter(i=>!i.deleted)){
      const label=node('label',item.title),check=node('input');check.type='checkbox';check.value=item.id;label.prepend(check);selection.append(label);
    }
    exportDialog.showModal();
  });
  $('#export-command').addEventListener('click',()=>{
    const ids=[...$('#export-selection').querySelectorAll('input:checked')].map(i=>i.value),cluster=$('#export-cluster').value;
    if(!ids.length||!/^[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}$/.test(cluster)){$('#export-command-text').textContent='Select records and a cluster identifier using letters, digits, dot, underscore or dash.';return;}
    $('#export-command-text').textContent='python tools/vault-transfer.py export --origin '+location.origin+' --cluster '+cluster+' --ids '+ids.join(',')+' --output handoff.secrets.age';
    $('#copy-export-command').disabled=false;
  });
  $('#copy-export-command').addEventListener('click',()=>safely(async()=>{await navigator.clipboard.writeText($('#export-command-text').textContent);$('#export-error').textContent='Command copied. Review selected records and trusted CA before running it.';}));
  exportDialog.addEventListener('close',()=>{$('#export-selection').replaceChildren();$('#export-command-text').textContent='';});
  changeKind(); safely(refresh);
})();
