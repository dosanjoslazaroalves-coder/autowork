// Native Tauri → Rust → authenticated API → real core, using isolated data.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),{spawn,execFile}=require('node:child_process'),{promisify}=require('node:util'),assert=require('node:assert/strict');
const exec=promisify(execFile),{chromium}=require(process.env.PLAYWRIGHT_PATH||path.resolve(path.dirname(process.execPath),'../node_modules/playwright'));
const root=path.resolve(__dirname,'../..'),out=path.join(root,'APP_AUTOWORK/docs/mission07'),exe=path.resolve(process.argv[2]||path.join(root,'APP_AUTOWORK/tauri-app/src-tauri/target/debug/autowork-desktop.exe'));
const data=process.env.AUTOWORK_TEST_STATE_DIR||fs.mkdtempSync(path.join(os.tmpdir(),'autowork-native-v050-')),port=19508;
const delay=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{let app,browser;const errors=[];try{
 const started=Date.now();app=spawn(exe,[],{cwd:os.tmpdir(),windowsHide:true,env:{...process.env,AUTOWORK_STATE_DIR:data,WEBVIEW2_USER_DATA_FOLDER:path.join(data,'webview'),WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS:`--remote-debugging-port=${port}`,GROQ_API_KEY:'',GEMINI_API_KEY:'',AUTOWORK_GEMINI_ELEGIVEL:'false'},stdio:'ignore'});
 for(let i=0;;i++){try{browser=await chromium.connectOverCDP(`http://127.0.0.1:${port}`);break;}catch(error){if(i>160)throw error;await delay(500);}}
 const page=browser.contexts()[0].pages()[0];page.setDefaultTimeout(120000);page.on('pageerror',e=>errors.push(e.message));
 await page.waitForFunction(()=>document.querySelector('#connection-label')?.textContent==='Núcleo disponível');
 const startup=Date.now()-started;
 await page.locator('#command-input').fill('que horas são');await page.locator('#send-button').click();
 await page.waitForFunction(()=>document.querySelectorAll('.message.assistant').length>=1);
 let maximum=0,lastState='';
 for(let i=0;i<180;i++){const value=await page.evaluate(()=>window.__TAURI__.core.invoke('get_core_status'));maximum=Math.max(maximum,value.audio_level||0);lastState=value.state;if(lastState==='IDLE'&&maximum>0)break;await delay(250);}
 assert.equal(lastState,'IDLE');assert.ok(maximum>0,'No RMS from actual Piper');
 const initial=await page.evaluate(()=>window.__TAURI__.core.invoke('desktop_request',{action:'desktop'}));
 assert.equal(initial.messages.filter(m=>m.role==='assistant').length,1);
 await page.locator('#open-quick').click();
 let quick;
 for(let i=0;!quick&&i<40;i++){quick=browser.contexts().flatMap(c=>c.pages()).find(p=>p!==page&&p.url().includes('quick=1'));if(!quick)await delay(250);}
 assert.ok(quick,'Quick window missing');await quick.waitForFunction(()=>document.querySelector('#connection-label').textContent==='Núcleo disponível');
 const shared=await quick.evaluate(()=>window.__TAURI__.core.invoke('desktop_request',{action:'desktop'}));assert.equal(shared.active_conversation,initial.active_conversation);assert.equal(shared.messages.length,initial.messages.length);
 const pids=await Promise.all([page,quick].map(p=>p.evaluate(()=>window.__TAURI__.core.invoke('get_core_status').then(s=>s.pid))));assert.equal(pids[0],pids[1]);
 await quick.locator('#command-input').fill('que dia é hoje');await quick.locator('#send-button').click();await page.waitForFunction(()=>document.querySelectorAll('.message.assistant').length===2);
 for(let i=0;i<80;i++){const s=await page.evaluate(()=>window.__TAURI__.core.invoke('get_core_status'));if(s.state==='IDLE')break;await delay(250);}
 const shortcut=await page.evaluate(()=>window.__TAURI__.core.invoke('quick_shortcut_status'));assert.ok(shortcut.registered,JSON.stringify(shortcut));
 const voice=await page.evaluate(async()=>{const invoke=window.__TAURI__.core.invoke;const started=await invoke('start_voice');let stopped=await invoke('stop_voice');for(let i=0;stopped.voice_running&&i<40;i++){await new Promise(r=>setTimeout(r,250));stopped=await invoke('get_core_status');}return {started:started.voice_running,stopped:!stopped.voice_running};});assert.ok(voice.started&&voice.stopped,JSON.stringify(voice));
 // Terminate only the owned Python core. Rust must reconnect without replaying requests.
 const before=await page.evaluate(()=>window.__TAURI__.core.invoke('desktop_request',{action:'desktop'}));
 const corePid=await page.evaluate(()=>window.__TAURI__.core.invoke('get_core_status').then(s=>s.pid));const python=path.join(root,'.venv/Scripts/python.exe');
 const restartStart=Date.now();await exec(python,['-c','import psutil,sys; p=psutil.Process(int(sys.argv[1])); assert p.name().lower() in {"python.exe","autowork-api.exe"}; p.terminate()',String(corePid)],{windowsHide:true});
 await page.waitForFunction(old=>document.querySelector('#diag-pid').textContent!==String(old)&&document.querySelector('#connection-label').textContent==='Núcleo disponível',corePid);
 const after=await page.evaluate(()=>window.__TAURI__.core.invoke('desktop_request',{action:'desktop'}));assert.equal(after.messages.length,before.messages.length);assert.equal(after.active_conversation,before.active_conversation);
 await page.screenshot({path:path.join(out,'native-v050.png'),fullPage:true});
 await quick.screenshot({path:path.join(out,'quick-v050.png'),fullPage:true});
 const renderer=await page.locator('#orb-canvas').evaluate(canvas=>{const gl=canvas.getContext('webgl');const e=gl?.getExtension('WEBGL_debug_renderer_info');return e?gl.getParameter(e.UNMASKED_RENDERER_WEBGL):'unavailable';});
 const report={exe,workingDirectory:os.tmpdir(),stateDirectory:data,startupMs:startup,nativeIPC:true,protocol:initial.protocol,realCore:true,realPiper:true,maxRMS:maximum,voiceControls:voice,sharedCorePid:pids[0],sharedSession:true,quickWindow:true,shortcut,reconnectionMs:Date.now()-restartStart,historyPreserved:true,automaticReplay:false,renderer,pageErrors:errors};
 assert.deepEqual(errors,[]);fs.writeFileSync(path.join(out,`native-validation${process.argv[3]||''}.json`),JSON.stringify(report,null,2));console.log(JSON.stringify(report));
 }finally{
 await browser?.close();
 if(app&&app.exitCode===null){try{await exec('powershell.exe',['-NoProfile','-ExecutionPolicy','Bypass','-File',path.join(__dirname,'native-window.ps1'),'-ProcessId',String(app.pid),'-Action','close'],{windowsHide:true});}catch{}await Promise.race([new Promise(r=>app.once('exit',r)),delay(10000)]);if(app.exitCode===null)app.kill();}
 }
})().catch(error=>{console.error(error);process.exitCode=1;});
