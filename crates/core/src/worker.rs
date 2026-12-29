use super::*;
use std::fs;
use std::sync::mpsc::{sync_channel, RecvTimeoutError};
use std::time::{Duration, Instant};
use std::{
    io::{BufRead, BufReader, Write},
    process::{Command, Stdio},
};
impl Engine {
    pub fn process(
        &self,
        n: i64,
        stage: &str,
        p: &Value,
        mut progress: impl FnMut(f64) -> Result<()>,
    ) -> Result<Value> {
        let cwd = if stage == "models" {
            self.home.join("models/check")
        } else {
            self.job(n)
        };
        fs::create_dir_all(&cwd)?;
        let mut command = if self.worker.extension().is_some_and(|e| e == "py") {
            let bundled = self.worker.with_file_name("python.exe");
            let mut c = if bundled.exists() {
                let mut cmd = Command::new(bundled);
                cmd.env("REUP_RUNTIME", self.worker.parent().unwrap())
                    .env("REUP_MODELS", self.worker.parent().unwrap());
                cmd
            } else {
                Command::new(std::env::var_os("REUP_PYTHON").unwrap_or_else(|| "python".into()))
            };
            c.arg(&self.worker);
            c
        } else {
            Command::new(&self.worker)
        };
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            command.creation_flags(0x08000000);
        }
        let mut child = command
            .current_dir(&cwd)
            .env_remove("DEEPSEEK_API_KEY")
            .env("PYTHONUTF8", "1")
            .env("REUP_CACHE", self.home.join("models"))
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()
            .context("Không mở được AI Worker")?;
        #[cfg(windows)]
        let _tree = crate::process_tree::Tree::bind(&mut child)?;
        let result = (|| {
            let m = json!({"version":1,"id":n,"stage":stage,"payload":p});
            let mut input = child.stdin.take().unwrap();
            let output = child.stdout.take().unwrap();
            let (writer, stdin) = sync_channel(1);
            let (send, recv) = sync_channel(4);
            std::thread::spawn(move || {
                if writeln!(input, "{m}").is_err() {
                    return;
                }
                if writer.send(input).is_err() {
                    return;
                }
                for line in BufReader::new(output).lines() {
                    if send.send(line).is_err() {
                        break;
                    }
                }
            });
            let mut last = Instant::now();
            let mut fraction = 0.0;
            loop {
                let line = match recv.recv_timeout(Duration::from_secs(1)) {
                    Ok(msg) => msg?,
                    Err(RecvTimeoutError::Disconnected) => {
                        bail!("Worker thoát đột ngột, kiểm tra thư viện và bộ nhớ")
                    }
                    Err(RecvTimeoutError::Timeout) => {
                        ensure!(
                            last.elapsed() < Duration::from_secs(600),
                            "Worker không phản hồi trong 10 phút"
                        );
                        progress(fraction)?;
                        continue;
                    }
                };
                last = Instant::now();
                ensure!(line.len() < 1024 * 1024, "IPC quá lớn");
                let msg: Value = serde_json::from_str(&line).context("Sai giao thức IPC")?;
                ensure!(msg["version"] == 1 && msg["id"] == n, "Sai phiên IPC");
                match text(&msg, "type")? {
                    "progress" => {
                        fraction = msg["value"].as_f64().unwrap_or_default();
                        progress(fraction)?;
                        if stage != "models" && msg["metrics"].is_object() {
                            self.db.lock()?.execute(
                                "UPDATE jobs SET metrics=$1 WHERE id=$2",
                                &[&msg["metrics"], &n],
                            )?;
                        }
                    }
                    "publishing" if stage == "render" => {
                        progress(0.99)?;
                        writeln!(stdin.recv()?, "publish")?;
                        fraction = 0.99;
                    }
                    "completed" => {
                        return Ok(serde_json::from_reader(fs::File::open(
                            cwd.join("result.json"),
                        )?)?)
                    }
                    "failed" => bail!("{}", text(&msg, "error")?),
                    _ => bail!("Thông điệp IPC không hợp lệ"),
                }
            }
        })();
        if result.is_err() {
            let _ = child.kill();
        }
        let exit = child.wait()?;
        let changes = result?;
        ensure!(exit.success(), "Worker gặp lỗi");
        Ok(changes)
    }
}
