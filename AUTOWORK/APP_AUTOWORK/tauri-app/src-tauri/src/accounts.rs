use crate::bridge::CoreBridge;
use reqwest::{redirect, Client, Method, RequestBuilder, Response, StatusCode, Url};
use serde::{Deserialize, Serialize};
use serde_json::json;
use std::{env, fs, path::PathBuf, sync::Arc, time::{Duration, Instant}};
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
    email_confirmed_at: Option<String>,
    #[serde(default)]
    user_metadata: serde_json::Value,
}

impl User {
    fn preferred_name(&self) -> &str {
        self.user_metadata.get("preferred_name")
            .and_then(serde_json::Value::as_str)
            .map(str::trim)
            .filter(|name| valid_preferred_name(name))
            .unwrap_or_default()
    }
}

fn valid_preferred_name(name: &str) -> bool {
    name.chars().count() <= 120 && !name.chars().any(char::is_control)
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
    password_setup: Mutex<Option<PasswordSetup>>,
}

struct PasswordSetup {
    access_token: String,
    expires_at: Instant,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
enum Gender {
    Masculino,
    Feminino,
    Outro,
    PrefiroNaoInformar,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Registration {
    name: String,
    #[serde(default)]
    preferred_name: String,
    gender: Gender,
    email: String,
    email_confirmation: String,
    password: String,
    password_confirmation: String,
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
            password_setup: Mutex::new(None),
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
                .map(|_| "O Windows não conseguiu salvar a sessão. Você poderá precisar entrar novamente ao reabrir.")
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
                    view.session_notice = Some("Sua sessão expirou. Entre novamente com e-mail e senha.");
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

fn new_password(password: &str, confirmation: &str) -> Result<(), String> {
    if password != confirmation {
        return Err("As senhas precisam ser iguais.".into());
    }
    if password.chars().count() < 8 {
        return Err("Use uma senha com pelo menos 8 caracteres.".into());
    }
    if password.len() > 72 {
        return Err("A senha é longa demais. Use menos caracteres.".into());
    }
    Ok(())
}

async fn auth_response(request: RequestBuilder, fallback: &str) -> Result<Response, String> {
    let response = request.send().await.map_err(|_| "Sem conexão com o serviço de login.")?;
    let status = response.status();
    if status.is_success() {
        return Ok(response);
    }
    if status == StatusCode::TOO_MANY_REQUESTS {
        return Err("Muitas tentativas. Aguarde antes de tentar novamente.".into());
    }
    if status.is_server_error() {
        return Err("O serviço de login está temporariamente indisponível.".into());
    }
    let error = response.json::<serde_json::Value>().await.unwrap_or_default();
    let message = match error.get("error_code").and_then(serde_json::Value::as_str) {
        Some("email_not_confirmed") => "Confirme seu e-mail em «Confirmar cadastro».",
        Some("weak_password") => "Escolha uma senha mais forte.",
        Some("same_password") => "Escolha uma senha diferente da atual.",
        Some("user_already_exists" | "email_exists") =>
            "Já existe uma conta com esse e-mail. Entre ou use «Definir ou recuperar senha».",
        _ => fallback,
    };
    Err(message.into())
}

impl Accounts {
    async fn signed_out(&self) -> Result<(MutexGuard<'_, Option<ActiveAccount>>, &Provider), String> {
        let provider = self.provider.as_ref().ok_or("O provedor de login ainda não está configurado.")?;
        let account = self.account.lock().await;
        if account.is_some() {
            return Err("Saia da conta atual antes de entrar com outro e-mail.".into());
        }
        Ok((account, provider))
    }

    fn request(&self, provider: &Provider, method: Method, endpoint: &str) -> RequestBuilder {
        self.client.request(method, provider.endpoint(endpoint)).header("apikey", &provider.key)
    }

    async fn register(&self, registration: Registration) -> Result<(), String> {
        let name = registration.name.trim();
        if name.is_empty() || name.chars().count() > 120 || name.chars().any(char::is_control) {
            return Err("Informe um nome válido de até 120 caracteres.".into());
        }
        let preferred_name = registration.preferred_name.trim();
        if !valid_preferred_name(preferred_name) {
            return Err("Informe uma forma de tratamento válida de até 120 caracteres.".into());
        }
        let email = email_address(&registration.email)?;
        if !email.eq_ignore_ascii_case(email_address(&registration.email_confirmation)?) {
            return Err("Os endereços de e-mail precisam ser iguais.".into());
        }
        new_password(&registration.password, &registration.password_confirmation)?;
        let (_account, provider) = self.signed_out().await?;
        let response = auth_response(
            self.request(provider, Method::POST, "/auth/v1/signup").json(&json!({
                "email": email, "password": registration.password,
                "data": {"name": name, "gender": registration.gender, "preferred_name": preferred_name}
            })),
            "Não foi possível iniciar o cadastro. Confira os dados e tente novamente.",
        ).await?;
        let result: serde_json::Value = response.json().await.map_err(|_| "Resposta de cadastro inválida.")?;
        if result.get("access_token").is_some_and(|token| !token.is_null()) {
            return Err("O provedor precisa exigir a confirmação do e-mail para concluir o cadastro.".into());
        }
        Ok(())
    }

    async fn verify_email(&self, provider: &Provider, email: &str, code: &str, purpose: &str)
        -> Result<VerifiedSession, String>
    {
        let code = code.trim();
        if !(6..=10).contains(&code.len()) || !code.bytes().all(|byte| byte.is_ascii_digit()) {
            return Err("Informe o código numérico recebido por e-mail.".into());
        }
        let response = auth_response(
            self.request(provider, Method::POST, "/auth/v1/verify")
                .json(&json!({"email": email, "token": code, "type": purpose})),
            "Código inválido ou expirado. Confira o e-mail ou peça outro código.",
        ).await?;
        self.decode_session(response, email).await
    }

    async fn decode_session(&self, response: Response, email: &str) -> Result<VerifiedSession, String> {
        let session: VerifiedSession = response.json().await.map_err(|_| "Resposta de login inválida.")?;
        if !session.valid() || !session.user.email.eq_ignore_ascii_case(email) {
            return Err("O serviço retornou uma conta diferente da solicitada.".into());
        }
        if session.user.email_confirmed_at.as_deref().unwrap_or_default().is_empty() {
            return Err("Confirme seu e-mail em «Confirmar cadastro».".into());
        }
        Ok(session)
    }

    async fn sign_in(&self, email: &str, password: &str, remember: bool) -> Result<AccountView, String> {
        let email = email_address(email)?;
        if password.is_empty() || password.len() > 1024 {
            return Err("Informe a senha da sua conta.".into());
        }
        let (mut account, provider) = self.signed_out().await?;
        let response = auth_response(
            self.request(provider, Method::POST, "/auth/v1/token?grant_type=password")
                .json(&json!({"email": email, "password": password})),
            "E-mail ou senha inválidos. Para definir sua senha, use «Definir ou recuperar senha».",
        ).await?;
        let session = self.decode_session(response, email).await?;
        self.start_session(&mut account, provider, session, remember).await
    }

    async fn confirm_signup(&self, email: &str, code: &str, remember: bool) -> Result<AccountView, String> {
        let email = email_address(email)?;
        let (mut account, provider) = self.signed_out().await?;
        let session = self.verify_email(provider, email, code, "signup").await?;
        self.start_session(&mut account, provider, session, remember).await
    }

    async fn start_session(&self, account: &mut Option<ActiveAccount>, provider: &Provider,
        session: VerifiedSession, remember: bool) -> Result<AccountView, String>
    {
        if !remember {
            self.clear_saved_session()?;
        }
        self.password_setup.lock().await.take();
        *account = Some(self.prepare_account(provider, session, remember));
        Ok(self.view(account))
    }

    async fn request_password_code(&self, email: &str) -> Result<(), String> {
        let email = email_address(email)?;
        let (_account, provider) = self.signed_out().await?;
        self.password_setup.lock().await.take();
        auth_response(
            self.request(provider, Method::POST, "/auth/v1/recover").json(&json!({"email": email})),
            "Não foi possível solicitar o código. Confira o e-mail e tente novamente.",
        ).await?;
        Ok(())
    }

    async fn confirm_password_email(&self, email: &str, code: &str) -> Result<(), String> {
        let email = email_address(email)?;
        let (_account, provider) = self.signed_out().await?;
        let mut pending = self.password_setup.lock().await;
        pending.take();
        let session = self.verify_email(provider, email, code, "recovery").await?;
        *pending = Some(PasswordSetup {
            access_token: session.access_token,
            expires_at: Instant::now() + Duration::from_secs(900),
        });
        Ok(())
    }

    async fn set_password(&self, password: &str, confirmation: &str) -> Result<(), String> {
        new_password(password, confirmation)?;
        let (_account, provider) = self.signed_out().await?;
        let mut pending = self.password_setup.lock().await;
        let Some(setup) = pending.as_ref().filter(|setup| Instant::now() < setup.expires_at) else {
            pending.take();
            return Err("A confirmação expirou. Solicite um novo código para definir sua senha.".into());
        };
        auth_response(
            self.request(provider, Method::PUT, "/auth/v1/user")
                .bearer_auth(&setup.access_token).json(&json!({"password": password})),
            "Não foi possível salvar a senha. Tente novamente.",
        ).await?;
        let setup = pending.take().expect("confirmação de senha verificada");
        let _ = self.request(provider, Method::POST, "/auth/v1/logout?scope=local")
            .bearer_auth(setup.access_token).timeout(Duration::from_secs(3)).send().await;
        Ok(())
    }
}

#[tauri::command]
pub async fn account_status(accounts: State<'_, Accounts>) -> Result<AccountView, String> {
    accounts.status().await
}

#[tauri::command]
pub async fn account_register(registration: Registration, accounts: State<'_, Accounts>) -> Result<(), String> {
    accounts.register(registration).await
}

#[tauri::command]
pub async fn account_sign_in(email: String, password: String, remember: bool, accounts: State<'_, Accounts>) -> Result<AccountView, String> {
    accounts.sign_in(&email, &password, remember).await
}

#[tauri::command]
pub async fn account_resend_signup(email: String, accounts: State<'_, Accounts>) -> Result<(), String> {
    let email = email_address(&email)?;
    let (_account, provider) = accounts.signed_out().await?;
    auth_response(
        accounts.request(provider, Method::POST, "/auth/v1/resend")
            .json(&json!({"email": email, "type": "signup"})),
        "Não foi possível reenviar o código de cadastro. Confira o e-mail e tente novamente.",
    ).await?;
    Ok(())
}

#[tauri::command]
pub async fn account_verify_signup(email: String, code: String, remember: bool, accounts: State<'_, Accounts>) -> Result<AccountView, String> {
    accounts.confirm_signup(&email, &code, remember).await
}

#[tauri::command]
pub async fn account_request_password_code(email: String, accounts: State<'_, Accounts>) -> Result<(), String> {
    accounts.request_password_code(&email).await
}

#[tauri::command]
pub async fn account_verify_password_code(email: String, code: String, accounts: State<'_, Accounts>) -> Result<(), String> {
    accounts.confirm_password_email(&email, &code).await
}

#[tauri::command]
pub async fn account_set_password(password: String, confirmation: String, accounts: State<'_, Accounts>) -> Result<(), String> {
    accounts.set_password(&password, &confirmation).await
}

#[tauri::command]
pub async fn account_open_profile(app: AppHandle, accounts: State<'_, Accounts>, import_legacy: bool) -> Result<AccountView, String> {
    let mut guard = accounts.account.lock().await;
    let account = guard.as_mut().ok_or("Entre na sua conta primeiro.")?;
    if account.runtime.is_none() {
        let bridge = Arc::new(CoreBridge::new(
            app,
            account.profile.clone(),
            account.session.user.preferred_name().to_owned(),
        ));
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
    accounts.password_setup.lock().await.take();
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
    use serde_json::Value;
    use std::{
        io::{BufRead, BufReader, Read, Write},
        net::TcpListener,
        thread,
    };

    const TEST_PROJECT: &str = "abcdefghijklmnopqrst";

    struct Exchange {
        request: &'static str,
        payload: Value,
        status: &'static str,
        response: Value,
        bearer: Option<&'static str>,
    }

    fn exchange(request: &'static str, payload: Value, status: &'static str, response: Value) -> Exchange {
        Exchange { request, payload, status, response, bearer: None }
    }

    fn mock_provider(exchanges: Vec<Exchange>) -> (Url, thread::JoinHandle<()>) {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let url = Url::parse(&format!("http://{}", listener.local_addr().unwrap())).unwrap();
        let mock = thread::spawn(move || {
            for expected in exchanges {
                let (mut socket, _) = listener.accept().unwrap();
                socket.set_read_timeout(Some(Duration::from_secs(5))).unwrap();
                let mut reader = BufReader::new(&mut socket);
                let mut request = String::new();
                reader.read_line(&mut request).unwrap();
                assert_eq!(request.trim_end(), format!("{} HTTP/1.1", expected.request));
                let mut length = 0;
                let mut authorization = None;
                for line in reader.by_ref().lines() {
                    let line = line.unwrap();
                    if line.is_empty() {
                        break;
                    }
                    let (name, value) = line.split_once(':').unwrap();
                    if name.eq_ignore_ascii_case("content-length") {
                        length = value.trim().parse().unwrap();
                    }
                    if name.eq_ignore_ascii_case("authorization") {
                        authorization = Some(value.trim().to_owned());
                    }
                }
                assert_eq!(authorization, expected.bearer.map(|token| format!("Bearer {token}")));
                let mut payload = vec![0; length];
                reader.read_exact(&mut payload).unwrap();
                let actual = if payload.is_empty() { Value::Null } else { serde_json::from_slice(&payload).unwrap() };
                assert_eq!(actual, expected.payload);
                let response = expected.response.to_string();
                write!(socket, "HTTP/1.1 {}\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: {}\r\n\r\n{}",
                    expected.status, response.len(), response).unwrap();
            }
        });
        (url, mock)
    }

    fn test_accounts(directory: PathBuf, url: Url) -> Accounts {
        let mut accounts = Accounts::new(directory);
        accounts.provider = Some(Provider { url, project: TEST_PROJECT.into(), key: "sb_publishable_test".into() });
        accounts
    }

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

    #[test]
    fn a_preferred_name_is_optional_for_existing_accounts() {
        let mut user = json!({"id": Uuid::new_v4(), "email": "pessoa@example.invalid"});
        assert_eq!(serde_json::from_value::<User>(user.clone()).unwrap().preferred_name(), "");
        for preferred_name in [json!(42), json!("  "), json!("nome\u{0000}inválido"), json!("a".repeat(121))] {
            user["user_metadata"] = json!({"preferred_name": preferred_name});
            assert_eq!(serde_json::from_value::<User>(user.clone()).unwrap().preferred_name(), "");
        }
    }

    #[cfg(windows)]
    #[test]
    fn restores_and_rotates_the_session_for_the_same_profile() {
        let directory = env::temp_dir().join(format!("autowork-restore-test-{}", Uuid::new_v4()));
        let user_id = Uuid::new_v4().to_string();
        let session = json!({
            "user": {"id": user_id, "email": "pessoa@example.invalid",
                "user_metadata": {"preferred_name": "Lu"}},
            "access_token": "verified-test-access", "refresh_token": "rotated-test-refresh"
        });
        let refresh = "POST /auth/v1/token?grant_type=refresh_token";
        let (url, mock) = mock_provider(vec![
            exchange(refresh, json!({"refresh_token": "saved-test-refresh"}), "503 Service Unavailable", json!({})),
            exchange(refresh, json!({"refresh_token": "saved-test-refresh"}), "200 OK", session),
            exchange(refresh, json!({"refresh_token": "rotated-test-refresh"}), "400 Bad Request",
                json!({"error_code": "refresh_token_not_found"})),
        ]);
        let new_instance = || test_accounts(directory.clone(), url.clone());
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
            assert_eq!(view.profile_key, Some(format!("{TEST_PROJECT}:{user_id}")));
            assert_eq!(reopened.lock().await.as_ref().unwrap().profile, directory.join("profiles").join(TEST_PROJECT).join(&user_id));
            assert_eq!(reopened.lock().await.as_ref().unwrap().session.user.preferred_name(), "Lu");
            assert_eq!(crate::saved_session::read(&saved_path).unwrap().unwrap().refresh_token, "rotated-test-refresh");
            let expired = new_instance().status().await.unwrap();
            assert!(expired.email.is_none());
            assert!(expired.session_notice.is_some());
            assert!(!saved_path.exists());
        });
        mock.join().unwrap();
        fs::remove_dir(directory).unwrap();
    }

    #[test]
    fn first_signup_verifies_once_then_password_opens_the_same_profile() {
        let email = "pessoa@example.invalid";
        let password = "Cadastro-teste-42";
        let user_id = Uuid::new_v4();
        let session = json!({
            "user": {"id": user_id.to_string(), "email": email, "email_confirmed_at": "2026-12-30T12:00:00Z",
                "user_metadata": {"preferred_name": "Lu"}},
            "access_token": "test-access", "refresh_token": "test-refresh"
        });
        let sign_in = "POST /auth/v1/token?grant_type=password";
        let credentials = json!({"email": email, "password": password});
        let (url, mock) = mock_provider(vec![
            exchange("POST /auth/v1/signup",
                json!({"email": email, "password": password,
                    "data": {"name": "Pessoa Teste", "gender": "prefiro_nao_informar", "preferred_name": "Lu"}}),
                "200 OK", json!({"id": user_id.to_string(), "email": email})),
            exchange(sign_in, credentials.clone(), "400 Bad Request", json!({"error_code": "email_not_confirmed"})),
            exchange("POST /auth/v1/verify", json!({"email": email, "token": "123456", "type": "signup"}),
                "200 OK", session.clone()),
            exchange(sign_in, credentials, "200 OK", session),
        ]);
        let directory = env::temp_dir().join(format!("autowork-signup-test-{}", Uuid::new_v4()));
        let accounts = test_accounts(directory, url);
        let registration = |confirmation: &str| Registration {
            name: " Pessoa Teste ".into(),
            preferred_name: "  Lu  ".into(),
            gender: Gender::PrefiroNaoInformar,
            email: email.into(),
            email_confirmation: confirmation.into(),
            password: password.into(),
            password_confirmation: password.into(),
        };
        tauri::async_runtime::block_on(async {
            assert!(accounts.register(registration("outro@example.invalid")).await.is_err());
            let mut mismatched = registration(email);
            mismatched.password_confirmation = "Diferente-42".into();
            assert!(accounts.register(mismatched).await.is_err());
            let mut invalid = registration(email);
            invalid.preferred_name = "a".repeat(121);
            assert!(accounts.register(invalid).await.is_err());
            accounts.register(registration("PESSOA@example.invalid")).await.unwrap();
            assert!(accounts.lock().await.is_none());
            assert!(accounts.sign_in(email, password, false).await.err().unwrap().contains("Confirmar cadastro"));
            let first = accounts.confirm_signup(email, "123456", false).await.unwrap();
            assert_eq!(accounts.lock().await.as_ref().unwrap().session.user.preferred_name(), "Lu");
            accounts.lock().await.take();
            let later = accounts.sign_in(email, password, false).await.unwrap();
            assert_eq!(first.profile_key, Some(format!("{TEST_PROJECT}:{user_id}")));
            assert_eq!(later.profile_key, first.profile_key);
            assert_eq!(accounts.lock().await.as_ref().unwrap().session.user.preferred_name(), "Lu");
        });
        mock.join().unwrap();
    }

    #[test]
    fn password_recovery_keeps_the_profile_locked_and_allows_retry_after_verification() {
        let email = "pessoa@example.invalid";
        let password = "Nova-senha-teste-42";
        let session = json!({
            "user": {"id": Uuid::new_v4().to_string(), "email": email, "email_confirmed_at": "2026-12-30T12:00:00Z"},
            "access_token": "recovery-access", "refresh_token": "recovery-refresh"
        });
        let user_update = |status, response| Exchange {
            bearer: Some("recovery-access"),
            ..exchange("PUT /auth/v1/user", json!({"password": password}), status, response)
        };
        let (url, mock) = mock_provider(vec![
            exchange("POST /auth/v1/recover", json!({"email": email}), "200 OK", json!({})),
            exchange("POST /auth/v1/verify", json!({"email": email, "token": "123456", "type": "recovery"}),
                "200 OK", session),
            user_update("503 Service Unavailable", json!({})),
            user_update("200 OK", json!({})),
            Exchange { bearer: Some("recovery-access"),
                ..exchange("POST /auth/v1/logout?scope=local", Value::Null, "200 OK", json!({})) },
        ]);
        let directory = env::temp_dir().join(format!("autowork-recovery-test-{}", Uuid::new_v4()));
        let accounts = test_accounts(directory, url);
        tauri::async_runtime::block_on(async {
            assert!(accounts.set_password(password, password).await.is_err());
            accounts.request_password_code(email).await.unwrap();
            accounts.confirm_password_email(email, "123456").await.unwrap();
            assert!(accounts.lock().await.is_none());
            assert!(accounts.set_password(password, password).await.is_err());
            accounts.set_password(password, password).await.unwrap();
            assert!(accounts.lock().await.is_none());
            assert!(accounts.set_password(password, password).await.is_err());
        });
        mock.join().unwrap();
    }
}
