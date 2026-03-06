use std::fs;
use std::path::PathBuf;
use std::process::Command;

use tauri::Manager;

fn log_path() -> PathBuf {
    // Log into ~/Library/Logs/TellMeChords/
    let home = std::env::var("HOME").unwrap_or_else(|_| ".".to_string());
    let dir = PathBuf::from(home).join("Library/Logs/TellMeChords");
    let _ = fs::create_dir_all(&dir);
    dir
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .setup(|app| {
            let log_dir = log_path();
            let log_file = log_dir.join("start_services.log");
            let err_file = log_dir.join("start_services.err.log");
            let info_file = log_dir.join("resource_info.log");

            // Figure out where resources actually are
            let resource_dir = app.path().resource_dir()?;
            let script = resource_dir.join("resources/start_services.sh");

            // Write debug info so we can see paths even if spawn fails
            let info = format!(
                "resource_dir: {}\nscript: {}\n",
                resource_dir.display(),
                script.display()
            );
            let _ = fs::write(&info_file, info);

            // IMPORTANT: On macOS GUI apps, PATH is often minimal.
            // We force a reasonable PATH so `lsof`, `llama-server`, etc can be found.
            let mut cmd = Command::new("bash");
            cmd.arg(script);
            cmd.env(
                "PATH",
                "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
            );

            // Capture stdout/stderr to files
            let out = std::fs::File::create(&log_file).ok();
            let err = std::fs::File::create(&err_file).ok();
            if let (Some(out), Some(err)) = (out, err) {
                cmd.stdout(out);
                cmd.stderr(err);
            }

            let _ = cmd.spawn();

            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}