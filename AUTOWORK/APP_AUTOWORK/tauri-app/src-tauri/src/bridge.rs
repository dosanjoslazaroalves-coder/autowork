use crate::accounts::Accounts;
use reqwest::{Client, Method};
use serde::Serialize;
use serde_json::{json, Value};
use std::collections::HashMap;
use std::env;
use std::io::Write;
use std::net::TcpListener;
#[cfg(windows)]
use std::os::windows::process::CommandExt;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex};
use std::time::Instant;
use tauri::ipc::Channel;
use tauri::{AppHandle, Emitter, Manager, State};
use tokio::time::{sleep, Duration};
use uuid::Uuid;

struct LaunchConfig {
    program: PathBuf,
    args: Vec<String>,
    working_dir: PathBuf,
    core_dir: PathBuf,
}

pub struct CoreBridge {
    app: AppHandle,
    client: Client,
    base_url: String,
    token: String,
    process: Mutex<Option<Child>>,
    launch: LaunchConfig,
    data_dir: PathBuf,
    preferred_name: String,
    closed: AtomicBool,
    event_cursor: AtomicU64,
    server_pid: Mutex<Option<u64>>,
    protocol_version: AtomicU64,
    channels: Mutex<HashMap<String, Channel<Value>>>,
}

impl CoreBridge {
    pub fn new(app: AppHandle, data_dir: PathBuf, preferred_name: String) -> Self {
        let core_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .ancestors()
            .nth(3)
            .map(PathBuf::from)
            .unwrap_or_else(|| PathBuf::from("."));
        let port = TcpListener::bind(("127.0.0.1", 0))
            .and_then(|listener| listener.local_addr())
            .map(|address| address.port())
            .unwrap_or(47100);
        let token = Uuid::new_v4().to_string();
        let launch = Self::launch_config(&app, &core_dir);
        let client = Client::builder()
            .connect_timeout(Duration::from_secs(2))
            .timeout(Duration::from_secs(360))
            .build()
            .expect("Cliente HTTP local inválido");

        Self {
            app,
            client,
            base_url: format!("http://127.0.0.1:{port}"),
            token,
            process: Mutex::new(None),
            launch,
            data_dir,
            preferred_name,
            closed: AtomicBool::new(false),
            event_cursor: AtomicU64::new(0),
            server_pid: Mutex::new(None),
            protocol_version: AtomicU64::new(0),
            channels: Mutex::new(HashMap::new()),
        }
    }

