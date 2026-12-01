"""Smoke test the real loopback server with isolated desktop state, no TTS."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from uuid import uuid4

root = Path(__file__).resolve().parents[2]
with socket.socket() as sock:
    sock.bind(('127.0.0.1', 0))
    port = sock.getsockname()[1]
token = str(uuid4())
with tempfile.TemporaryDirectory(prefix='autowork-smoke-') as data:
    env = dict(os.environ, AUTOWORK_API_PORT=str(port), AUTOWORK_SESSION_TOKEN=token,
               AUTOWORK_STATE_DIR=data, AUTOWORK_CORE_PATH=str(root),
               AUTOWORK_PARENT_PID=str(os.getpid()), AUTOWORK_TTS_ENABLED='1' if '--tts' in sys.argv else '0')
    started = time.perf_counter()
    executables = [arg for arg in sys.argv[1:] if not arg.startswith('--')]
    packaged = bool(executables)
    command = [str(Path(executables[0]).resolve())] if packaged else [sys.executable, str(root/'APP_AUTOWORK/python/api.py')]
    if not packaged and '--stacks' in sys.argv:
        command = [sys.executable, '-c', 'import faulthandler,runpy,sys; faulthandler.dump_traceback_later(15); sys.path.insert(0,sys.argv[1]); runpy.run_path(sys.argv[2],run_name="__main__")', str(root/'APP_AUTOWORK/python'), str(root/'APP_AUTOWORK/python/api.py')]
    if packaged: env.pop('AUTOWORK_CORE_PATH', None)
    diagnostic = (root/f'APP_AUTOWORK/docs/mission07/sidecar-runtime-{port}.log').open('w',encoding='utf-8')
    process = subprocess.Popen(command,
        env=env, cwd=data if packaged else root, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
        stderr=diagnostic, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    def request(path, body=None, auth=True, key=None):
        headers = {'Content-Type':'application/json'}
        if auth: headers['Authorization'] = 'Bearer ' + token
        if key: headers['Idempotency-Key'] = key
        req = urllib.request.Request(f'http://127.0.0.1:{port}{path}',
            data=json.dumps(body).encode() if body is not None else None, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as response:
            return json.load(response)
    try:
        for attempt in range(120):
            if process.poll() is not None: raise RuntimeError('API exited before readiness')
            try:
                health_report = request('/health'); break
            except (OSError, urllib.error.URLError): time.sleep(.25)
        else: raise TimeoutError('API did not start within 30 seconds')
        startup = time.perf_counter()-started
        try:
            request('/api/status', auth=False)
            raise AssertionError('Missing authentication was accepted')
        except urllib.error.HTTPError as error:
            assert error.code == 401, error.code
        key = str(uuid4()); start = time.perf_counter()
        result = request('/api/command', {'texto':'que horas são'}, key=key)
        elapsed = time.perf_counter()-start
        assert result['status'] == 'sucesso', result
        if '--tts' not in sys.argv:
            assert request('/api/command', {'texto':'que horas são'}, key=key) == result
        else:
            max_level = 0
            for _ in range(60):
                status = request('/api/status')
                max_level = max(max_level,status.get('audio_level',0))
                if status['state'] != 'FALANDO': break
                time.sleep(1)
            print('TTS final state:',status['state'], 'maximum RMS:',max_level)
            assert status['state'] == 'IDLE', status['state']
            assert max_level > 0, 'No real RMS observed'
        print(json.dumps({'startup_seconds':round(startup,3), 'command_seconds':round(elapsed,3),
            'frozen':health_report.get('frozen'), 'authentication':'passed', 'idempotency':'not checked during TTS' if '--tts' in sys.argv else 'passed', 'action':result['acao'],
            'tts':'completed with real RMS' if '--tts' in sys.argv else 'disabled for this smoke test'}, ensure_ascii=False))
    finally:
        if process.poll() is None:
            process.stdin.write(b'shutdown\n'); process.stdin.flush()
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: process.terminate(); process.wait(timeout=5)
