use crate::accounts::Accounts;
use serde_json::{json, Value};
use std::sync::Mutex;
use tauri::{AppHandle, Manager, State, WebviewUrl, WebviewWindowBuilder};
use tauri_plugin_global_shortcut::{GlobalShortcutExt, Shortcut};

pub struct QuickShortcut(pub Mutex<Value>);

pub async fn open(app: &AppHandle) -> Result<(), String> {
    let accounts = app.state::<Accounts>();
    let guard = accounts.lock().await;
    if !Accounts::is_active(&guard) {
        if let Some(window) = app.get_webview_window("main") {
            let _ = window.show();
            let _ = window.unminimize();
            let _ = window.set_focus();
        }
        return Err("Entre na sua conta para abrir o acesso rápido.".into());
    }
    if let Some(window) = app.get_webview_window("quick") {
        window.show().map_err(|e| e.to_string())?;
        window.unminimize().map_err(|e| e.to_string())?;
        window.set_focus().map_err(|e| e.to_string())?;
    } else {
        WebviewWindowBuilder::new(app, "quick", WebviewUrl::App("index.html?quick=1".into()))
            .title("AUTOWORK — Acesso rápido")
            .inner_size(760.0, 580.0)
            .min_inner_size(420.0, 400.0)
            .center()
            .always_on_top(true)
            .build()
            .map_err(|e| e.to_string())?;
    }
    Ok(())
}

#[tauri::command]
pub async fn open_quick(app: AppHandle) -> Result<(), String> {
    open(&app).await
}

#[tauri::command]
pub fn quick_shortcut_status(state: State<'_, QuickShortcut>) -> Value {
    state
        .0
        .lock()
        .map(|v| v.clone())
        .unwrap_or_else(|_| json!({"registered":false}))
}

#[tauri::command]
pub async fn set_quick_shortcut(
    shortcut: String,
    app: AppHandle,
    state: State<'_, QuickShortcut>,
) -> Result<Value, String> {
    let accounts = app.state::<Accounts>();
    let account = accounts.lock().await;
    if !Accounts::is_active(&account) {
        return Err("Entre na sua conta para alterar os atalhos.".into());
    }
    if shortcut.len() > 80
        || !(shortcut.contains("Control+")
            || shortcut.contains("Alt+")
            || shortcut.contains("Super+"))
    {
        return Err("Use Control+, Alt+ ou Super+ e uma tecla. Exemplo: Control+Space".into());
    }
    let parsed: Shortcut = shortcut.parse().map_err(|_| "Atalho inválido")?;
    let mut value = state.0.lock().map_err(|_| "Preferência indisponível")?;
    if value.get("shortcut").and_then(Value::as_str) == Some(&shortcut)
        && value.get("registered").and_then(Value::as_bool) == Some(true)
    {
        return Ok(value.clone());
    }
    // Register new first: a collision must not discard the working old shortcut.
    app.global_shortcut()
        .register(parsed)
        .map_err(|e| format!("Atalho indisponível ou em conflito: {e}"))?;
    if let Some(old) = value.get("shortcut").and_then(Value::as_str) {
        if old != shortcut {
            let _ = app.global_shortcut().unregister(old);
        }
    }
    *value = json!({"shortcut": shortcut, "registered":true});
    let directory = app.path().app_data_dir().map_err(|e| e.to_string())?;
    std::fs::create_dir_all(&directory).map_err(|e| e.to_string())?;
    std::fs::write(directory.join("quick-shortcut.json"), value.to_string())
        .map_err(|e| e.to_string())?;
    Ok(value.clone())
}
