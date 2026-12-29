mod cluster;
use anyhow::{bail, ensure, Context, Result};
use cluster::Cluster;
use postgres::{Client, Config, NoTls, Transaction};
use serde_json::Value;
use std::{
    io::{BufRead, BufReader},
    path::Path,
    process::{Command, Stdio},
    sync::{Mutex, MutexGuard},
};

pub(crate) struct Database {
    client: Mutex<Client>,
    config: Config,
    cluster: Cluster,
}
impl Database {
    pub(crate) fn open(home: &Path, worker: &Path) -> Result<Self> {
        let (cluster, config, mut client) = Cluster::open(home, worker)?;
        let mut tx = client.transaction()?;
        tx.batch_execute(include_str!("schema.sql"))?;
        if tx
            .query_opt("SELECT 1 FROM migrations WHERE name='v01'", &[])?
            .is_none()
        {
            let legacy = home.join("queue.sqlite");
            if legacy.try_exists()? {
                migrate(&mut tx, &legacy, worker)
                    .context("Không nhập được dữ liệu cũ. Tệp queue.sqlite vẫn được giữ nguyên")?;
            }
            tx.execute("INSERT INTO migrations(name) VALUES('v01')", &[])?;
        }
        tx.execute(
            "UPDATE jobs SET status='paused' WHERE status IN ('running','pausing')",
            &[],
        )?;
        tx.commit()?;
        Ok(Self {
            client: Mutex::new(client),
            config,
            cluster,
        })
    }
    pub(crate) fn lock(&self) -> Result<MutexGuard<'_, Client>> {
        let mut c = self
            .client
            .lock()
            .map_err(|_| anyhow::anyhow!("Mất kết nối cơ sở dữ liệu"))?;
        if c.is_closed() {
            *c = self.config.connect(NoTls)?;
        }
        Ok(c)
    }
    pub(crate) fn shutdown(&self) {
        self.cluster.shutdown()
    }
}

fn migrate(tx: &mut Transaction<'_>, path: &Path, worker: &Path) -> Result<()> {
    let embedded = worker.with_file_name("python.exe");
    let mut cmd = if embedded.is_file() {
        Command::new(embedded)
    } else {
        Command::new(std::env::var_os("REUP_PYTHON").unwrap_or_else(|| "python".into()))
    };
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x08000000);
    }
    let mut child = cmd
        .arg(worker.with_file_name("legacy.py"))
        .arg(path)
        .env_remove("DEEPSEEK_API_KEY")
        .stdin(Stdio::null())
        .stderr(Stdio::null())
        .stdout(Stdio::piped())
        .spawn()?;
    let result = (|| -> Result<()> {
        for line in BufReader::new(child.stdout.take().unwrap()).lines() {
            let (kind, row): (String, Value) = serde_json::from_str(&line?)?;
            match kind.as_str() {
                "jobs" => {
                    let (id, state, step, progress, payload, error, created): (
                        i64,
                        String,
                        i32,
                        f64,
                        String,
                        String,
                        i64,
                    ) = serde_json::from_value(row)?;
                    let payload: Value = serde_json::from_str(&payload)?;
                    tx.execute("INSERT INTO jobs(id,status,step,progress,payload,error,created) VALUES($1,$2,$3,$4,$5,$6,$7)",&[&id,&state,&step,&progress,&payload,&error,&created])?;
                }
                "events" => {
                    let (job, stage, status, at): (i64, String, String, i64) =
                        serde_json::from_value(row)?;
                    tx.execute(
                        "INSERT INTO events(job,stage,status,at) VALUES($1,$2,$3,$4)",
                        &[&job, &stage, &status, &at],
                    )?;
                }
                "config" => {
                    let (prefs, token): (String, Option<Vec<u8>>) = serde_json::from_value(row)?;
                    let prefs: Value = serde_json::from_str(&prefs)?;
                    tx.execute("INSERT INTO config VALUES(1,$1,$2)", &[&prefs, &token])?;
                }
                "translations" => {
                    let (key, data): (String, String) = serde_json::from_value(row)?;
                    let value: Value = serde_json::from_str(&data)?;
                    tx.execute("INSERT INTO translations VALUES($1,$2)", &[&key, &value])?;
                }
                _ => bail!("Dữ liệu chuyển đổi không hợp lệ"),
            }
        }
        Ok(())
    })();
    if result.is_err() {
        let _ = child.kill();
    }
    let status = child.wait()?;
    result?;
    ensure!(
        status.success(),
        "Không thể đọc cơ sở dữ liệu phiên bản 0.1"
    );
    tx.query_one("SELECT setval(pg_get_serial_sequence('jobs','id'), coalesce(max(id),1), count(*)>0) FROM jobs",&[])?;
    Ok(())
}

#[cfg(test)]
mod tests;
