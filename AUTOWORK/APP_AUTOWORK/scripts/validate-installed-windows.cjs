const assert = require('node:assert/strict');
const {execFile, spawn} = require('node:child_process');
const {randomUUID} = require('node:crypto');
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
  try {
    if (app.exitCode !== null || app.signalCode !== null || !app.pid) return;
    await exec('powershell.exe', [
      '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', path.join(__dirname, 'native-window.ps1'),
      '-ProcessId', String(app.pid), '-Action', 'close',
    ], {windowsHide: true, timeout: 10000});
    await until(() => app.exitCode, code => code !== null, 'graceful app exit', 15000);
    assert.equal(app.exitCode, 0);
  } catch (error) {
    if (app.exitCode === null && app.signalCode === null) app.kill();
    throw error;
  } finally {
    await webViewPolicy(session.port, false);
  }
}

async function webViewPolicy(port, enabled) {
  const script = `
    $ErrorActionPreference = 'Stop'
    $key = 'HKCU:\\Software\\Policies\\Microsoft\\Edge\\WebView2\\AdditionalBrowserArguments'
    $name = 'autowork-desktop.exe'
    $flags = '--remote-debugging-port=${port} --force-renderer-accessibility'
    $existing = Get-ItemPropertyValue -Path $key -Name $name -ErrorAction SilentlyContinue
    if ('${enabled}' -eq 'true') {
      if ($null -ne $existing) { throw 'The clean VM already has a WebView2 override for AutoWork.' }
      New-Item -Path $key -Force | Out-Null
      New-ItemProperty -LiteralPath $key -Name $name -Value $flags -PropertyType String | Out-Null
    } elseif ($existing -eq $flags) {
      Remove-ItemProperty -LiteralPath $key -Name $name
    }
  `;
  await exec('powershell.exe', [
    '-NoProfile', '-EncodedCommand', Buffer.from(script, 'utf16le').toString('base64'),
  ], {windowsHide: true, timeout: 10000});
}

async function inspectDesktop(pid, port) {
  if (!Number.isInteger(pid)) return {error: 'The desktop did not start.'};
  const script = `
    $app = Get-Process -Id ${pid} -ErrorAction SilentlyContinue
    $processes = Get-CimInstance Win32_Process
    $wv = @($processes | Where-Object Name -eq 'msedgewebview2.exe')
    $runtime = Join-Path ([Environment]::GetEnvironmentVariable('ProgramFiles(x86)')) 'Microsoft/EdgeWebView/Application'
    $result = [ordered]@{
      title = $app.MainWindowTitle
      hasWindow = [bool]$app.MainWindowHandle
      sessionId = $app.SessionId
      runtimePresent = Test-Path -LiteralPath $runtime
      webviewProcesses = $wv.Count
      expectedPortFlag = [bool]($wv | Where-Object { $_.CommandLine -like '*--remote-debugging-port=${port}*' })
      packagedCores = @($processes | Where-Object Name -eq 'autowork-api.exe').Count
    }
    try {
      Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
      $root = [Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
      $names = @($root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition) |
        ForEach-Object { $_.Current.Name } | Where-Object { $_ -match 'AUTOWORK|Núcleo|Rotinas|Enviar' } |
        Select-Object -First 24)
      $result['accessibleNames'] = $names
      $result['coreReadyInWindow'] = $names -contains 'Núcleo disponível'
    } catch { $result['accessibilityError'] = $_.Exception.GetType().Name }
    $result | ConvertTo-Json -Compress -Depth 5
  `;
  try {
    const {stdout} = await exec('powershell.exe', [
      '-NoProfile', '-EncodedCommand', Buffer.from(script, 'utf16le').toString('base64'),
    ], {windowsHide: true, timeout: 15000});
    return JSON.parse(stdout.trim());
  } catch (error) {
    return {error: String(error.message || error)};
  }
}