    pub async fn import_profile(&self, legacy: &Path) -> Result<(), String> {
        let mut command = Command::new(&self.launch.program);
        command.args(&self.launch.args)
            .arg("--autowork-import-profile")
            .arg(legacy)
            .arg(&self.data_dir)
            .current_dir(&self.launch.working_dir)
            .stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null());
        #[cfg(windows)]
        command.creation_flags(0x08000000);
        let status = tauri::async_runtime::spawn_blocking(move || command.status())
            .await.map_err(|_| "A importação local foi interrompida.")?
            .map_err(|_| "Não foi possível iniciar a importação local.")?;
        if !status.success() {
            return Err("Não foi possível importar os dados locais. Feche outras cópias do AutoWork e tente novamente, ou comece com um perfil vazio.".into());
        }
        Ok(())
    }

    fn launch_config(app: &AppHandle, core_dir: &PathBuf) -> LaunchConfig {
        if cfg!(debug_assertions) {
            let python_dir = core_dir.join("APP_AUTOWORK").join("python");
            let script = python_dir.join("api.py");
            let configured_python = env::var_os("AUTOWORK_PYTHON").map(PathBuf::from);
            let venv_python = if cfg!(windows) {
                core_dir.join(".venv").join("Scripts").join("python.exe")
            } else {
                core_dir.join(".venv").join("bin").join("python")
            };
            let program = configured_python
                .or_else(|| venv_python.exists().then_some(venv_python))
                .unwrap_or_else(|| PathBuf::from(if cfg!(windows) { "python" } else { "python3" }));
            LaunchConfig {
                program,
                args: vec![script.to_string_lossy().into_owned()],
                working_dir: core_dir.clone(),
                core_dir: core_dir.clone(),
            }
        } else {
            let resource_dir = app.path().resource_dir().unwrap_or_default();
            LaunchConfig {
                program: resource_dir.join("autowork").join(if cfg!(windows) {
                    "autowork-api.exe"
                } else {
                    "autowork-api"
                }),
                args: Vec::new(),
                working_dir: resource_dir,
                core_dir: PathBuf::new(),
            }
        }
    }

    fn ensure_process(&self) -> Result<(), String> {
        let data_dir = &self.data_dir;
        std::fs::create_dir_all(data_dir)
            .map_err(|error| format!("Não foi possível preparar os dados locais: {error}"))?;
        let mut process = self
            .process
            .lock()
            .map_err(|_| "Supervisor indisponível".to_string())?;
        if self.closed.load(Ordering::Acquire) {
            return Err("A sessão local foi encerrada.".into());
        }
        if let Some(child) = process.as_mut() {
            match child.try_wait() {
                Ok(None) => return Ok(()),
                Ok(Some(status)) => {
                    self.protocol_version.store(0, Ordering::Relaxed);
                    self.event_cursor.store(0, Ordering::Relaxed);
                    if let Ok(mut pid) = self.server_pid.lock() {
                        *pid = None;
                    }
                    let _ = self.app.emit(
                        "core://connection",
                        json!({
                            "state": "disconnected",
                            "detail": format!("O processo Python encerrou ({status}).")
                        }),
                    );
                    *process = None;
                }
                Err(error) => {
                    *process = None;
                    return Err(format!("Não foi possível verificar o núcleo: {error}"));
                }
            }
        }

        let mut command = Command::new(&self.launch.program);
        command
            .args(&self.launch.args)
            .current_dir(&self.launch.working_dir)
            .env("AUTOWORK_API_HOST", "127.0.0.1")
            .env(
                "AUTOWORK_API_PORT",
                self.base_url.rsplit(':').next().unwrap_or("47100"),
            )
            .env("AUTOWORK_SESSION_TOKEN", &self.token)
            .env("AUTOWORK_PARENT_PID", std::process::id().to_string())
            .env("AUTOWORK_STATE_DIR", data_dir)
            .env("AUTOWORK_PREFERRED_NAME", &self.preferred_name)
            .env("AUTOWORK_TTS_ENABLED", "1")
            .stdin(Stdio::piped())
            .stdout(Stdio::null())
            .stderr(Stdio::null());
        if !self.launch.core_dir.as_os_str().is_empty() {
            command.env("AUTOWORK_CORE_PATH", &self.launch.core_dir);
        }
        #[cfg(windows)]
        command.creation_flags(0x08000000);

        match command.spawn() {
            Ok(child) => {
                *process = Some(child);
                let _ = self.app.emit(
                    "core://connection",
                    json!({
                        "state": "initializing",
                        "detail": "Iniciando o núcleo local."
                    }),
                );
                Ok(())
            }
            Err(error) => Err(format!(
                "Não foi possível iniciar {}: {error}",
                self.launch.program.display()
            )),
        }
    }

    async fn request(
        &self,
        method: Method,
        path: &str,
        body: Option<Value>,
    ) -> Result<Value, String> {
        if self.closed.load(Ordering::Acquire) {
            return Err("A sessão local foi encerrada.".into());
        }
        let mut request = self
            .client
            .request(method, format!("{}{}", self.base_url, path))
            .timeout(Duration::from_secs(4))
            .header("X-AUTOWORK-Protocol", "1")
            .bearer_auth(&self.token);
        if let Some(value) = body {
            request = request.json(&value);
        }
        let response = request.send().await.map_err(|error| error.to_string())?;
        let status = response.status();
        let value: Value = response.json().await.map_err(|error| error.to_string())?;
        if !status.is_success() {
            return Err(value
                .get("detail")
                .map(|detail| detail.to_string())
                .unwrap_or_else(|| format!("HTTP {status}")));
        }
        Ok(value)
    }

    pub async fn event_pump(self: Arc<Self>) {
        let mut retry = Duration::from_millis(250);
        while !self.closed.load(Ordering::Acquire) {
            if let Err(error) = self.ensure_process() {
                self.emit_disconnected(&error);
                sleep(retry).await;
                retry = (retry * 2).min(Duration::from_secs(8));
                continue;
            }

            if self.protocol_version.load(Ordering::Relaxed) == 0 {
                match self.request(Method::GET, "/api/handshake", None).await {
                    Ok(value) if value.get("protocol").and_then(Value::as_u64) == Some(1) => {
                        self.protocol_version.store(1, Ordering::Relaxed);
                    }
                    _ => {
                        self.emit_disconnected("Aguardando handshake autenticado do núcleo.");
                        sleep(retry).await;
                        retry = (retry * 2).min(Duration::from_secs(8));
                        continue;
                    }
                }
            }

            let cursor = self.event_cursor.load(Ordering::Relaxed);
            let started = Instant::now();
            match self
                .request(Method::GET, &format!("/api/events?after={cursor}"), None)
                .await
            {
                Ok(batch) => {
                    if self.closed.load(Ordering::Acquire) {
                        return;
                    }
                    let version = batch.get("version").and_then(Value::as_u64).unwrap_or(0);
                    if version != 1 {
                        self.protocol_version.store(0, Ordering::Relaxed);
                        self.emit_disconnected(&format!(
                            "Versão do protocolo incompatível: {version}"
                        ));
                        sleep(Duration::from_secs(2)).await;
                        continue;
                    }
                    self.protocol_version.store(version, Ordering::Relaxed);
                    retry = Duration::from_millis(250);
                    let snapshot = batch.get("snapshot").cloned().unwrap_or(Value::Null);
                    let mut server_restarted = false;
                    if let Some(pid) = snapshot.get("pid").and_then(Value::as_u64) {
                        if let Ok(mut previous_pid) = self.server_pid.lock() {
                            if previous_pid.is_some_and(|previous| previous != pid) {
                                self.event_cursor.store(0, Ordering::Relaxed);
                                server_restarted = true;
                            }
                            *previous_pid = Some(pid);
                        }
                    }
                    let next_cursor = batch
                        .get("cursor")
                        .and_then(Value::as_u64)
                        .unwrap_or(cursor);
                    if !server_restarted {
                        self.event_cursor.store(next_cursor, Ordering::Relaxed);
                    }
                    let packet = json!({
                        "version": batch.get("version").and_then(Value::as_u64).unwrap_or(1),
                        "cursor": next_cursor,
                        "dropped": batch.get("dropped").and_then(Value::as_u64).unwrap_or(0),
                        "events": batch.get("events").cloned().unwrap_or_else(|| json!([])),
                        "snapshot": snapshot,
                        "bridge_round_trip_ms": started.elapsed().as_secs_f64() * 1000.0
                    });
                    if let Ok(mut channels) = self.channels.lock() {
                        channels.retain(|_, channel| channel.send(packet.clone()).is_ok());
                    }
                    let ready = snapshot.get("api").and_then(Value::as_str) == Some("online")
                        && snapshot.get("autowork").and_then(Value::as_str) == Some("online")
                        && snapshot.get("ready").and_then(Value::as_bool) == Some(true);
                    let _ = self.app.emit("core://connection", json!({
                        "state": if ready { "ready" } else { "partial" },
                        "detail": if ready { "Núcleo conectado" } else { "Conexão estabelecida; núcleo parcial" }
                    }));
                    sleep(Duration::from_millis(40)).await;
                }
                Err(error) => {
                    self.emit_disconnected(&error);
                    sleep(retry).await;
                    retry = (retry * 2).min(Duration::from_secs(8));
                }
            }
        }
    }

    fn emit_disconnected(&self, detail: &str) {
        if self.closed.load(Ordering::Acquire) {
            return;
        }
        let _ = self.app.emit(
            "core://connection",
            json!({
                "state": "disconnected",
                "detail": detail
            }),
        );
    }

    pub fn shutdown(&self) {
        self.closed.store(true, Ordering::Release);
        if let Ok(mut channels) = self.channels.lock() {
            channels.clear();
        }
        if let Ok(mut process) = self.process.lock() {
            if let Some(mut child) = process.take() {
                if let Some(stdin) = child.stdin.as_mut() {
                    let _ = stdin.write_all(b"shutdown\n");
                    let _ = stdin.flush();
                }
                for _ in 0..30 {
                    match child.try_wait() {
                        Ok(Some(_)) => return,
                        Ok(None) => std::thread::sleep(std::time::Duration::from_millis(100)),
                        Err(_) => break,
                    }
                }
                let _ = child.kill();
                let _ = child.wait();
            }
        }
    }
}

