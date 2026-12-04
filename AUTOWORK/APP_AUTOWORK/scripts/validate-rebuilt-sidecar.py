"""Validate a rebuilt packaged sidecar, isolated from the operator's profile.

No UI automation, audio recordings, keys in output, or real RPA actions.
Usage: python validate-rebuilt-sidecar.py path/to/autowork-api.exe
       --config ABSOLUTE_ENV_PATH --seconds 180 [--microphone]
The optional config path is passed to the child; this harness never reads it.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import socket
import statistics
import subprocess
import tempfile
import time
from uuid import uuid4

import psutil
import requests


ROOT = Path(__file__).resolve().parents[2]


def summary(values):
    if not values:
        return {}
    ordered = sorted(values)
    return {"n": len(values), "min": min(values), "mean": statistics.mean(values),
            "p95": ordered[max(0, math.ceil(len(values) * .95) - 1)], "max": max(values)}


class Sidecar:
    def __init__(self, executable, state, config):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.token = str(uuid4())
        self.session = requests.Session()
        self.session.trust_env = False
        self.known = {}
        self.cpu_processes = {}
        env = dict(os.environ)
        # No accidental inheritance of developer secrets or operational IA.
        for key in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "AUTOWORK_GEMINI_ELEGIVEL",
                    "AUTOWORK_CORE_PATH", "AUTOWORK_OLLAMA_MODEL", "CHAVE_API_INTERPRETADOR",
                    "GROQ_API_KEY"):
            env.pop(key, None)
        env.update(AUTOWORK_STATE_DIR=str(state), AUTOWORK_API_PORT=str(self.port),
                   AUTOWORK_API_HOST="127.0.0.1", AUTOWORK_SESSION_TOKEN=self.token,
                   AUTOWORK_PARENT_PID=str(os.getpid()), AUTOWORK_TTS_ENABLED="0",
                   AUTOWORK_CONFIG_FILE=str(config), PYTHONUTF8="1")
        started = time.perf_counter()
        # Deliberately outside the checkout; no raw child logs can expose keys.
        self.child = subprocess.Popen([str(executable)], env=env, cwd=state,
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.monitor()
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            if self.child.poll() is not None:
                raise RuntimeError("packaged_sidecar_exited_before_ready")
            try:
                response = self.request("/health", timeout=1)
                if response.ok:
                    self.health = response.json()
                    self.startup_ms = (time.perf_counter() - started) * 1000
                    return
            except requests.RequestException:
                pass
            time.sleep(.2)
        self.close()
        raise TimeoutError("packaged_sidecar_startup_timeout")

    def request(self, path, body=None, method=None, auth=True, key=None, timeout=30):
        headers = {"Authorization": "Bearer " + self.token} if auth else {}
        if key:
            headers["Idempotency-Key"] = key
        return self.session.request(method or ("POST" if body is not None else "GET"),
            f"http://127.0.0.1:{self.port}{path}", json=body, headers=headers, timeout=timeout)

    def command(self, text, key=None):
        started = time.perf_counter()
        response = self.request("/api/command", {"texto": text}, key=key)
        body = response.json()
        # Keep public protocol fields only, excluding request IDs and data.
        public = {k: body[k] for k in ("status", "acao", "executado", "confirmado", "erro") if k in body}
        return {"http": response.status_code, "ms": (time.perf_counter() - started) * 1000,
                "result": public}, body

    def plugin(self, name, enabled):
        response = self.request("/api/plugins/" + name, {"enabled": enabled})
        if not response.ok:
            raise RuntimeError("cannot_set_isolated_plugin_policy")

    def monitor(self):
        try:
            root = psutil.Process(self.child.pid)
            processes = [root, *root.children(recursive=True)]
        except psutil.Error:
            processes = []
        rss = threads = handles = 0
        cpu = 0.0
        live = []
        for process in processes:
            try:
                pid = process.pid
                created = process.create_time()
                self.known[pid] = created
                if pid not in self.cpu_processes:
                    self.cpu_processes[pid] = process
                    process.cpu_percent(None)  # prime; don't count the first zero
                else:
                    process = self.cpu_processes[pid]
                    cpu += process.cpu_percent(None)
                rss += process.memory_info().rss
                threads += process.num_threads()
                handles += process.num_handles() if hasattr(process, "num_handles") else 0
                live.append(pid)
            except psutil.Error:
                pass
        return {"t": time.monotonic(), "rss_sum_bytes": rss, "threads_sum": threads,
                "processes": len(live), "cpu_one_core_percent_sum": cpu, "handles_sum": handles}

    def close(self):
        self.monitor()
        started = time.perf_counter()
        forced = False
        if self.child.poll() is None:
            try:
                self.child.stdin.write(b"shutdown\n")
                self.child.stdin.flush()
                self.child.wait(timeout=15)
            except (OSError, subprocess.TimeoutExpired):
                forced = True
                self.child.terminate()
                self.child.wait(timeout=10)
        time.sleep(1)
        orphans = []
        for pid, created in self.known.items():
            try:
                candidate = psutil.Process(pid)
                if candidate.is_running() and candidate.create_time() == created:
                    orphans.append(pid)
            except psutil.Error:
                pass
        self.session.close()
        return {"exit_code": self.child.returncode, "forced": forced,
                "ms": (time.perf_counter() - started) * 1000, "orphans": orphans}


def add_test(tests, name, passed, **details):
    tests.append({"name": name, "passed": bool(passed), **details})


def validate_main(server, seconds, with_api, microphone, report):
    tests = report["tests"]
    add_test(tests, "packaged_runtime", server.health.get("frozen") is True)
    add_test(tests, "local_auth", server.request("/api/status", auth=False).status_code == 401)
    desktop = server.request("/api/desktop").json()
    voice = desktop.get("voice_settings", {})
    add_test(tests, "capture_defaults", voice.get("pause_threshold") == 5
             and voice.get("phrase_time_limit") == 300,
             pause_threshold=voice.get("pause_threshold"), phrase_time_limit=voice.get("phrase_time_limit"))
    report["provider_configuration"] = desktop.get("providers", {})
    server.plugin("applications", False)
    server.plugin("automation", False)
    server.plugin("conversation", False)
    # These requests use the real packaged interpreter and policy. No action
    # executes; this proves recognition/policy, not RPA behavior.
    for name, text, action in [
        ("simple_policy_blocked", "Abra o Chrome", "abrir_app"),
        ("compound_policy_blocked", "Abra o Chrome e depois o Spotify", None),
        ("procedure_is_chat", "Como faço para abrir o Chrome?", "chat"),
    ]:
        result, body = server.command(text)
        add_test(tests, name, result["http"] == 200 and body.get("executado") is False
                 and body.get("acao") == action, **result,
                 evidence="real classifier; execution blocked by isolated plugin policy")
    for name, text in [("ambiguous_clarifies", "Abra aquele programa"),
                       ("negative_does_not_execute", "Não abra o Chrome")]:
        result, body = server.command(text)
        add_test(tests, name, body.get("status") == "nao_reconhecido"
                 and body.get("executado") is not True, **result)
    result, body = server.command("que horas são")
    add_test(tests, "informative_question", body.get("status") == "sucesso"
             and body.get("acao") == "consultar_horario", **result)
    key = str(uuid4())
    first_result, first_body = server.command("que dia é hoje", key)
    repeated_result, repeated_body = server.command("que dia é hoje", key)
    add_test(tests, "idempotency", first_body == repeated_body, **repeated_result)
    if with_api:
        server.plugin("conversation", True)
        result, body = server.command("Qual é a capital do Brasil?")
        text = body.get("mensagem", "").casefold()
        add_test(tests, "gemini_real", body.get("status") == "sucesso"
                 and ("brasilia" in text or "brasília" in text), **result)
        # A second message exercises the desktop conversation context.
        result, body = server.command("De qual país eu perguntei a capital na mensagem anterior?")
        add_test(tests, "gemini_context", body.get("status") == "sucesso"
                 and "brasil" in body.get("mensagem", "").casefold(), **result)
        server.plugin("conversation", False)
    if microphone:
        response = server.request("/api/audio/calibrate", {})
        add_test(tests, "microphone_calibrate_real", response.ok)
        response = server.request("/api/audio/test", {})
        add_test(tests, "microphone_input_real", response.ok and response.json().get("blocks", 0) > 0)
        response = server.request("/api/voice/start", {})
        started = response.ok and response.json().get("voice_running")
        time.sleep(2)
        stopped = server.request("/api/voice/stop", {})
        for _ in range(15):
            status = server.request("/api/status").json()
            if not status.get("voice_running"):
                break
            time.sleep(.2)
        # A fresh actual capture proves the device was made available again.
        reopened = server.request("/api/audio/test", {})
        add_test(tests, "microphone_cancel_and_reopen", started and stopped.ok
                 and not status.get("voice_running") and reopened.ok)
    samples, latency = [], []
    begin = time.monotonic()
    next_command = begin
    while time.monotonic() - begin < seconds:
        tick = time.monotonic()
        response = server.request("/api/status")
        sample = server.monitor()
        sample.update(elapsed_s=tick - begin, status_http=response.status_code)
        samples.append(sample)
        if tick >= next_command:
            result, body = server.command("que horas são")
            latency.append(result["ms"])
            if result["http"] != 200 or body.get("status") != "sucesso":
                add_test(tests, "stability_command_failure", False, **result)
            next_command += 15
        time.sleep(max(0, 2 - (time.monotonic() - tick)))
    quarter = max(1, len(samples) // 4)
    first = statistics.mean(x["rss_sum_bytes"] for x in samples[:quarter])
    last = statistics.mean(x["rss_sum_bytes"] for x in samples[-quarter:])
    mean_x = statistics.mean(x["elapsed_s"] for x in samples)
    mean_y = statistics.mean(x["rss_sum_bytes"] for x in samples)
    denominator = sum((x["elapsed_s"] - mean_x) ** 2 for x in samples)
    slope = (sum((x["elapsed_s"] - mean_x) * (x["rss_sum_bytes"] - mean_y) for x in samples)
             / denominator * 60 / 1048576) if denominator else 0
    report["stability"] = {"duration_s": time.monotonic() - begin,
        "sampling_s": 2, "samples": samples, "query_latency_ms": summary(latency),
        "rss_first_quarter_mean": first, "rss_last_quarter_mean": last,
        "rss_change_bytes": last - first, "rss_linear_slope_mib_per_min": slope,
        "cpu_one_core_percent": summary([s["cpu_one_core_percent_sum"] for s in samples]),
        "threads": summary([s["threads_sum"] for s in samples]),
        "processes": summary([s["processes"] for s in samples]),
        "memory_note": "RSS sum includes shared pages. A bounded sample cannot prove absence of leaks."}
    add_test(tests, "continuous_stability", time.monotonic() - begin >= seconds
             and all(x["status_http"] == 200 for x in samples))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--seconds", type=int, default=180)
    parser.add_argument("--microphone", action="store_true")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/validacao_final_20261204/sidecar-validation.json")
    args = parser.parse_args()
    if args.seconds < 180:
        parser.error("The stability interval must be at least 180 seconds.")
    executable = args.executable.resolve(strict=True)
    if args.config and not args.config.is_absolute():
        parser.error("--config must be an absolute path")
    report = {"exe": str(executable), "tests": [], "scenarios": [],
              "tts": "disabled for control tests and stability", "automatic_actions": "blocked by actual plugin policy"}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix="autowork-rebuilt-validation-") as temp:
            temp = Path(temp)
            disabled = temp / "disabled.env"
            disabled.write_text("GEMINI_API_KEY=FICTICIA_NAO_USADA\nAUTOWORK_GEMINI_ELEGIVEL=false\n", encoding="utf8")
            state = temp / "primary"
            state.mkdir()
            server = Sidecar(executable, state, args.config or disabled)
            report["startup_ms"] = server.startup_ms
            try:
                validate_main(server, args.seconds, bool(args.config), args.microphone, report)
            finally:
                report["shutdown"] = server.close()
                add_test(report["tests"], "no_orphans", not report["shutdown"]["orphans"]
                         and not report["shutdown"]["forced"] and report["shutdown"]["exit_code"] == 0)
            state = temp / "unavailable"
            state.mkdir()
            server = Sidecar(executable, state, disabled)
            try:
                result, body = server.command("Qual é a capital do Brasil?")
                error = body.get("erro") or {}
                add_test(report["tests"], "gemini_disabled_isolated", body.get("status") == "falha"
                         and error.get("codigo") == "gemini_desativado", **result,
                         evidence="actual packaged failure path; API disabled in isolated config, not network outage")
                result, body = server.command("que horas são")
                add_test(report["tests"], "local_information_survives_api_failure",
                         body.get("status") == "sucesso", **result)
            finally:
                report["unavailable_shutdown"] = server.close()
    except Exception as exc:
        # Do not stringify request exceptions, responses, process command lines,
        # configs, or environment variables; only a type is public.
        report["fatal_error_type"] = type(exc).__name__
        add_test(report["tests"], "harness_completed", False)
    report["passed"] = sum(x["passed"] for x in report["tests"])
    report["failed"] = sum(not x["passed"] for x in report["tests"])
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"output": str(args.output), "passed": report["passed"], "failed": report["failed"],
                      "fatal_error_type": report.get("fatal_error_type")}, ensure_ascii=True))
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
