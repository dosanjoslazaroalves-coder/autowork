use crate::bridge::CoreBridge;
use reqwest::{redirect, Client, StatusCode, Url};
use serde::{Deserialize, Serialize};
use serde_json::json;
use std::{env, fs, path::PathBuf, sync::Arc, time::Duration};
use tauri::{AppHandle, Manager, State};
use tokio::sync::{Mutex, MutexGuard};
use uuid::Uuid;

#[derive(Deserialize)]
struct ProviderConfig {
    url: String,
    publishable_key: String,
}

struct Provider {
    url: Url,
    project: String,
    key: String,
}

impl Provider {
    fn parse(config: ProviderConfig) -> Option<Self> {
        let url = Url::parse(config.url.trim()).ok()?;
        let project = url.host_str()?.strip_suffix(".supabase.co")?;
        if url.scheme() != "https"
            || url.port().is_some()
            || !url.username().is_empty()
            || url.password().is_some()
            || url.path() != "/"
            || url.query().is_some()
            || url.fragment().is_some()
            || project.len() != 20
            || !project.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit())
            || !config.publishable_key.starts_with("sb_publishable_")
            || !config.publishable_key.bytes().all(|b| b.is_ascii_alphanumeric() || b"_-".contains(&b))
        {
            return None;
        }
        Some(Self { project: project.to_owned(), url, key: config.publishable_key })
    }

    fn load(directory: &std::path::Path) -> Option<Self> {
        let url = option_env!("AUTOWORK_AUTH_URL").filter(|value| !value.is_empty());
        let key = option_env!("AUTOWORK_AUTH_PUBLISHABLE_KEY").filter(|value| !value.is_empty());
        if let (Some(url), Some(key)) = (url, key) {
            return Self::parse(ProviderConfig { url: url.into(), publishable_key: key.into() });
        }
        let text = fs::read_to_string(directory.join("auth-provider.json")).ok()?;
        Self::parse(serde_json::from_str(&text).ok()?)
    }

    fn endpoint(&self, path: &str) -> Url {
        self.url.join(path).expect("caminho fixo da API de autenticação")
    }
}

#[derive(Deserialize)]
struct User {
    id: Uuid,
    email: String,
}

#[derive(Deserialize)]
struct VerifiedSession {
    user: User,
    access_token: String,
    refresh_token: String,
}

pub struct ActiveAccount {
    session: VerifiedSession,
    profile: PathBuf,
    runtime: Option<Arc<CoreBridge>>,
    session_notice: Option<&'static str>,
}

pub struct Accounts {
    directory: PathBuf,
    provider: Option<Provider>,
    client: Client,
    account: Mutex<Option<ActiveAccount>>,
}

#[derive(Serialize)]
pub struct AccountView {
    configured: bool,
    email: Option<String>,
    profile_key: Option<String>,
    active: bool,
    legacy_available: bool,
    remember_supported: bool,
    session_notice: Option<&'static str>,
}

impl Accounts {
    pub fn new(directory: PathBuf) -> Self {
        Self {
            provider: Provider::load(&directory),
            directory,
            client: Client::builder()
                .redirect(redirect::Policy::none())
                .connect_timeout(Duration::from_secs(6))
                .timeout(Duration::from_secs(12))
                .build().expect("cliente HTTP de autenticação"),
            account: Mutex::new(None),
        }
    }

    pub async fn active(&self) -> Result<Arc<CoreBridge>, String> {
        self.account.lock().await.as_ref()
            .and_then(|account| account.runtime.clone())
            .ok_or_else(|| "Entre na sua conta para usar o AutoWork.".into())
    }