#[derive(Serialize)]
struct CommandBody<'a> {
    texto: &'a str,
    attachment_ids: Vec<String>,
    allow_external: bool,
}

#[tauri::command]
pub async fn get_core_status(accounts: State<'_, Accounts>) -> Result<Value, String> {
    let state = accounts.active().await?;
    state.ensure_process()?;
    let handshake = state.request(Method::GET, "/api/handshake", None).await?;
    if handshake.get("protocol").and_then(Value::as_u64) != Some(1) {
        return Err("Handshake incompatível.".into());
    }
    let status = state.request(Method::GET, "/api/status", None).await?;
    let version = status.get("protocol").and_then(Value::as_u64).unwrap_or(0);
    if version != 1 {
        return Err(format!("Versão do protocolo incompatível: {version}"));
    }
    state.protocol_version.store(version, Ordering::Relaxed);
    Ok(status)
}

#[tauri::command]
pub async fn send_command(
    texto: String,
    request_id: String,
    attachment_ids: Option<Vec<String>>,
    allow_external: Option<bool>,
    accounts: State<'_, Accounts>,
) -> Result<Value, String> {
    let state = accounts.active().await?;
    let text = texto.trim();
    if text.is_empty() || text.chars().count() > 4000 {
        return Err("A mensagem deve conter entre 1 e 4000 caracteres.".into());
    }
    let request_id = Uuid::parse_str(&request_id)
        .map_err(|_| "Identificador de solicitação inválido.".to_string())?;
    state.ensure_process()?;
    if state.protocol_version.load(Ordering::Relaxed) != 1 {
        return Err("A versão do protocolo do núcleo ainda não foi validada.".into());
    }
    let response = state
        .client
        .post(format!("{}/api/command", state.base_url))
        .bearer_auth(&state.token)
        .header("Idempotency-Key", request_id.to_string())
        .header("X-AUTOWORK-Protocol", "1")
        .json(&CommandBody {
            texto: text,
            attachment_ids: attachment_ids.unwrap_or_default(),
            allow_external: allow_external.unwrap_or(false),
        })
        .send()
        .await
        .map_err(|error| format!("Falha de transporte; o resultado pode ser incerto: {error}"))?;
    let status = response.status();
    let value: Value = response.json().await.map_err(|error| error.to_string())?;
    if !status.is_success() {
        return Err(value
            .get("detail")
            .map(|detail| detail.to_string())
            .unwrap_or_else(|| format!("HTTP {status}")));
    }
    Ok(value)
}

