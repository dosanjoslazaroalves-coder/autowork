mod accounts;
#[cfg(windows)]
mod saved_session;
mod bridge;
mod quick;

use serde_json::json;
use std::sync::Mutex;
use tauri::{Emitter, Manager, RunEvent};
use tauri_plugin_global_shortcut::{GlobalShortcutExt, ShortcutState};

pub fn run() {
    let app = tauri::Builder::default()
        .on_window_event(|window, event| {
            if window.label() == "main"
                && matches!(event, tauri::WindowEvent::CloseRequested { .. })
            {
                window.app_handle().exit(0);
            }
            if matches!(
                event,
                tauri::WindowEvent::Resized(_) | tauri::WindowEvent::Focused(_)
            ) {
                let _ = window.emit(
                    "desktop://minimized",
                    window.is_minimized().unwrap_or(false),
                );
            }
        })
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.set_focus();
            }
        }))
        .plugin(
            tauri_plugin_global_shortcut::Builder::new()
                .with_handler(|app, _, event| {
                    if event.state() == ShortcutState::Pressed {
                    let handle = app.clone();
                        tauri::async_runtime::spawn(async move { let _ = quick::open(&handle).await; });
                    }
                })
                .build(),
        )
        .setup(|app| {
            let directory = app.path().app_data_dir()?;
            let saved = std::fs::read_to_string(directory.join("quick-shortcut.json"))
                .ok()
                .and_then(|text| serde_json::from_str::<serde_json::Value>(&text).ok());
            let shortcut = saved
                .as_ref()
                .and_then(|v| v.get("shortcut"))
                .and_then(|v| v.as_str())
                .unwrap_or("Control+Space");
            let registered = app.global_shortcut().register(shortcut);
            app.manage(quick::QuickShortcut(Mutex::new(
                json!({"shortcut":shortcut,
                "registered":registered.is_ok(),"error":registered.err().map(|e|e.to_string())}),
            )));
            app.manage(accounts::Accounts::new(accounts::data_directory(app.handle())?));
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            accounts::account_status,
            accounts::account_register,
            accounts::account_sign_in,
            accounts::account_resend_signup,
            accounts::account_verify_signup,
            accounts::account_request_password_code,
            accounts::account_verify_password_code,
            accounts::account_set_password,
            accounts::account_open_profile,
            accounts::account_sign_out,
            bridge::get_core_status,
            bridge::send_command,
            bridge::start_voice,
            bridge::stop_voice,
            bridge::subscribe_core,
            bridge::desktop_request,
            quick::open_quick,
            quick::set_quick_shortcut,
            quick::quick_shortcut_status
        ])
        .build(tauri::generate_context!())
        .expect("Falha ao iniciar AUTOWORK Desktop");

    app.run(|handle, event| {
        if matches!(event, RunEvent::Exit) {
            if let Some(accounts) = handle.try_state::<accounts::Accounts>() {
                accounts.shutdown();
            }
        }
    });
}
