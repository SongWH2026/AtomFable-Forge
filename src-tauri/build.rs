use std::env;
use std::fs;
use std::path::PathBuf;

fn write_if_changed(path: &PathBuf, content: &str) {
    let unchanged = fs::read_to_string(path)
        .map(|existing| existing == content)
        .unwrap_or(false);
    if !unchanged {
        fs::write(path, content).expect("write sandbox-fs capability");
    }
}

fn main() {
    let manifest_dir = PathBuf::from(env::var("CARGO_MANIFEST_DIR").expect("CARGO_MANIFEST_DIR"));
    let project_root = manifest_dir.parent().expect("project root");
    let sandbox = project_root.join("app_sandbox");
    fs::create_dir_all(&sandbox).expect("failed to create app_sandbox");

    let canonical = fs::canonicalize(&sandbox).unwrap_or(sandbox);
    let sandbox_glob = canonical
        .to_string_lossy()
        .replace('\\', "/")
        .trim_end_matches('/')
        .to_string();

    let capabilities_dir = manifest_dir.join("capabilities");
    fs::create_dir_all(&capabilities_dir).expect("capabilities dir");

    let capability = format!(
        r#"{{
  "$schema": "../gen/schemas/desktop-schema.json",
  "identifier": "sandbox-fs",
  "description": "Filesystem access locked to project app_sandbox only (generated at build time)",
  "windows": ["main"],
  "permissions": [
    {{
      "identifier": "fs:scope",
      "allow": [
        {{ "path": "{sandbox_glob}/**" }},
        {{ "path": "{sandbox_glob}/*" }}
      ]
    }},
    "fs:allow-exists",
    "fs:allow-mkdir",
    "fs:allow-read-dir",
    "fs:allow-read-file",
    "fs:allow-read-text-file",
    "fs:allow-write-file",
    "fs:allow-write-text-file",
    "fs:allow-remove",
    "fs:allow-rename",
    "fs:allow-copy-file",
    "fs:allow-stat",
    "fs:allow-size",
    "fs:allow-truncate"
  ]
}}
"#
    );

    let capability_path = capabilities_dir.join("sandbox-fs.json");
    write_if_changed(&capability_path, &capability);

    println!("cargo:rustc-env=GENESIS_SANDBOX_DIR={sandbox_glob}");
    println!("cargo:rerun-if-changed=../app_sandbox");
    tauri_build::build();
}