#[tauri::command]
pub async fn subscribe_core(
    window: tauri::WebviewWindow,
    on_event: Channel<Value>,
    accounts: State<'_, Accounts>,
) -> Result<(), String> {
    let state = accounts.active().await?;
    state
        .channels
        .lock()
        .map_err(|_| "Canal indisponível")?
        .insert(window.label().to_string(), on_event);
    Ok(())
}

#[tauri::command]
pub async fn desktop_request(
    action: String,
    payload: Option<Value>,
    accounts: State<'_, Accounts>,
) -> Result<Value, String> {
    let state = accounts.active().await?;
    let body = payload.unwrap_or_else(|| json!({}));
    if body.to_string().len() > 7_100_000 {
        return Err("Solicitação excede o limite local.".into());
    }
    let item_id = || -> Result<String, String> {
        Uuid::parse_str(body.get("id").and_then(Value::as_str).unwrap_or(""))
            .map(|id| id.to_string())
            .map_err(|_| "ID inválido".into())
    };
    let (method, path, data) = match action.as_str() {
        "routines" => (Method::GET, "/api/routines".into(), None),
        "routine.save" => (Method::POST, "/api/routines".into(), Some(body.clone())),
        "routine.plan" => (Method::POST, "/api/routines/plan".into(), Some(body.clone())),
        "routine.change" => (Method::POST, "/api/routines/change".into(), Some(body.clone())),
        "routine.alias" => (Method::POST, "/api/routines/alias".into(), Some(body.clone())),
        "desktop" => (Method::GET, "/api/desktop".into(), None),
        "conversations" => {
            // reqwest encodes the search rather than interpolating an untrusted path.
            let response = state
                .client
                .get(format!("{}/api/conversations", state.base_url))
                .bearer_auth(&state.token)
                .query(&[(
                    "search",
                    body.get("search").and_then(Value::as_str).unwrap_or(""),
                )])
                .query(&[("offset", body.get("offset").and_then(Value::as_u64).unwrap_or(0))])
                .timeout(Duration::from_secs(4))
                .send()
                .await
                .map_err(|e| e.to_string())?;
            return response.json().await.map_err(|e| e.to_string());
        }
        "conversation.new" => (
            Method::POST,
            "/api/conversations".into(),
            Some(body.clone()),
        ),
        "conversation.select" => (
            Method::POST,
            format!("/api/conversations/{}/select", item_id()?),
            Some(json!({})),
        ),
        "conversation.rename" => (
            Method::PATCH,
            format!("/api/conversations/{}", item_id()?),
            Some(json!({"title":body.get("title")})),
        ),
        "conversation.export" => (
            Method::GET,
            format!("/api/conversations/{}/export", item_id()?),
            None,
        ),
        "messages" => {
            let mut path = "/api/messages?limit=100".to_string();
            if let Some(value) = body.get("before").and_then(Value::as_str) {
                if value.len() > 60
                    || !value
                        .chars()
                        .all(|c| c.is_ascii_digit() || "-:+.TZ".contains(c))
                {
                    return Err("Cursor inválido".into());
                }
                path.push_str(&format!("&before={}", value.replace('+', "%2B")));
            }
            (Method::GET, path, None)
        }
        "messages.import" => (
            Method::POST,
            "/api/messages/import".into(),
            Some(body.clone()),
        ),
        "request.status" => (Method::GET, format!("/api/requests/{}", item_id()?), None),
        "memory" => (Method::GET, "/api/memory".into(), None),
        "memory.save" => (Method::POST, "/api/memory".into(), Some(body.clone())),
        "memory.delete" => (Method::DELETE, format!("/api/memory/{}", item_id()?), None),
        "favorite.save" => (Method::POST, "/api/favorites".into(), Some(body.clone())),
        "favorite.delete" => (
            Method::DELETE,
            format!("/api/favorites/{}", item_id()?),
            None,
        ),
        "productivity" => (Method::GET, "/api/productivity".into(), None),
        "plugin.set" => {
            let id = body.get("id").and_then(Value::as_str).unwrap_or("");
            if !["information", "conversation", "applications", "automation"].contains(&id) {
                return Err("Plugin inválido".into());
            }
            (
                Method::POST,
                format!("/api/plugins/{id}"),
                Some(json!({"enabled":body.get("enabled")})),
            )
        }
        "audio.devices" => (Method::GET, "/api/audio/devices".into(), None),
        "audio.settings" => (
            Method::PUT,
            "/api/audio/settings".into(),
            Some(body.clone()),
        ),
        "audio.test" => (Method::POST, "/api/audio/test".into(), Some(json!({}))),
        "audio.calibrate" => (Method::POST, "/api/audio/calibrate".into(), Some(json!({}))),
        "attachment.add" => (Method::POST, "/api/attachments".into(), Some(body.clone())),
        "attachment.remove" => (
            Method::DELETE,
            format!("/api/attachments/{}", item_id()?),
            None,
        ),
        "task.cancel" => (Method::POST, "/api/tasks/cancel".into(), Some(json!({}))),
        _ => return Err("Ação desktop não permitida.".into()),
    };
    state.request(method, &path, data).await
}

#[tauri::command]
pub async fn start_voice(accounts: State<'_, Accounts>) -> Result<Value, String> {
    let state = accounts.active().await?;
    state.ensure_process()?;
    if state.protocol_version.load(Ordering::Relaxed) != 1 {
        return Err("A versão do protocolo do núcleo ainda não foi validada.".into());
    }
    state
        .request(Method::POST, "/api/voice/start", Some(json!({})))
        .await
}

#[tauri::command]
pub async fn stop_voice(accounts: State<'_, Accounts>) -> Result<Value, String> {
    let state = accounts.active().await?;
    state.ensure_process()?;
    if state.protocol_version.load(Ordering::Relaxed) != 1 {
        return Err("A versão do protocolo do núcleo ainda não foi validada.".into());
    }
    state
        .request(Method::POST, "/api/voice/stop", Some(json!({})))
        .await
}
