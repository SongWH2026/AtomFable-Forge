use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;

use tauri::Manager;

/// Must match `src/api/client.ts` PYTHON_API_PORT
const PYTHON_API_PORT: u16 = 18765;

struct PythonSidecar(Mutex<Option<Child>>);

fn project_root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .expect("project root")
        .to_path_buf()
}

fn sandbox_dir() -> PathBuf {
    PathBuf::from(env!("GENESIS_SANDBOX_DIR"))
}

fn python_executable(root: &Path) -> PathBuf {
    let venv = if cfg!(windows) {
        root.join(".venv/Scripts/python.exe")
    } else {
        root.join(".venv/bin/python")
    };
    if venv.is_file() {
        return venv;
    }
    if cfg!(windows) {
        PathBuf::from("python")
    } else {
        PathBuf::from("python3")
    }
}

fn spawn_fastapi(root: &Path) -> Result<Child, String> {
    let python = python_executable(root);
    let mut cmd = Command::new(&python);
    cmd.current_dir(root)
        .env("PYTHONUNBUFFERED", "1")
        .args([
            "-m",
            "uvicorn",
            "backend.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            &PYTHON_API_PORT.to_string(),
            "--log-level",
            "warning",
        ])
        .stdout(Stdio::null())
        .stderr(Stdio::piped());

    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x08000000;
        cmd.creation_flags(CREATE_NO_WINDOW);
    }

    cmd.spawn().map_err(|e| {
        format!(
            "Failed to start FastAPI ({}). Run `npm run setup:python` first. Error: {e}",
            python.display()
        )
    })
}

fn stop_sidecar(state: &PythonSidecar) {
    if let Ok(mut guard) = state.0.lock() {
        if let Some(mut child) = guard.take() {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

#[tauri::command]
fn get_sandbox_path() -> String {
    sandbox_dir().to_string_lossy().into_owned()
}

#[tauri::command]
fn python_api_base() -> String {
    format!("http://127.0.0.1:{PYTHON_API_PORT}")
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let root = project_root();
    std::fs::create_dir_all(sandbox_dir()).expect("app_sandbox must exist");

    tauri::Builder::default()
        .plugin(tauri_plugin_fs::init())
        .plugin(tauri_plugin_opener::init())
        .manage(PythonSidecar(Mutex::new(None)))
        .invoke_handler(tauri::generate_handler![get_sandbox_path, python_api_base])
        .setup(move |app| {
            let child = spawn_fastapi(&root)?;
            app.state::<PythonSidecar>()
                .0
                .lock()
                .map_err(|e| e.to_string())?
                .replace(child);
            Ok(())
        })
        .on_window_event(|window, event| {
            if let tauri::WindowEvent::Destroyed = event {
                if window.label() == "main" {
                    stop_sidecar(window.state::<PythonSidecar>().inner());
                }
            }
        })
        .build(tauri::generate_context!())
        .expect("error while running genesis-core")
        .run(|app, event| {
            if let tauri::RunEvent::Exit = event {
                stop_sidecar(app.state::<PythonSidecar>().inner());
            }
        });
}
