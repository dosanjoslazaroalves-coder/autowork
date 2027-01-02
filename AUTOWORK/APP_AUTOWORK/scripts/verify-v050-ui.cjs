// Real Python API + browser UI. Tauri IPC is adapted here; native IPC is tested separately.
const path=require('node:path'),fs=require('node:fs'),http=require('node:http'),os=require('node:os');
const {spawn}=require('node:child_process');const assert=require('node:assert/strict');const {randomUUID}=require('node:crypto');
const {chromium}=require(process.env.PLAYWRIGHT_PATH||'playwright-core');
const root=path.resolve(__dirname,'../..'),web=path.join(root,'APP_AUTOWORK/tauri-app/web');
const out=process.env.AUTOWORK_UI_REPORT_DIR||path.join(root,'APP_AUTOWORK/docs/mission07');
const python=process.env.PYTHON_EXECUTABLE||path.join(root,'.venv/Scripts/python.exe');
const expectCanvas = process.env.AUTOWORK_UI_RENDERER === 'canvas';
const data=fs.mkdtempSync(path.join(os.tmpdir(),'autowork-v050-ui-'));const token=randomUUID();
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function freePort(){const server=http.createServer();await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));const port=server.address().port;await new Promise(resolve=>server.close(resolve));return port;}
(async()=>{
 let child,browser,server,poll,port;const errors=[];let cursor=0;
 async function stopCore() {
  if (!child || child.exitCode !== null || child.signalCode !== null) return child?.exitCode;
  const exiting = new Promise(resolve => child.once('exit', resolve));
  const timeout = setTimeout(() => child.kill(), 10000);
  child.stdin.end('shutdown\n');
  try {
   return await exiting;
  } finally {
   clearTimeout(timeout);
  }
 }
 try{
  fs.mkdirSync(out,{recursive:true});
  const logPath = path.join(out, 'ui-api.log');
  fs.writeFileSync(logPath, '');
  async function api(route,method='GET',body,key){const response=await fetch(`http://127.0.0.1:${port}${route}`,{method,headers:{Authorization:`Bearer ${token}`,'Content-Type':'application/json',...(key?{'Idempotency-Key':key}:{})},...(body===undefined?{}:{body:JSON.stringify(body)}),signal:AbortSignal.timeout(15000)});const value=await response.json();if(!response.ok)throw new Error(typeof value.detail==='string'?value.detail:JSON.stringify(value.detail));return value;}
  async function startCore() {
    port = await freePort();
    const log = fs.openSync(logPath, 'a');
    try {
      child = spawn(python, [path.join(root, 'APP_AUTOWORK/python/api.py')], {
        cwd: root,
        windowsHide: true,
        env: {
          ...process.env,
          AUTOWORK_API_HOST: '127.0.0.1',
          AUTOWORK_API_PORT: String(port),
          AUTOWORK_SESSION_TOKEN: token,
          AUTOWORK_STATE_DIR: data,
          AUTOWORK_CONFIG_FILE: path.join(data, 'no-credentials.env'),
          AUTOWORK_TTS_ENABLED: '0',
          AUTOWORK_PARENT_PID: String(process.pid),
          CHAVE_API_INTERPRETADOR: '',
          GROQ_API_KEY: '',
          GOOGLE_API_KEY: '',
          GEMINI_API_KEY: '',
          AUTOWORK_GEMINI_ELEGIVEL: 'false',
        },
        stdio: ['pipe', 'ignore', log],
      });
    } finally {
      fs.closeSync(log);
    }
    const readyBy = Date.now() + 120000;
    for (;;) {
      try {
        await api('/health');
        return;
      } catch (error) {
        if (child.exitCode !== null || Date.now() >= readyBy) {
          throw new Error(`Python API did not start. See ${logPath}.`, {cause: error});
        }
        await delay(250);
      }
    }
  }
  await startCore();
  server=http.createServer((req,res)=>{const pathname=new URL(req.url,'http://localhost').pathname;const file=path.resolve(web,'.'+(pathname==='/'?'/index.html':decodeURIComponent(pathname)));if(!file.startsWith(web+path.sep)){res.writeHead(403);return res.end();}try{res.setHeader('Content-Type',file.endsWith('.js')?'text/javascript':file.endsWith('.css')?'text/css':file.endsWith('.ttf')?'font/ttf':'text/html');res.end(fs.readFileSync(file));}catch{res.writeHead(404);res.end();}});
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  browser = await chromium.launch({
    channel: 'msedge',
    headless: true,
    chromiumSandbox: true,
    args: expectCanvas ? ['--disable-webgl'] : [],
  });
  const context=await browser.newContext({viewport:{width:1440,height:940}});const page=await context.newPage();page.setDefaultTimeout(30000);page.on('pageerror',error=>errors.push(error.message));
  const email = 'teste@example.invalid';
  const password = 'Cadastro-de-teste-42';
  const legacyEmail = 'conta-anterior@example.invalid';
  const newPassword = 'Nova-senha-de-teste-42';
  const authCalls = [];
  let registrationConfirmed = false, recoveryVerified = false;
  let account = {configured:true,email:null,profile_key:null,active:false,legacy_available:false,remember_supported:true};
  await page.exposeBinding('nativeInvoke',async(_source,action,p={})=>{
   if(action.startsWith('account_')) authCalls.push(action);
   if(action==='account_status')return account;
   if (action==='account_request_password_code') {
     assert.equal(p.email, legacyEmail);
     return;
   }
   if (action==='account_verify_password_code') {
     assert.deepEqual(p, {email:legacyEmail,code:'654321'});
     recoveryVerified = true;
     return;
   }
   if (action==='account_set_password') {
     assert.equal(recoveryVerified, true);
     assert.deepEqual(p, {password:newPassword,confirmation:newPassword});
     return;
   }
   if (action==='account_register') {
     assert.deepEqual(p.registration, {name:'Pessoa Teste',preferredName:'Lu',gender:'prefiro_nao_informar',
       email,emailConfirmation:email,password,passwordConfirmation:password});
     return;
   }
   if(action==='account_verify_signup'){
     assert.equal(p.email, email);
     if(p.code!=='123456')throw new Error('Código inválido ou expirado.');
     registrationConfirmed = true;
     account = {...account,email:p.email,profile_key:'test:account'};
     return account;
   }
   if(action==='account_sign_in') {
     assert.equal(registrationConfirmed, true);
     assert.equal(p.email, email);
     if(p.password!==password)throw new Error('E-mail ou senha inválidos.');
     account = {...account,email:p.email,profile_key:'test:account'};
     return account;
   }
   if(action==='account_open_profile'){assert.equal(p.importLegacy,false);account={...account,active:true};return account;}
   if(action==='account_sign_out'){account={...account,email:null,profile_key:null,active:false};return;}
   assert.equal(account.active,true,`Workspace IPC before login: ${action}`);
   if(action==='get_core_status')return api('/api/status');
   if(action==='send_command')return api('/api/command','POST',{texto:p.texto,attachment_ids:p.attachmentIds||[],allow_external:Boolean(p.allowExternal)},p.requestId);
   if(action==='start_voice')throw new Error('Microfone indisponível no teste de contingência');
   if(action==='stop_voice')return api('/api/voice/stop','POST',{});
   if(action==='quick_shortcut_status'||action==='set_quick_shortcut')return {shortcut:p.shortcut||'Control+Space',registered:true};
   if(action==='subscribe_core'||action==='open_quick')return true;
   assert.equal(action,'desktop_request');const b=p.payload||{};
   if(p.action==='routines')return api('/api/routines');
   if(p.action==='routine.change')return api('/api/routines/change','POST',b);
   if(p.action==='routine.save')return api('/api/routines','POST',b);
   const map={desktop:['/api/desktop'],conversations:['/api/conversations?search='+encodeURIComponent(b.search||'')],messages:['/api/messages?limit=100'+(b.before?'&before='+b.before:'')],memory:['/api/memory'],productivity:['/api/productivity'],'conversation.new':['/api/conversations','POST',b],'conversation.select':[`/api/conversations/${b.id}/select`,'POST',{}],'conversation.rename':[`/api/conversations/${b.id}`,'PATCH',{title:b.title}],'conversation.export':[`/api/conversations/${b.id}/export`],'messages.import':['/api/messages/import','POST',b],'memory.save':['/api/memory','POST',b],'memory.delete':[`/api/memory/${b.id}`,'DELETE'],'favorite.save':['/api/favorites','POST',b],'favorite.delete':[`/api/favorites/${b.id}`,'DELETE'],'plugin.set':[`/api/plugins/${b.id}`,'POST',{enabled:b.enabled}],'attachment.add':['/api/attachments','POST',b],'attachment.remove':[`/api/attachments/${b.id}`,'DELETE'],'audio.devices':['/api/audio/devices'],'audio.settings':['/api/audio/settings','PUT',b],'audio.test':['/api/audio/test','POST',{}],'audio.calibrate':['/api/audio/calibrate','POST',{}],'task.cancel':['/api/tasks/cancel','POST',{}],'request.status':[`/api/requests/${b.id}`]};assert.ok(map[p.action],p.action);return api(...map[p.action]);
  });
  await page.addInitScript(()=>{window.__listeners={};window.__TAURI__={app:{getVersion:async()=> '0.5.6-test.9'},core:{Channel:class{constructor(){window.__channel=this;}},invoke:(name,payload)=>window.nativeInvoke(name,payload)},event:{listen:async(name,callback)=>{window.__listeners[name]=callback;return ()=>delete window.__listeners[name];}}};});
  await page.goto(`http://127.0.0.1:${server.address().port}`, {waitUntil: 'domcontentloaded', timeout: 60000});
  await page.getByRole('button',{name:'Definir ou recuperar senha'}).click();
  await page.locator('#recover-email').fill(legacyEmail);
  await page.getByRole('button',{name:'Enviar código'}).click();
  await page.locator('#account-code').fill('654321');
  await page.getByRole('button',{name:'Confirmar código'}).click();
  await page.locator('#recover-password').fill(newPassword);
  await page.locator('#recover-password-confirmation').fill(newPassword);
  await page.getByRole('button',{name:'Salvar senha'}).click();
  await page.waitForFunction(()=>document.querySelector('#account-status').textContent.includes('Senha salva'));
  assert.equal(await page.locator('.app-shell').isVisible(), false);

  await page.getByRole('button',{name:'Criar conta',exact:true}).click();
  const registrationForm = page.locator('#account-register-form');
  await registrationForm.getByLabel('Nome',{exact:true}).fill('Pessoa Teste');
  const preferredName = registrationForm.getByLabel('Como gostaria de ser chamado?', {exact:true});
  assert.equal(await preferredName.getAttribute('required'), null);
  await preferredName.fill('  Lu  ');
  await registrationForm.getByLabel('Gênero',{exact:true}).selectOption('prefiro_nao_informar');
  await registrationForm.getByLabel('E-mail',{exact:true}).fill(email);
  await registrationForm.getByLabel('Confirmar e-mail',{exact:true}).fill('diferente@example.invalid');
  await registrationForm.getByLabel('Senha',{exact:true}).fill(password);
  await registrationForm.getByLabel('Confirmar senha',{exact:true}).fill(password);
  await registrationForm.getByRole('button',{name:'Criar conta',exact:true}).click();
  await page.waitForFunction(()=>document.querySelector('#account-status').textContent.includes('endereços de e-mail'));
  await registrationForm.getByLabel('Confirmar e-mail',{exact:true}).fill(email);
  await registrationForm.getByLabel('Confirmar senha',{exact:true}).fill('Não-corresponde-42');
  await registrationForm.getByRole('button',{name:'Criar conta',exact:true}).click();
  await page.waitForFunction(()=>document.querySelector('#account-status').textContent.includes('senhas precisam'));
  assert.equal(authCalls.includes('account_register'), false);
  await registrationForm.getByLabel('Confirmar senha',{exact:true}).fill(password);
  await registrationForm.getByRole('button',{name:'Criar conta',exact:true}).click();
  assert.equal(await page.locator('.app-shell').isVisible(), false);
  await page.locator('#account-code').fill('999999');
  await page.getByRole('button',{name:'Confirmar código'}).click();
  await page.waitForFunction(()=>document.querySelector('#account-status').textContent.includes('Código inválido'));
  await page.locator('#account-code').fill('123456');
  await page.getByRole('button',{name:'Confirmar código'}).click();
  await page.waitForFunction(()=>document.querySelector('#connection-label').textContent==='Núcleo disponível');
  await page.locator('#footer-version').waitFor({state:'visible'});
  assert.equal(await page.locator('#footer-version').textContent(), '0.5.6-test.9');
  assert.equal(await page.locator('#about-version').textContent(), ' · 0.5.6-test.9');
  await page.locator('#active-account summary').click();
  await page.locator('#account-sign-out').click();
  await page.locator('#account-email').waitFor({state:'visible'});
  await page.locator('#account-email').fill(email);
  const signInStart = authCalls.length;
  await page.locator('#account-password').fill('Senha-errada-42');
  await page.getByRole('button', {name: 'Entrar', exact: true}).click();
  await page.waitForFunction(()=>document.querySelector('#account-status').textContent.includes('E-mail ou senha inválidos'));
  await page.locator('#account-password').fill(password);
  await page.getByRole('button', {name: 'Entrar', exact: true}).click();
  await page.waitForFunction(() => document.querySelector('#connection-label').textContent === 'Núcleo disponível');
  assert.equal(await page.locator('#account-code-form').isVisible(), false);
  assert.deepEqual(authCalls.slice(signInStart).filter(action=>action!=='account_open_profile'),
    ['account_sign_in','account_sign_in']);

  const routine = await api('/api/routines', 'POST', {
    title: 'Arquivos de teste',
    due: new Date(Date.now() + 86400000).toISOString(),
    reminder: 15,
    recurrence: 'semanal',
    actions: [{kind: 'files', operations: [{operation: 'move', source: 'origem.txt', destination: 'destino.txt', fingerprint: 'teste'}]}],
  });
  await api('/api/routines/change', 'POST', {id: routine.id, operation: 'confirmar'});
  await page.locator('[data-page="routines"]').click();
  const routineCard = page.locator('#routine-list article').filter({hasText: routine.id});
  await routineCard.getByRole('button', {name: 'Editar plano'}).click();
  assert.equal(await page.locator('#routine-reminder').inputValue(), '15');
  assert.equal(await page.locator('#routine-repeat').inputValue(), 'semanal');
  assert.equal(await page.locator('#routine-actions').evaluate(input => input.readOnly), true);
  assert.deepEqual(JSON.parse(await page.locator('#routine-actions').inputValue()), routine.actions);
  const newTitle = 'Arquivos de teste renomeados';
  await page.locator('#routine-title').fill(newTitle);
  await page.locator('#routine-save').click();
  await routineCard.getByRole('heading', {name: newTitle, exact: true}).waitFor();
  const {items: savedRoutines} = await api('/api/routines');
  assert.deepEqual(savedRoutines.find(item => item.id === routine.id), {
    ...routine, title: newTitle, state: 'pendente',
  });
  assert.equal(await page.locator('#routine-actions').evaluate(input => input.readOnly), false);
  await page.locator('[data-page="home"]').click();
  let polling=false, suppressPoll=false;poll=setInterval(async()=>{if(polling||suppressPoll)return;polling=true;try{const value=await api(`/api/events?after=${cursor}`);cursor=value.cursor;await page.evaluate(batch=>window.__channel?.onmessage?.(batch),value);}catch{}finally{polling=false;}},40);
  await page.locator('#command-input').fill('que horas são');await page.locator('#send-button').click();await page.waitForFunction(()=>document.querySelectorAll('.message.assistant').length===1);assert.equal(await page.locator('.message.user').count(),1);
  await page.waitForTimeout(250);assert.equal(await page.locator('.message.assistant').count(),1);
  await page.screenshot({path:path.join(out,'central-v050.png'),fullPage:true});
  const webgl = await page.locator('#orb-stage').evaluate(stage => !stage.classList.contains('fallback'));
  assert.equal(webgl, !expectCanvas, expectCanvas ? 'Canvas fallback did not activate.' : 'WebGL shader failed.');
  if (expectCanvas) {
    await page.locator('#orb-fallback-canvas').waitFor({state: 'visible'});
    await page.waitForFunction(() => {
      const canvas = document.querySelector('#orb-fallback-canvas');
      const context = canvas.getContext('2d');
      return context?.getImageData(canvas.width >> 1, canvas.height >> 1, 1, 1).data[3] > 0;
    });
  }
  suppressPoll = true;
  const coreStatus = await api('/api/status');
  const audioSamples = [
    {label:'atual', state:'FALANDO', source:'piper', age:50, visible:true},
    {label:'expirada', state:'FALANDO', source:'piper', age:2000, visible:false},
    {label:'ociosa', state:'IDLE', source:null, age:50, visible:false},
  ];
  for (const sample of audioSamples) {
    const result = await page.waitForFunction(({coreStatus, sample}) => {
      const metrics = JSON.parse(document.querySelector('#processing-metrics').textContent || '{}');
      if (metrics.processamento?.amostra_teste === sample.label) return metrics;
      window.__channel.onmessage({version:1,events:[],snapshot:{
        ...coreStatus,
        state: sample.state,
        audio_source: sample.source,
        audio_timestamp: new Date(Date.now() - sample.age).toISOString(),
        processing_metrics: {amostra_teste:sample.label},
      }});
      return false;
    }, {coreStatus, sample});
    const {idade_amostra_pcm_ms: sampleAge} = await result.jsonValue();
    if (sample.visible) assert.ok(sampleAge >= 50 && sampleAge <= 1000);
    else assert.equal(sampleAge, null);
  }
  suppressPoll = false;
  await page.locator('#toggle-voice').click();await page.waitForFunction(()=>document.querySelector('#toast').textContent.includes('Microfone indisponível'));assert.equal(await page.locator('#send-button').isDisabled(),true);await page.locator('#command-input').fill('que dia é hoje');assert.equal(await page.locator('#send-button').isEnabled(),true);await page.locator('#command-input').fill('');
  await page.keyboard.press('Control+k');assert.ok(await page.locator('#command-palette').isVisible());await page.locator('#palette-search').fill('Horário local');await page.keyboard.press('ArrowDown');await page.keyboard.press('Enter');await page.waitForFunction(()=>document.querySelectorAll('.message.assistant').length===2);
  await page.locator('[data-page="memory"]').click();await page.locator('#memory-content').fill('Prefiro respostas curtas');await page.locator('#memory-form button.primary').click();await page.waitForFunction(()=>document.querySelector('#memory-list').textContent.includes('Prefiro respostas curtas'));assert.ok((await page.locator('#memory-list').innerText()).includes('Somente armazenamento local'));
  await page.locator('[data-page="productivity"]').click();await page.locator('#favorite-name').fill('Meu horário');await page.locator('#favorite-command').fill('que horas são');await page.locator('#favorite-manual').fill('10');await page.locator('#favorite-form button.primary').click();await page.waitForFunction(()=>document.querySelector('#favorites-list').textContent.includes('Meu horário'));
  await page.locator('[data-page="home"]').click();await page.locator('#attachment-input').setInputFiles({name:'contexto.md',mimeType:'text/markdown',buffer:Buffer.from('Informação de teste')});await page.waitForFunction(()=>document.querySelector('#attachment-preview').textContent.includes('Texto extraído'));await page.locator('#attachment-preview button').click();
  await page.locator('#attachment-input').setInputFiles({name:'imagem.png',mimeType:'image/png',buffer:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAE0lEQVR4nGP8//8/AwMDEwMYAAAkBgMBXaJOiAAAAABJRU5ErkJggg==','base64')});await page.waitForFunction(()=>document.querySelector('#attachment-preview').textContent.includes('análise indisponível'));assert.equal(await page.locator('#attachment-preview img').count(),1);await page.locator('#attachment-preview button').click();
  const markdown=await page.evaluate(async()=>{const {renderMessageContent}=await import('/js/message-content.js');const box=document.createElement('div');renderMessageContent(box,'<img src=x onerror=alert(1)>\n**forte**\n```js\n<script>alert(1)</script>\n```');return {unsafe:box.querySelectorAll('img,script').length,bold:box.querySelector('strong')?.textContent};});assert.deepEqual(markdown,{unsafe:0,bold:'forte'});
  await page.locator('[data-page="settings"]').click();const scales=[];
  for(const scale of ['100','125','150','175','200']){await page.locator('#text-scale').selectOption(scale);await page.waitForTimeout(100);const bounds=await page.evaluate(()=>({document:document.documentElement.scrollWidth,width:innerWidth,panel:document.querySelector('#page-settings').scrollWidth,panelWidth:document.querySelector('#page-settings').clientWidth}));assert.ok(bounds.document<=bounds.width+1,JSON.stringify({scale,bounds}));assert.ok(bounds.panel<=bounds.panelWidth+1,JSON.stringify({scale,bounds}));scales.push({scale,...bounds});}
  await page.screenshot({path:path.join(out,'acessibilidade-200.png'),fullPage:true});
  await page.locator('#text-scale').selectOption('100');await page.locator('#graphics-profile').selectOption('accessible');assert.ok(await page.locator('#reduce-motion').isChecked());assert.equal(await page.locator('#particles-enabled').isChecked(),false);
  await page.locator('#text-scale').selectOption('100');await page.locator('#graphics-profile').selectOption('balanced');await page.locator('#reduce-motion').uncheck();await page.locator('#particles-enabled').check();
  for(const width of [1440,900,760]){await page.setViewportSize({width,height:940});for(const scale of ['100','125','150','175','200']){await page.locator('#text-scale').selectOption(scale);await page.locator('[data-page="home"]').click();const bounds=await page.evaluate(()=>({all:document.documentElement.scrollWidth,width:innerWidth,panel:document.querySelector('#page-home').scrollWidth,panelWidth:document.querySelector('#page-home').clientWidth}));assert.ok(bounds.all<=bounds.width+1,JSON.stringify({width,scale,bounds}));assert.ok(bounds.panel<=bounds.panelWidth+1,JSON.stringify({width,scale,bounds}));await page.locator('[data-page="settings"]').click();}}
  await page.setViewportSize({width:1440,height:940});await page.locator('#text-scale').selectOption('100');
  await page.locator('[data-page="history"]').click();await page.locator('#history-search').fill('que horas');await page.waitForFunction(()=>document.querySelector('#history-list').textContent.includes('mensagens'));
  await page.locator('[data-page="home"]').click();await page.evaluate(()=>window.__listeners['core://connection']({payload:{state:'disconnected'}}));assert.ok(await page.locator('#send-button').isDisabled());await page.locator('#command-input').fill('Rascunho preservado');await page.evaluate(()=>window.__listeners['core://connection']({payload:{state:'ready'}}));await page.waitForTimeout(300);assert.equal(await page.locator('#command-input').inputValue(),'Rascunho preservado');
  await page.locator('#command-input').fill('');const before=await page.locator('.message').count();await page.reload();await page.waitForFunction(()=>document.querySelector('#connection-label').textContent==='Núcleo disponível');await page.waitForFunction(n=>document.querySelectorAll('.message').length===n,before);

  const conversationsBefore = await api('/api/conversations');
  const messagesBefore = await api('/api/messages');
  assert.ok(messagesBefore.items.length > 0);
  const retainedRoutine = await api('/api/routines', 'POST', {title: 'Rotina que deve permanecer'});
  await page.locator('[data-page="routines"]').click();
  await routineCard.waitFor();
  const deleteButton = routineCard.getByRole('button', {name: 'Excluir rotina', exact: true});
  assert.equal(await deleteButton.count(), 0);
  await assert.rejects(
    () => api('/api/routines/change', 'POST', {id: routine.id, operation: 'excluir'}),
    /Só é possível excluir rotinas canceladas/,
  );
  await routineCard.getByRole('button', {name: 'Cancelar', exact: true}).click();
  const deleteDialog = page.getByRole('dialog', {name: 'Excluir rotina cancelada?'});
  await deleteButton.click();
  await deleteDialog.getByText(newTitle, {exact: true}).waitFor();
  await deleteDialog.getByRole('button', {name: 'Manter rotina'}).click();
  await deleteDialog.waitFor({state: 'hidden'});
  assert.equal(await routineCard.count(), 1);
  await deleteButton.click();
  await deleteDialog.getByRole('button', {name: 'Excluir definitivamente'}).click();
  await routineCard.waitFor({state: 'detached'});
  assert.deepEqual((await api('/api/routines')).items, [retainedRoutine]);

  await page.locator('#active-account summary').click();
  await page.locator('#account-sign-out').click();
  await page.locator('#account-email').waitFor({state:'visible'});
  assert.equal(await page.locator('.app-shell').isVisible(),false);
  assert.equal(await page.locator('.message').count(),0);
  clearInterval(poll);
  assert.equal(await stopCore(), 0);
  await startCore();
  await page.reload();
  await page.locator('#account-email').fill(email);
  await page.locator('#account-password').fill(password);
  await page.getByRole('button', {name: 'Entrar', exact: true}).click();
  await page.waitForFunction(() => document.querySelector('#connection-label').textContent === 'Núcleo disponível');
  assert.equal(await page.locator('#account-code-form').isVisible(), false);
  await page.locator('[data-page="routines"]').click();
  await page.locator('#routine-list').getByRole('heading', {name: retainedRoutine.title, exact: true}).waitFor();
  assert.equal(await routineCard.count(), 0);
  assert.deepEqual((await api('/api/routines')).items, [retainedRoutine]);
  await page.locator('[data-page="history"]').click();
  await page.locator('#history-list').getByText(`${messagesBefore.items.length} mensagens`, {exact: false}).waitFor();
  assert.deepEqual(await api('/api/conversations'), conversationsBefore);
  assert.deepEqual(await api('/api/messages'), messagesBefore);
  assert.deepEqual(errors,[]);
  const report={backend:'real Python/core; external providers disabled',transport:'Tauri IPC adapter',command:true,deduplication:true,routineRename:true,routineDeleteAfterRestart:true,historyAfterRestart:true,memory:true,favorites:true,attachments:true,safeMarkdown:true,webgl,scales,reducedMotion:true,keyboardPalette:true,unavailableMicrophoneFallback:true,diagnosticAudioSamples:true,reconnectionUI:true,historyAfterReload:true,pageErrors:errors};fs.writeFileSync(path.join(out,'ui-validation.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
 }finally{
  clearInterval(poll);await browser?.close();await new Promise(resolve=>server?.close(resolve)||resolve());
  await stopCore();
  const resolved=path.resolve(data);if(resolved.startsWith(path.resolve(os.tmpdir())+path.sep)&&path.basename(resolved).startsWith('autowork-v050-ui-'))fs.rmSync(resolved,{recursive:true,force:true});
 }
})().catch(error=>{console.error(error);process.exitCode=1;});
