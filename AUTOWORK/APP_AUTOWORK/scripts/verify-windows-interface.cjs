// Native Tauri -> authenticated local API -> core -> controlled Win32 fixture.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {spawn,execFile}=require('node:child_process');
const exec=require('node:util').promisify(execFile);
const {chromium}=require(process.env.PLAYWRIGHT_PATH||path.resolve(path.dirname(process.execPath),'../node_modules/playwright'));
const root=path.resolve(__dirname,'../..'),out=path.join(root,'docs/validacao_janelas');
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
(async()=>{
 let browser,fixture,fixtureTitle; const report={nativeIPC:true,commands:[],pageErrors:[]};
 try {
  browser=await chromium.connectOverCDP('http://127.0.0.1:19228');
  const page=browser.contexts()[0].pages().find(p=>p.url().includes('tauri.localhost'));
  page.setDefaultTimeout(30000);page.on('pageerror',e=>report.pageErrors.push(e.message));
  await page.waitForFunction(()=>document.querySelector('#connection-label').textContent==='Núcleo disponível');
  await page.evaluate(()=>window.__TAURI__.core.invoke('stop_voice'));
  await delay(1500);
  const corePid=await page.evaluate(()=>window.__TAURI__.core.invoke('get_core_status').then(s=>s.pid));
  await exec(path.join(root,'.venv/Scripts/python.exe'),['-c',
   'import psutil,sys,pathlib; p=psutil.Process(int(sys.argv[1])); assert any(a.endswith("api.py") for a in p.cmdline()); assert pathlib.Path(p.environ()["AUTOWORK_STATE_DIR"]).resolve()==pathlib.Path(sys.argv[2]).resolve(); p.terminate()',
   String(corePid),path.join(out,'desktop-state')],{windowsHide:true});
  await page.waitForFunction(old=>document.querySelector('#diag-pid').textContent!==String(old)&&document.querySelector('#connection-label').textContent==='Núcleo disponível',corePid);
  report.reloadedCore=true;
  await page.locator('#new-chat').click();
  await page.evaluate(()=>window.__TAURI__.core.invoke('desktop_request',{action:'audio.settings',payload:{tts_enabled:false}}));
  const title='AUTOWORK Interface '+Date.now();
  fixtureTitle=title;
  fixture=spawn(path.join(root,'.venv/Scripts/python.exe'),[path.join(root,'tests/windows_fixture.py'),title],{cwd:root,windowsHide:true,stdio:['ignore','pipe','pipe']});
  const hwnd=await new Promise((resolve,reject)=>{fixture.stdout.once('data',d=>resolve(Number(String(d).trim())));fixture.once('error',reject);setTimeout(()=>reject(new Error('Fixture timeout')),10000).unref();});
  assert.ok(hwnd>0);
  await page.evaluate(()=>{window.__uiStates=[];new MutationObserver(()=>window.__uiStates.push(document.querySelector('#status-text').textContent)).observe(document.querySelector('#status-text'),{childList:true,subtree:true,characterData:true});});
  async function command(text,expected){
   const before=await page.locator('.message.assistant').count(),started=Date.now();
   await page.locator('#command-input').fill(text);await page.locator('#send-button').click();
   await page.waitForFunction(n=>document.querySelectorAll('.message.assistant').length>n,before);
   const answer=await page.locator('.message.assistant').last().innerText();
   assert.match(answer,expected);
   const metrics=await page.evaluate(()=>window.__TAURI__.core.invoke('get_core_status').then(s=>s.processing_metrics));
   report.commands.push({command:text.replace(title,'JANELA_FICTICIA'),matched:true,ms:Date.now()-started,metrics});
  }
  await command(`Minimiza a janela "${title}"`,/confirmado/);
  await command('Restaura ele',/confirmado/);
  await command(`Leia o texto da janela "${title}"`,/Total: 42/);
  await command(`Não feche a janela "${title}"`,/negativa|Não executei/);
  await page.evaluate(()=>window.__TAURI__.core.invoke('desktop_request',{action:'audio.settings',payload:{tts_enabled:true}}));
  await command(`Leia o texto da janela "${title}"`,/Total: 42/);
  let maxRMS=0,finalState='';
  for(let i=0;i<240;i++){
   const status=await page.evaluate(()=>window.__TAURI__.core.invoke('get_core_status'));
   maxRMS=Math.max(maxRMS,status.audio_level||0);finalState=status.state;
   if(finalState==='IDLE'&&maxRMS>0)break;
   await delay(200);
  }
  report.realPiperRMS=maxRMS;report.finalState=finalState;
  assert.ok(maxRMS>0,'Piper não publicou nível de áudio');assert.equal(finalState,'IDLE');
  await page.evaluate(()=>window.__TAURI__.core.invoke('desktop_request',{action:'audio.settings',payload:{tts_enabled:false}}));
  const voice=await page.evaluate(async()=>{
   const invoke=window.__TAURI__.core.invoke;
   const started=await invoke('start_voice');await new Promise(r=>setTimeout(r,1200));
   const stopped=await invoke('stop_voice');return {started:started.voice_running,stopped:!stopped.voice_running};
  });
  report.voiceControl=voice;
  // Explicitly close only the controlled fixture through the same product UI.
  await command(`Fecha a janela "${title}"`,/confirmado/);
  await page.evaluate(()=>window.__TAURI__.core.invoke('desktop_request',{action:'audio.settings',payload:{tts_enabled:true}}));
  report.states=await page.evaluate(()=>[...new Set(window.__uiStates)]);
  report.interfaceReadIndicator=report.states.includes('Lendo conteúdo');
  assert.ok(report.interfaceReadIndicator);
  report.messages=await page.locator('.message.assistant').count();
  assert.doesNotMatch(await page.locator('#message-hint').textContent(),/error sending request/);
  await page.screenshot({path:path.join(out,'desktop.png'),fullPage:true});
  fs.writeFileSync(path.join(out,'desktop.json'),JSON.stringify(report,null,2));
  console.log(JSON.stringify(report));
 } finally {
  await browser?.close();
  if(fixtureTitle)await exec(path.join(root,'.venv/Scripts/python.exe'),['-c',
   'import sys; from sistema_toke.gerenciador_janelas import BackendWindows; b=BackendWindows(); [b.operar(j,"fechar_janela") for j in b.listar() if j.classe.startswith("AUTOWORKFixture") and j.titulo==sys.argv[1]]',fixtureTitle],{cwd:root,windowsHide:true});
 }
})().catch(e=>{console.error(e);process.exitCode=1;});
