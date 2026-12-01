// Starts exactly one owned desktop and measures its full process tree.
const fs=require('node:fs'),path=require('node:path'),{spawn,execFile}=require('node:child_process'),{promisify}=require('node:util');
const exec=promisify(execFile),{chromium}=require(process.env.PLAYWRIGHT_PATH||path.resolve(path.dirname(process.execPath),'../node_modules/playwright'));
const root=path.resolve(__dirname,'../..'),out=path.join(root,'APP_AUTOWORK/docs/mission07'),python=path.join(root,'.venv/Scripts/python.exe');
const exe=path.resolve(process.argv[2]),phase=process.argv[3]||'v050',port=19507;
const delay=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{let app,browser;try{
 const started=Date.now();app=spawn(exe,[],{cwd:path.dirname(exe),windowsHide:true,env:{...process.env,WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS:`--remote-debugging-port=${port}`,GROQ_API_KEY:'',GEMINI_API_KEY:'',AUTOWORK_GEMINI_ELEGIVEL:'false'},stdio:'ignore'});
 for(let i=0;;i++){try{browser=await chromium.connectOverCDP(`http://127.0.0.1:${port}`);break;}catch(error){if(i>120)throw error;await delay(500);}}
 const page=browser.contexts()[0].pages()[0];page.setDefaultTimeout(120000);
 await page.waitForFunction(()=>document.querySelector('#connection-label')?.textContent==='Núcleo disponível');
 await page.waitForTimeout(5000);
 const info=await page.evaluate(()=>({visibility:document.visibilityState,fps:document.querySelector('#diag-fps')?.textContent,rtt:document.querySelector('#diag-rtt')?.textContent,pythonPid:document.querySelector('#diag-pid')?.textContent}));
 info.startupObservedMs=Date.now()-started;info.pid=app.pid;info.exe=exe;info.note='Startup includes readiness polling and five seconds of settling; one sample, not a percentile.';
 await page.screenshot({path:path.join(out,`${phase}-native.png`),fullPage:true});
 console.log((await exec(python,[path.join(__dirname,'measure-desktop.py'),String(app.pid),`${phase}-visible-controlled`],{windowsHide:true})).stdout.trim());
 await exec('powershell.exe',['-NoProfile','-ExecutionPolicy','Bypass','-File',path.join(__dirname,'native-window.ps1'),'-ProcessId',String(app.pid),'-Action','minimize'],{windowsHide:true});
 await delay(2000);
 console.log((await exec(python,[path.join(__dirname,'measure-desktop.py'),String(app.pid),`${phase}-minimized-controlled`],{windowsHide:true})).stdout.trim());
 await exec('powershell.exe',['-NoProfile','-ExecutionPolicy','Bypass','-File',path.join(__dirname,'native-window.ps1'),'-ProcessId',String(app.pid),'-Action','restore'],{windowsHide:true});
 fs.writeFileSync(path.join(out,`${phase}-native-info.json`),JSON.stringify(info,null,2));console.log(JSON.stringify(info));
 }finally{await browser?.close();if(app&&app.exitCode===null){try{await exec('powershell.exe',['-NoProfile','-ExecutionPolicy','Bypass','-File',path.join(__dirname,'native-window.ps1'),'-ProcessId',String(app.pid),'-Action','close'],{windowsHide:true});}catch{}await Promise.race([new Promise(r=>app.once('exit',r)),delay(10000)]);if(app.exitCode===null)app.kill();}}
})().catch(error=>{console.error(error);process.exitCode=1;});
