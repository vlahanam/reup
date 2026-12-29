#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use reup_core::Engine;
use serde_json::Value;
use std::{
    sync::{Arc, OnceLock},
    time::Duration,
};
type Startup = Arc<OnceLock<Result<Arc<Engine>, String>>>;
use tauri::Manager;

#[tauri::command]
async fn call(
    app: tauri::AppHandle,
    startup: tauri::State<'_, Startup>,
    action: String,
    data: Value,
) -> Result<Value, String> {
    if action == "ready" {
        return match startup.get() {
            None => Ok(Value::Bool(false)),
            Some(Ok(_)) => Ok(Value::Bool(true)),
            Some(Err(e)) => Err(e.clone()),
        };
    }
    let engine = startup
        .get()
        .ok_or("Đang khởi động PostgreSQL 18")?
        .as_ref()
        .map_err(Clone::clone)?;
    let core = engine.clone();
    let allow = action == "detail";
    let id = data["id"].as_i64();
    let mut result = tauri::async_runtime::spawn_blocking(move || {
        core.call(&action, data).map_err(|e| e.to_string())
    })
    .await
    .map_err(|e| e.to_string())??;
    if allow {
        if let Some(n) = id {
            for (key, path) in [
                ("poster", engine.job(n).join("poster.jpg")),
                ("previewPath", engine.job(n).join("preview.mp4")),
            ] {
                if path.is_file() {
                    app.asset_protocol_scope()
                        .allow_file(&path)
                        .map_err(|e| e.to_string())?;
                    result[key] = serde_json::json!(path);
                }
            }
            for key in ["path", "result"] {
                if let Some(file) = result[key].as_str() {
                    app.asset_protocol_scope()
                        .allow_file(file)
                        .map_err(|e| e.to_string())?;
                }
            }
        }
    }
    Ok(result)
}
fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .setup(|app| {
            let runtime = app.path().resource_dir()?.join("runtime/worker.py");
            let worker = if cfg!(debug_assertions) && !runtime.exists() {
                std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
                    .join("../../../workers/python/worker.py")
            } else {
                runtime
            };
            let home = app.path().app_local_data_dir()?;
            let startup = Startup::default();
            app.manage(startup.clone());
            std::thread::spawn(move || {
                let opened = Engine::open(home, worker)
                    .map(Arc::new)
                    .map_err(|e| format!("{e:#}"));
                let _ = startup.set(opened);
                let Ok(engine) = startup.wait() else { return };
                loop {
                    match engine.tick() {
                        Ok(true) => continue,
                        Err(e) => eprintln!("queue: {e}"),
                        _ => {}
                    }
                    std::thread::sleep(Duration::from_millis(500));
                }
            });
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![call])
        .build(tauri::generate_context!())
        .expect("Không mở được Reup Studio")
        .run(|app, event| {
            if let tauri::RunEvent::Exit = event {
                if let Ok(engine) = app.state::<Startup>().wait() {
                    engine.shutdown();
                }
            }
        });
}
