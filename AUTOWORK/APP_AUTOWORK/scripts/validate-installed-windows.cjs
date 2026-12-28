const assert = require('node:assert/strict');
const {execFile, spawn} = require('node:child_process');
const fs = require('node:fs/promises');
const net = require('node:net');
const os = require('node:os');
const path = require('node:path');
const {setTimeout: delay} = require('node:timers/promises');
const {promisify} = require('node:util');
const {chromium} = require(process.env.PLAYWRIGHT_PATH || 'playwright-core');

const exec = promisify(execFile);
const executable = process.env.AUTOWORK_INSTALLED_EXE;
const sidecar = process.env.AUTOWORK_INSTALLED_SIDECAR;
const evidence = process.env.AUTOWORK_VALIDATION_DIR;
const report = {window: 'installed WebView2 + real Tauri IPC', checks: {}, pageErrors: []};

async function freePort() {
  const server = net.createServer();
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  const {port} = server.address();
  await new Promise(resolve => server.close(resolve));
  return port;
}

async function until(read, accepts, label, duration = 60000) {
  const end = Date.now() + duration;
  while (Date.now() < end) {
    const value = await read();
    if (accepts(value)) return value;
    await delay(300);
  }
  throw new Error(`Timeout: ${label}`);
}

async function closeApp(session) {
  if (!session) return;
  await session.browser?.close().catch(() => {});
  const {process: app} = session;
  if (app.exitCode !== null || app.signalCode !== null) return;
  try {
    await exec('powershell.exe', [
      '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', path.join(__dirname, 'native-window.ps1'),
      '-ProcessId', String(app.pid), '-Action', 'close',
    ], {windowsHide: true, timeout: 10000});
    await until(() => app.exitCode, code => code !== null, 'graceful app exit', 15000);
    assert.equal(app.exitCode, 0);
  } catch (error) {
    if (app.exitCode === null && app.signalCode === null) app.kill();
    throw error;
  }
}

async function startApp() {
  const port = await freePort();
  const target = `http://127.0.0.1:${port}`;
  const env = {
    ...process.env,
    WEBVIEW2_USER_DATA_FOLDER: await fs.mkdtemp(path.join(os.tmpdir(), 'autowork-installed-webview-')),
    WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS: `--remote-debugging-port=${port} --remote-debugging-address=127.0.0.1 --disable-webgl`,
    CHAVE_API_INTERPRETADOR: '',
    GROQ_API_KEY: '',
    GOOGLE_API_KEY: '',
    GEMINI_API_KEY: '',
    AUTOWORK_GEMINI_ELEGIVEL: 'false',
  };
  for (const name of ['AUTOWORK_STATE_DIR', 'AUTOWORK_CORE_PATH', 'AUTOWORK_PYTHON', 'AUTOWORK_TTS_ENABLED', 'AUTOWORK_CONFIG_FILE', 'PYTHONPATH']) {
    delete env[name];
  }
  const startedAt = Date.now();
  const app = spawn(executable, [], {cwd: path.dirname(executable), env, windowsHide: true, stdio: 'ignore'});
  const session = {process: app};
  let launchError;
  app.once('error', error => { launchError = error; });
  try {
    await until(async () => {
      if (launchError) throw launchError;
      if (app.exitCode !== null) throw new Error(`Desktop exited during startup (${app.exitCode}).`);
      try { return (await fetch(target + '/json/version', {signal: AbortSignal.timeout(750)})).ok; }
      catch { return false; }
    }, Boolean, 'installed WebView2 debugging endpoint', 90000);
    session.browser = await chromium.connectOverCDP(target, {timeout: 15000});
    const page = await until(
      () => session.browser.contexts().flatMap(context => context.pages()).find(candidate => candidate.url().includes('tauri.localhost')),
      Boolean, 'native application window',
    );
    session.page = page;
    page.setDefaultTimeout(30000);
    page.on('pageerror', error => report.pageErrors.push(error.message));
    await page.waitForFunction(() => document.querySelector('#connection-label')?.textContent === 'Núcleo disponível', null, {timeout: 90000});
    session.startupMs = Date.now() - startedAt;
    return session;
  } catch (error) {
    await closeApp(session).catch(() => {});
    throw error;
  }
}

function invoke(page, command, args) {
  return page.evaluate(({command, args}) => window.__TAURI__.core.invoke(command, args), {command, args});
}

function desktop(page, action, payload = {}) {
  return invoke(page, 'desktop_request', {action, payload});
}

async function check(name, body) {
  try {
    report.checks[name] = {status: 'passed', ...await body()};
  } catch (error) {
    report.checks[name] = {status: 'failed', error: String(error.message || error)};
  }
}

async function sendText(page, text, expected) {
  const messages = page.locator('.message.assistant');
  const before = await messages.count();
  await page.locator('#command-input').fill(text);
  await page.locator('#send-button').click();
  const response = messages.nth(before);
  await response.waitFor();
  const answer = await response.innerText();
  assert.match(answer, expected);
  return answer;
}

async function planRoutine(page, request) {
  const prior = new Set((await desktop(page, 'routines')).items.map(item => item.id));
  await page.locator('#routine-request').fill(request);
  await page.locator('#routine-plan').getByRole('button').click();
  return until(
    async () => (await desktop(page, 'routines')).items.find(item => !prior.has(item.id)),
    Boolean, 'routine preview',
  );
}

