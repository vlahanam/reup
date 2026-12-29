use super::*;
use std::fs;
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
        let cwd = self.job(n);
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
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()
            .context("Không mở được AI Worker")?;
        #[cfg(windows)]
        let _tree = crate::process_tree::Tree::bind(&mut child)?;
        let result = (|| {
            let m = json!({"version":1,"id":n,"stage":stage,"payload":p});
            writeln!(child.stdin.take().unwrap(), "{m}")?;
            for line in BufReader::new(child.stdout.take().unwrap()).lines() {
                let line = line?;
                ensure!(line.len() < 1024 * 1024, "IPC quá lớn");
                let msg: Value = serde_json::from_str(&line).context("Sai giao thức IPC")?;
                ensure!(msg["version"] == 1 && msg["id"] == n, "Sai phiên IPC");
                match text(&msg, "type")? {
                    "progress" => progress(msg["value"].as_f64().unwrap_or_default())?,
                    "completed" => {
                        return Ok(serde_json::from_reader(fs::File::open(
                            cwd.join("result.json"),
                        )?)?)
                    }
                    "failed" => bail!("{}", text(&msg, "error")?),
                    _ => bail!("Thông điệp IPC không hợp lệ"),
                }
            }
            bail!("Worker thoát đột ngột, kiểm tra thư viện và bộ nhớ")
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