    pub async fn lock(&self) -> MutexGuard<'_, Option<ActiveAccount>> {
        self.account.lock().await
    }

    pub fn is_active(account: &Option<ActiveAccount>) -> bool {
        account.as_ref().is_some_and(|account| account.runtime.is_some())
    }

    fn view(&self, account: &Option<ActiveAccount>) -> AccountView {
        let active = Self::is_active(account);
        AccountView {
            configured: self.provider.is_some(),
            email: account.as_ref().map(|a| a.session.user.email.clone()),
            profile_key: account.as_ref().map(|a| format!("{}:{}", self.provider.as_ref().expect("provedor autenticado").project, a.session.user.id)),
            active,
            remember_supported: cfg!(windows),
            session_notice: account.as_ref().and_then(|a| a.session_notice),
            legacy_available: account.as_ref().is_some_and(|a| !active && !a.profile.exists()
                && ["desktop.sqlite3", "agenda.sqlite3", "requests.sqlite3"].iter()
                    .any(|name| self.directory.join(name).is_file())
                && !self.directory.join("legacy-profile-imported").exists()),
        }
    }

    fn prepare_account(&self, provider: &Provider, session: VerifiedSession, remember: bool) -> ActiveAccount {
        let profile = self.directory.join("profiles").join(&provider.project).join(session.user.id.to_string());
        #[cfg(windows)]
        let session_notice = if remember {
            let saved = crate::saved_session::SavedSession {
                user_id: session.user.id.to_string(),
                refresh_token: session.refresh_token.clone(),
            };
            crate::saved_session::write(&self.session_path(provider), &saved).err()
                .map(|_| "O Windows não conseguiu salvar a sessão. Você poderá precisar de um código ao reabrir.")
        } else {
            None
        };
        #[cfg(not(windows))]
        let session_notice = {
            let _ = remember;
            None
        };
        ActiveAccount { session, profile, runtime: None, session_notice }
    }

    #[cfg(windows)]
    fn session_path(&self, provider: &Provider) -> PathBuf {
        self.directory.join(format!("session-{}.bin", provider.project))
    }

    fn clear_saved_session(&self) -> Result<(), String> {
        #[cfg(windows)]
        if let Some(provider) = &self.provider {
            crate::saved_session::clear(&self.session_path(provider))
                .map_err(|_| "Não foi possível remover a sessão salva neste PC. Tente novamente.")?;
        }
        Ok(())
    }

    #[cfg(windows)]
    async fn restore(&self, provider: &Provider) -> Result<Option<ActiveAccount>, RestoreError> {
        let Some(saved) = crate::saved_session::read(&self.session_path(provider))
            .map_err(|_| RestoreError::Retry("O Windows não conseguiu abrir a sessão salva."))?
        else {
            return Ok(None);
        };
        let response = self.client.post(provider.endpoint("/auth/v1/token?grant_type=refresh_token"))
            .header("apikey", &provider.key)
            .json(&json!({"refresh_token": saved.refresh_token}))
            .send().await.map_err(|_| RestoreError::Retry("Sem conexão para restaurar sua sessão."))?;
        if !response.status().is_success() {
            let status = response.status();
            if status.is_client_error() && status != StatusCode::TOO_MANY_REQUESTS {
                let error = response.json::<serde_json::Value>().await.unwrap_or_default();
                if matches!(error.get("error_code").and_then(serde_json::Value::as_str),
                    Some("refresh_token_not_found" | "refresh_token_already_used" | "session_not_found"
                        | "session_expired" | "user_not_found" | "user_banned"))
                {
                    return Err(RestoreError::Expired);
                }
            }
            return Err(RestoreError::Retry("O serviço de login não conseguiu restaurar a sessão agora."));
        }
        let session: VerifiedSession = response.json().await
            .map_err(|_| RestoreError::Retry("Resposta de renovação de sessão inválida."))?;
        if !session.valid() || session.user.id.to_string() != saved.user_id {
            return Err(RestoreError::Expired);
        }
        Ok(Some(self.prepare_account(provider, session, true)))
    }

    async fn status(&self) -> Result<AccountView, String> {
        #[cfg_attr(not(windows), allow(unused_mut))]
        let mut account = self.account.lock().await;
        #[cfg(windows)]
        if let Some(provider) = self.provider.as_ref().filter(|_| account.is_none()) {
            match self.restore(provider).await {
                Ok(restored) => *account = restored,
                Err(RestoreError::Expired) => {
                    self.clear_saved_session()?;
                    let mut view = self.view(&account);
                    view.session_notice = Some("Sua sessão expirou. Peça um novo código para entrar.");
                    return Ok(view);
                }
                Err(RestoreError::Retry(message)) => return Err(message.into()),
            }
        }
        Ok(self.view(&account))
    }

    pub fn shutdown(&self) {
        if let Ok(mut guard) = self.account.try_lock() {
            if let Some(runtime) = guard.take().and_then(|a| a.runtime) {
                runtime.shutdown();
            }
        }
    }
}