async function startApp() {
  const port = await freePort();
  const target = `http://127.0.0.1:${port}`;
  const env = {
    ...process.env,
    WEBVIEW2_USER_DATA_FOLDER: await fs.mkdtemp(path.join(os.tmpdir(), 'autowork-installed-webview-')),
    WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS: `--remote-debugging-port=${port} --force-renderer-accessibility`,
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
  await webViewPolicy(port, true);
  const app = spawn(executable, [], {cwd: path.dirname(executable), env, windowsHide: false, stdio: 'ignore'});
  const session = {process: app, port};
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
    report.nativeDiagnostics = await inspectDesktop(app.pid, port);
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

async function testPackagedCore() {
  const profile = await fs.mkdtemp(path.join(os.tmpdir(), 'autowork-installed-core-'));
  const port = await freePort();
  const token = randomUUID();
  const core = spawn(sidecar, [], {
    cwd: path.dirname(sidecar),
    windowsHide: true,
    stdio: ['pipe', 'ignore', 'ignore'],
    env: {
      ...process.env, AUTOWORK_STATE_DIR: profile, AUTOWORK_CONFIG_FILE: path.join(profile, 'empty.env'),
      AUTOWORK_API_HOST: '127.0.0.1', AUTOWORK_API_PORT: String(port), AUTOWORK_SESSION_TOKEN: token,
      AUTOWORK_PARENT_PID: String(process.pid), AUTOWORK_TTS_ENABLED: '0', AUTOWORK_GEMINI_ELEGIVEL: 'false',
      GEMINI_API_KEY: '', GOOGLE_API_KEY: '', GROQ_API_KEY: '', CHAVE_API_INTERPRETADOR: '',
    },
  });
  let launchError;
  core.once('error', error => { launchError = error; });
  async function api(route, payload) {
    if (launchError) throw launchError;
    const response = await fetch(`http://127.0.0.1:${port}${route}`, {
      method: payload === undefined ? 'GET' : 'POST',
      headers: {Authorization: `Bearer ${token}`, 'Content-Type': 'application/json', 'Idempotency-Key': randomUUID()},
      body: payload === undefined ? undefined : JSON.stringify(payload),
      signal: AbortSignal.timeout(20000),
    });
    const body = await response.json();
    if (!response.ok) throw new Error(`${response.status} ${JSON.stringify(body.detail)}`);
    return body;
  }

  const result = {};
  try {
    await until(async () => {
      if (launchError) throw launchError;
      if (core.exitCode !== null) throw new Error(`Packaged core exited during startup (${core.exitCode}).`);
      return api('/health').catch(() => null);
    }, body => body?.status === 'ok', 'installed core startup', 90000);
    const text = await api('/api/command', {texto: 'Que horas são?'});
    assert.equal(text.status, 'sucesso');
    assert.match(text.mensagem, /Agora são/);
    result.text = text.mensagem;
    const conversion = await api('/api/command', {texto: 'Converta 15h de São Paulo em 28/12/2026 para Tóquio'});
    assert.equal(conversion.status, 'sucesso');
    assert.equal(conversion.dados.convertido, '03:00');
    assert.equal(conversion.dados.data_destino, '2026-12-29');
    result.conversion = conversion.mensagem;

    const plan = await api('/api/routines/plan', {text: 'Que horas são daqui a 8 segundos'});
    assert.equal(plan.state, 'aguardando_confirmacao');
    await api('/api/routines/change', {id: plan.id, operation: 'confirmar'});
    const readRoutine = async id => (await api('/api/routines')).items.find(item => item.id === id);
    const completed = await until(() => readRoutine(plan.id), item => item?.state === 'concluido', 'scheduled packaged core action');
    const actions = JSON.parse(completed.result);
    assert.equal(actions.length, 1);
    assert.match(actions[0].mensagem, /Agora são/);
    const cancellation = await api('/api/routines/plan', {text: 'Que dia é hoje daqui a 2 minutos'});
    await api('/api/routines/change', {id: cancellation.id, operation: 'confirmar'});
    await api('/api/routines/change', {id: cancellation.id, operation: 'cancelar'});
    assert.equal((await readRoutine(cancellation.id)).state, 'cancelado');
    result.agenda = {executed: completed.state, actions: actions.length, canceled: 'cancelado'};

    const devices = await api('/api/audio/devices').catch(error => ({items: [], error: String(error)}));
    const sample = await api('/api/audio/test', {}).catch(error => ({error: String(error)}));
    const start = await api('/api/voice/start', {}).catch(error => ({error: String(error)}));
    await delay(1500);
    const after = await api('/api/status');
    await api('/api/voice/stop', {}).catch(() => {});
    const stopped = await until(() => api('/api/status'), status => !status.voice_running, 'stop packaged voice', 12000);
    report.voice = {status: 'blocked', devices: devices.items, deviceQueryError: devices.error, sample, start, stateAfterStart: after.state, stopped: !stopped.voice_running};
  } finally {
    if (core.exitCode === null && core.pid) {
      core.stdin.on('error', () => {});
      core.stdin.end('shutdown\n');
      try { await until(() => core.exitCode, code => code !== null, 'shutdown of installed core', 12000); }
      catch { core.kill(); }
    }
    result.exitCode = core.exitCode;
    report.packagedCore = result;
  }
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
      const readCanceled = async () => (await desktop(page, 'routines')).items.find(item => item.id === canceledId);
      await until(readCanceled, item => item?.state === 'pendente', 'activate the routine before canceling');
      await cancelCard.getByRole('button', {name: 'Cancelar', exact: true}).click();
      const canceled = await until(readCanceled, item => item?.state === 'cancelado', 'canceled routine');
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
    await check('installedCoreDirect', testPackagedCore);
  } finally {
    await check('closeInstalledApp', () => closeApp(session));
    await fs.writeFile(path.join(evidence, 'desktop.json'), JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report, null, 2));
    if (report.fatalError || Object.values(report.checks).some(result => result.status === 'failed')) process.exitCode = 1;
  }
})();
