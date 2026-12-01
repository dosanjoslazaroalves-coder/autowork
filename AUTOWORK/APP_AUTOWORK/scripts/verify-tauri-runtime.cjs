// Requires a WebView2 diagnostic port enabled only for this test process.
const {chromium} = require(process.env.PLAYWRIGHT_PATH || 'playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
(async () => {
  const browser = await chromium.connectOverCDP('http://127.0.0.1:19226');
  const page = browser.contexts()[0].pages()[0];
  page.setDefaultTimeout(120000);
  const started = Date.now();
  await page.waitForFunction(() => document.querySelector('#connection-label')?.textContent === 'Núcleo disponível', {timeout:120000});
  const before = await page.locator('.message.assistant').count();
  await page.locator('#command-input').fill('que horas são');
  await page.locator('#send-button').click();
  await page.waitForFunction(n => document.querySelectorAll('.message.assistant').length > n, before);
  const response = await page.locator('.message.assistant').last().innerText();
  assert.ok(response.length > 10);
  assert.equal(await page.locator('.message.user .message-status.uncertain').count(),0);
  await page.waitForTimeout(1000);
  let maxAudioLevel = 0;
  let finalState;
  for (let sample = 0; sample < 240; sample++) {
    const status = await page.evaluate(() => window.__TAURI__.core.invoke('get_core_status'));
    maxAudioLevel = Math.max(maxAudioLevel, Number(status.audio_level) || 0);
    finalState = status.state;
    if (finalState === 'IDLE' && maxAudioLevel > 0) break;
    await page.waitForTimeout(250);
  }
  assert.equal(finalState, 'IDLE', 'TTS did not finish');
  assert.ok(maxAudioLevel > 0, 'No RMS from actual TTS observed');
  const report = await page.evaluate(() => ({connection:document.querySelector('#connection-label').textContent,
    state:document.querySelector('#orb-state').textContent, fps:document.querySelector('#diag-fps').textContent,
    rtt:document.querySelector('#diag-rtt').textContent,pid:document.querySelector('#diag-pid').textContent,
    transcript:JSON.parse(localStorage.getItem('autowork.desktop.transcript.v1')||'[]').length}));
  report.waitAndCommandMs = Date.now()-started;
  report.maxAudioLevel = maxAudioLevel;
  report.ttsFinalState = finalState;
  await page.screenshot({path:path.resolve(__dirname,'../docs/mission06/installed-app.png'),fullPage:true});
  const voice = await page.evaluate(async () => {
    const invoke = window.__TAURI__.core.invoke;
    const started = await invoke('start_voice');
    let stopped = await invoke('stop_voice');
    for (let attempt=0; stopped.voice_running && attempt<30; attempt++) {
      await new Promise(resolve => setTimeout(resolve,500));
      stopped = await invoke('get_core_status');
    }
    return {started:started.voice_running,stopped:!stopped.voice_running};
  });
  assert.equal(voice.started,true);
  assert.equal(voice.stopped,true);
  report.voice = voice;
  const folder = path.resolve(__dirname,'../docs/mission06');
  fs.writeFileSync(path.join(folder,'tauri-runtime.json'),JSON.stringify(report,null,2));
  console.log(JSON.stringify(report));
  // Disconnect transport without closing the user's application.
  await browser.close();
})().catch(e=>{console.error(e);process.exitCode=1;});