#[cfg(windows)]
enum RestoreError {
    Expired,
    Retry(&'static str),
}

impl VerifiedSession {
    fn valid(&self) -> bool {
        !self.user.id.is_nil() && email_address(&self.user.email).is_ok()
            && !self.access_token.is_empty() && !self.refresh_token.is_empty()
    }
}

fn email_address(value: &str) -> Result<&str, String> {
    let email = value.trim();
    if email.len() > 254 || email.chars().any(char::is_whitespace)
        || !email.split_once('@').is_some_and(|(left, right)| !left.is_empty() && right.contains('.') && !right.contains('@'))
    {
        return Err("Informe um e-mail válido.".into());
    }
    Ok(email)
}

fn auth_error(status: StatusCode, verification: bool) -> String {
    if status == StatusCode::TOO_MANY_REQUESTS {
        "Aguarde antes de pedir ou testar outro código.".into()
    } else if status.is_server_error() {
        "O serviço de login está temporariamente indisponível.".into()
    } else if verification {
        "Código inválido ou expirado. Confira o e-mail ou peça outro código.".into()
    } else {
        "Não foi possível enviar o código. Confira o e-mail e tente novamente.".into()
    }
}

#[tauri::command]
pub async fn account_status(accounts: State<'_, Accounts>) -> Result<AccountView, String> {
    accounts.status().await
}

#[tauri::command]
pub async fn account_request_code(email: String, create_account: bool, accounts: State<'_, Accounts>) -> Result<(), String> {
    let email = email_address(&email)?;
    let provider = accounts.provider.as_ref().ok_or("O provedor de login ainda não está configurado.")?;
    let account = accounts.account.lock().await;
    if account.is_some() {
        return Err("Saia da conta atual antes de entrar com outro e-mail.".into());
    }
    let response = accounts.client.post(provider.endpoint("/auth/v1/otp"))
        .header("apikey", &provider.key)
        .json(&json!({"email": email, "create_user": create_account}))
        .send().await.map_err(|_| "Sem conexão com o serviço de login.")?;
    if !response.status().is_success() {
        return Err(auth_error(response.status(), false));
    }
    Ok(())
}

#[tauri::command]
pub async fn account_verify_code(email: String, code: String, remember: bool, accounts: State<'_, Accounts>) -> Result<AccountView, String> {
    let email = email_address(&email)?;
    let code = code.trim();
    if !(6..=10).contains(&code.len()) || !code.bytes().all(|byte| byte.is_ascii_digit()) {
        return Err("Informe o código numérico recebido por e-mail.".into());
    }
    let provider = accounts.provider.as_ref().ok_or("O provedor de login ainda não está configurado.")?;
    let mut account = accounts.account.lock().await;
    if account.is_some() {
        return Err("Saia da conta atual antes de entrar com outro e-mail.".into());
    }
    let response = accounts.client.post(provider.endpoint("/auth/v1/verify"))
        .header("apikey", &provider.key)
        .json(&json!({"email": email, "token": code, "type": "email"}))
        .send().await.map_err(|_| "Sem conexão com o serviço de login.")?;
    if !response.status().is_success() {
        return Err(auth_error(response.status(), true));
    }
    let session: VerifiedSession = response.json().await.map_err(|_| "Resposta de login inválida.")?;
    if !session.valid() || !session.user.email.eq_ignore_ascii_case(email) {
        return Err("O serviço retornou uma conta diferente da solicitada.".into());
    }
    if !remember {
        accounts.clear_saved_session()?;
    }
    *account = Some(accounts.prepare_account(provider, session, remember));
    Ok(accounts.view(&account))
}

#[tauri::command]
pub async fn account_open_profile(app: AppHandle, accounts: State<'_, Accounts>, import_legacy: bool) -> Result<AccountView, String> {
    let mut guard = accounts.account.lock().await;
    let account = guard.as_mut().ok_or("Entre na sua conta primeiro.")?;
    if account.runtime.is_none() {
        let bridge = Arc::new(CoreBridge::new(app, account.profile.clone()));
        if import_legacy {
            bridge.import_profile(&accounts.directory).await?;
        }
        fs::create_dir_all(&account.profile).map_err(|_| "Não foi possível preparar os dados do perfil.")?;
        account.runtime = Some(bridge.clone());
        tauri::async_runtime::spawn(bridge.event_pump());
    }
    Ok(accounts.view(&guard))
}

#[tauri::command]
pub async fn account_sign_out(app: AppHandle, accounts: State<'_, Accounts>) -> Result<(), String> {
    let mut guard = accounts.account.lock().await;
    accounts.clear_saved_session()?;
    if let Some(account) = guard.take() {
        if let Some(quick) = app.get_webview_window("quick") {
            let _ = quick.close();
        }
        if let Some(runtime) = account.runtime {
            runtime.shutdown();
        }
        if let Some(provider) = &accounts.provider {
            let _ = accounts.client.post(provider.endpoint("/auth/v1/logout?scope=local"))
                .header("apikey", &provider.key)
                .bearer_auth(account.session.access_token)
                .timeout(Duration::from_secs(3))
                .send().await;
        }
    }
    Ok(())
}

pub fn data_directory(app: &AppHandle) -> tauri::Result<PathBuf> {
    if let Some(path) = env::var_os("AUTOWORK_STATE_DIR").map(PathBuf::from).filter(|p| p.is_absolute()) {
        return Ok(path);
    }
    app.path().app_data_dir()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn provider_only_accepts_https_project_and_publishable_key() {
        let config = |url: &str, key: &str| Provider::parse(ProviderConfig { url: url.into(), publishable_key: key.into() });
        let key = "sb_publishable_test-key";
        assert!(config("https://abcdefghijklmnopqrst.supabase.co", key).is_some());
        assert!(config("http://abcdefghijklmnopqrst.supabase.co", key).is_none());
        assert!(config("https://abcdefghijklmnopqrst.supabase.co.example.org", key).is_none());
        assert!(config("https://abcdefghijklmnopqrst.supabase.co", "sb_secret_test").is_none());
        assert!(config("https://abcdefghijklmnopqrst.supabase.co/auth/v1", key).is_none());
    }

    #[cfg(windows)]
    #[test]
    fn restores_and_rotates_the_session_for_the_same_profile() {
        use std::{io::{BufRead, BufReader, Read, Write}, net::TcpListener, thread};

        let directory = env::temp_dir().join(format!("autowork-restore-test-{}", Uuid::new_v4()));
        let user_id = Uuid::new_v4().to_string();
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let url = Url::parse(&format!("http://{}", listener.local_addr().unwrap())).unwrap();
        let project = "abcdefghijklmnopqrst";
        let mock = {
            let user_id = user_id.clone();
            thread::spawn(move || {
                let session = json!({"user": {"id": user_id, "email": "pessoa@example.invalid"},
                    "access_token": "verified-test-access", "refresh_token": "rotated-test-refresh"});
                for (token, status, body) in [
                    ("saved-test-refresh", "503 Service Unavailable", json!({})),
                    ("saved-test-refresh", "200 OK", session),
                    ("rotated-test-refresh", "400 Bad Request", json!({"error_code": "refresh_token_not_found"})),
                ] {
                    let (mut socket, _) = listener.accept().unwrap();
                    socket.set_read_timeout(Some(Duration::from_secs(3))).unwrap();
                    let mut reader = BufReader::new(&mut socket);
                    let mut request = String::new();
                    reader.read_line(&mut request).unwrap();
                    assert!(request.starts_with("POST /auth/v1/token?grant_type=refresh_token "));
                    let mut length = 0;
                    for line in reader.by_ref().lines() {
                        let line = line.unwrap();
                        if line.is_empty() {
                            break;
                        }
                        if let Some(value) = line.to_ascii_lowercase().strip_prefix("content-length: ") {
                            length = value.parse().unwrap();
                        }
                    }
                    let mut payload = vec![0; length];
                    reader.read_exact(&mut payload).unwrap();
                    assert_eq!(serde_json::from_slice::<serde_json::Value>(&payload).unwrap(), json!({"refresh_token": token}));
                    write!(socket, "HTTP/1.1 {}\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: {}\r\n\r\n{}", status, body.to_string().len(), body).unwrap();
                }
            })
        };
        let new_instance = || {
            let mut accounts = Accounts::new(directory.clone());
            accounts.provider = Some(Provider { url: url.clone(), project: project.into(), key: "sb_publishable_test".into() });
            accounts
        };
        let first = new_instance();
        let saved_path = first.session_path(first.provider.as_ref().unwrap());
        crate::saved_session::write(&saved_path, &crate::saved_session::SavedSession {
            user_id: user_id.clone(), refresh_token: "saved-test-refresh".into(),
        }).unwrap();

        tauri::async_runtime::block_on(async {
            assert!(first.status().await.is_err());
            assert!(saved_path.is_file());
            let reopened = new_instance();
            let view = reopened.status().await.unwrap();
            assert_eq!(view.email.as_deref(), Some("pessoa@example.invalid"));
            assert_eq!(view.profile_key, Some(format!("{project}:{user_id}")));
            assert_eq!(reopened.lock().await.as_ref().unwrap().profile, directory.join("profiles").join(project).join(&user_id));
            assert_eq!(crate::saved_session::read(&saved_path).unwrap().unwrap().refresh_token, "rotated-test-refresh");
            let expired = new_instance().status().await.unwrap();
            assert!(expired.email.is_none());
            assert!(expired.session_notice.is_some());
            assert!(!saved_path.exists());
        });
        mock.join().unwrap();
        fs::remove_dir(directory).unwrap();
    }
}