async function probeVoice(page) {
  const devices = await desktop(page, 'audio.devices').catch(error => ({items: [], queryError: String(error)}));
  const sample = await desktop(page, 'audio.test').catch(error => ({error: String(error)}));
  const start = await invoke(page, 'start_voice').catch(error => ({error: String(error)}));
  await delay(1600);
  const listening = await invoke(page, 'get_core_status');
  await invoke(page, 'stop_voice').catch(() => {});
  const stopped = await until(() => invoke(page, 'get_core_status'), state => !state.voice_running, 'stop voice capture', 15000);
  return {
    status: 'blocked',
    reason: devices.items.length ? 'No human speech source is attached to the VM.' : 'No microphone input device is exposed to the VM.',
    devices: devices.items,
    deviceQueryError: devices.queryError,
    sample,
    start,
    stateAfterStart: listening.state,
    stopped: !stopped.voice_running,
  };
}

(async () => {
  let session, routineId, canceledId;
  try {
    session = await startApp();
    const {page} = session;
    await check('firstLaunch', async () => {
      const initial = await desktop(page, 'desktop');
      assert.equal(initial.protocol, 1);
      assert.equal(initial.messages.length, 0);
      const status = await invoke(page, 'get_core_status');
      assert.ok(Number.isInteger(status.pid) && status.pid > 0);
      const {stdout} = await exec('powershell.exe', [
        '-NoProfile', '-Command', `(Get-Process -Id ${status.pid}).Path`,
      ], {windowsHide: true});
      assert.equal(path.normalize(stdout.trim()).toLowerCase(), path.normalize(sidecar).toLowerCase());
      return {startupMs: session.startupMs, protocol: initial.protocol, emptyHistory: true, bundledCoreRunning: true};
    });
    await check('text', async () => ({
      answer: await sendText(page, 'Que horas são?', /Agora são \d{2}:\d{2}/),
    }));
    const state = await desktop(page, 'desktop');
    await until(() => invoke(page, 'get_core_status'), status => status.state === 'IDLE', 'finish first response');
    await desktop(page, 'audio.settings', {...state.voice_settings, tts_enabled: false, push_to_talk: true});
    await check('timeConversion', async () => ({
      answer: await sendText(page, 'Converta 15h de São Paulo em 28/12/2026 para Tóquio', /03:00 de 29\/12\/2026 em Tóquio/),
    }));
    await page.screenshot({path: path.join(evidence, 'desktop-text.png')});

    await check('agenda', async () => {
      await page.locator('[data-page="routines"]').click();
      const scheduled = await planRoutine(page, 'Que horas são daqui a 25 segundos');
      assert.equal(scheduled.state, 'aguardando_confirmacao');
      routineId = scheduled.id;
      const card = page.locator('#routine-list article').filter({hasText: routineId});
      await card.getByRole('button', {name: 'Confirmar este plano'}).click();
      const completed = await until(
        async () => (await desktop(page, 'routines')).items.find(item => item.id === routineId),
        item => ['concluido', 'erro', 'atrasado'].includes(item?.state), 'scheduled routine execution',
      );
      assert.equal(completed.state, 'concluido');
      const actions = JSON.parse(completed.result);
      assert.equal(actions.length, 1);
      assert.match(actions[0].mensagem, /Agora são/);

      const toCancel = await planRoutine(page, 'Que dia é hoje daqui a 2 minutos');
      canceledId = toCancel.id;
      const cancelCard = page.locator('#routine-list article').filter({hasText: canceledId});
      await cancelCard.getByRole('button', {name: 'Confirmar este plano'}).click();
      await cancelCard.getByRole('button', {name: 'Cancelar', exact: true}).click();
      const canceled = (await desktop(page, 'routines')).items.find(item => item.id === canceledId);
      assert.equal(canceled.state, 'cancelado');
      await page.screenshot({path: path.join(evidence, 'desktop-agenda.png')});
      return {executed: completed.state, actions: actions.length, canceled: canceled.state};
    });

    try { report.voice = await probeVoice(page); }
    catch (error) { report.voice = {status: 'blocked', reason: String(error.message || error)}; }

    await check('restart', async () => {
      await closeApp(session);
      session = undefined;
      session = await startApp();
      const restored = await desktop(session.page, 'desktop');
      const messages = restored.messages.map(message => message.text);
      assert.ok(messages.some(text => /03:00 de 29\/12\/2026/.test(text)));
      const {items} = await desktop(session.page, 'routines');
      assert.equal(items.find(item => item.id === routineId)?.state, 'concluido');
      assert.equal(items.find(item => item.id === canceledId)?.state, 'cancelado');
      return {historyRestored: true, completedAndCanceledRoutinesRestored: true};
    });
    await check('javascriptErrors', async () => assert.deepEqual(report.pageErrors, []));
  } catch (error) {
    report.fatalError = String(error.stack || error);
  } finally {
    await check('closeInstalledApp', () => closeApp(session));
    await fs.writeFile(path.join(evidence, 'desktop.json'), JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report, null, 2));
    if (report.fatalError || Object.values(report.checks).some(result => result.status === 'failed')) process.exitCode = 1;
  }
})();
