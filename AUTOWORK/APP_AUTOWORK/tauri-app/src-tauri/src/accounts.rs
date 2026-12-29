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
}

pub struct ActiveAccount {
    session: VerifiedSession,
    profile: PathBuf,
    runtime: Option<Arc<CoreBridge>>,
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
            legacy_available: account.as_ref().is_some_and(|a| !active && !a.profile.exists()
                && ["desktop.sqlite3", "agenda.sqlite3", "requests.sqlite3"].iter()
                    .any(|name| self.directory.join(name).is_file())
                && !self.directory.join("legacy-profile-imported").exists()),
        }
    }

    pub fn shutdown(&self) {
        if let Ok(mut guard) = self.account.try_lock() {
            if let Some(runtime) = guard.take().and_then(|a| a.runtime) {
                runtime.shutdown();
            }
        }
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
    let account = accounts.account.lock().await;
    Ok(accounts.view(&account))
}

#[tauri::command]
pub async fn account_request_code(email: String, accounts: State<'_, Accounts>) -> Result<(), String> {
    let email = email_address(&email)?;
    let provider = accounts.provider.as_ref().ok_or("O provedor de login ainda não está configurado.")?;
    let account = accounts.account.lock().await;
    if account.is_some() {
        return Err("Saia da conta atual antes de entrar com outro e-mail.".into());
    }
    let response = accounts.client.post(provider.endpoint("/auth/v1/otp"))
        .header("apikey", &provider.key)
        .json(&json!({"email": email, "create_user": true}))
        .send().await.map_err(|_| "Sem conexão com o serviço de login.")?;
    if !response.status().is_success() {
        return Err(auth_error(response.status(), false));
    }
    Ok(())
}

#[tauri::command]
pub async fn account_verify_code(email: String, code: String, accounts: State<'_, Accounts>) -> Result<AccountView, String> {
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
    if session.user.id.is_nil() || session.access_token.is_empty() || !session.user.email.eq_ignore_ascii_case(email) {
        return Err("O serviço retornou uma conta diferente da solicitada.".into());
    }
    let profile = accounts.directory.join("profiles").join(&provider.project).join(session.user.id.to_string());
    *account = Some(ActiveAccount { session, profile, runtime: None });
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
}
