// Each desktop profile owns a loopback-only PostgreSQL 18 server.
// The lock outlives every SQL connection, including during startup and shutdown.
use anyhow::{ensure, Context, Result};
use postgres::{Client, Config, NoTls};
use std::{
    fs::{self, File, OpenOptions},
    io::Write,
    net::{Ipv4Addr, TcpListener},
    path::{Path, PathBuf},
    process::{Command, Stdio},
    sync::atomic::{AtomicBool, Ordering},
    time::Duration,
};

pub(super) struct Cluster {
    dir: PathBuf,
    bin: PathBuf,
    _lock: File,
    active: AtomicBool,
}

fn write_private(path: &Path, bytes: &[u8]) -> Result<()> {
    let mut options = OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    let mut file = options.open(path)?;
    file.write_all(bytes)?;
    file.sync_all()?;
    Ok(())
}

fn credential(bytes: &[u8], encrypt: bool) -> Result<Vec<u8>> {
    #[cfg(windows)]
    {
        crate::secret::protect(bytes, encrypt)
    }
    #[cfg(not(windows))]
    {
        let _ = encrypt;
        Ok(bytes.to_vec())
    }
}

// PostgreSQL's Windows utilities use the system ANSI code page internally.
// Use an existing short name for paths that would otherwise be lossy.
#[cfg(windows)]
fn pg_path(path: PathBuf) -> Result<PathBuf> {
    use std::{
        ffi::OsString,
        os::windows::ffi::{OsStrExt, OsStringExt},
    };
    use windows_sys::Win32::Storage::FileSystem::GetShortPathNameW;
    if path.as_os_str().is_ascii() {
        return Ok(path);
    }
    let input: Vec<u16> = path.as_os_str().encode_wide().chain(Some(0)).collect();
    let mut output = vec![0u16; 32768];
    let n = unsafe { GetShortPathNameW(input.as_ptr(), output.as_mut_ptr(), output.len() as u32) }
        as usize;
    ensure!(
        n > 0 && n < output.len(),
        "Không tìm thấy đường dẫn ngắn cho PostgreSQL"
    );
    Ok(PathBuf::from(OsString::from_wide(&output[..n])))
}

impl Cluster {
    fn command(&self, name: &str) -> Command {
        let mut c = Command::new(
            self.bin
                .join(format!("{name}{}", std::env::consts::EXE_SUFFIX)),
        );
        c.current_dir(&self.dir)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .env_remove("DEEPSEEK_API_KEY")
            .env_remove("PGPASSWORD")
            .env_remove("PGDATA");
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            c.creation_flags(0x08000000);
        }
        c
    }
    fn initialize(&self) -> Result<()> {
        let data = self.dir.join("data");
        if data.exists() {
            ensure!(
                fs::read_to_string(data.join("PG_VERSION"))?.trim() == "18",
                "Cụm dữ liệu không phải PostgreSQL 18"
            );
            return Ok(());
        }
        let mut random = [0u8; 32];
        getrandom::fill(&mut random)
            .map_err(|_| anyhow::anyhow!("Không tạo được mật khẩu PostgreSQL"))?;
        let password: String = random.iter().map(|v| format!("{v:02x}")).collect();
        let temp = self.dir.join("bootstrap.pw");
        if temp.exists() {
            fs::remove_file(&temp)?;
        }
        write_private(&temp, password.as_bytes())?;
        let staging = format!("init-{}", std::process::id());
        let status = self
            .command("initdb")
            .stderr(File::create(self.dir.join("initdb.log"))?)
            .args([
                "-D",
                &staging,
                "-U",
                "reup",
                "--encoding=UTF8",
                "--locale=C",
                "--auth=scram-sha-256",
                "--pwfile=bootstrap.pw",
            ])
            .status();
        fs::remove_file(temp)?;
        ensure!(
            status?.success(),
            "Không thể khởi tạo PostgreSQL 18 trong thư mục dữ liệu ứng dụng. Xem postgres-18/initdb.log"
        );
        let key = self.dir.join("connection.key");
        if key.exists() {
            fs::remove_file(&key)?;
        }
        write_private(&key, &credential(password.as_bytes(), true)?)?;
        fs::rename(self.dir.join(staging), data)?;
        Ok(())
    }
    pub(super) fn open(home: &Path, worker: &Path) -> Result<(Self, Config, Client)> {
        let dir = home.join("postgres-18");
        fs::create_dir_all(&dir)?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            fs::set_permissions(&dir, fs::Permissions::from_mode(0o700))?;
        }
        let lock = File::options()
            .create(true)
            .truncate(false)
            .write(true)
            .open(dir.join("instance.lock"))?;
        lock.try_lock()
            .context("Reup Studio đang mở trong một phiên khác")?;
        let bundled = worker
            .parent()
            .context("Thiếu thư mục runtime")?
            .join("postgres/bin");
        let bin = if bundled.is_dir() {
            bundled
        } else if let Some(path) = std::env::var_os("REUP_PG_BIN") {
            path.into()
        } else {
            let platform = if cfg!(windows) { "windows" } else { "linux" };
            Path::new(env!("CARGO_MANIFEST_DIR"))
                .join(format!("../../.tools/pg-{platform}-18.7.0/bin"))
        };
        ensure!(bin.is_absolute(), "REUP_PG_BIN phải là đường dẫn tuyệt đối");
        #[cfg(windows)]
        let (bin, dir) = (pg_path(bin)?, pg_path(dir)?);
        let cluster = Self {
            dir,
            bin,
            _lock: lock,
            active: AtomicBool::new(false),
        };
        let version = cluster
            .command("postgres")
            .arg("--version")
            .stdout(Stdio::piped())
            .output()
            .context("Thiếu PostgreSQL 18. Kiểm tra runtime/postgres/bin hoặc REUP_PG_BIN")?;
        ensure!(
            version.status.success()
                && String::from_utf8_lossy(&version.stdout)
                    .split_whitespace()
                    .any(|v| v.starts_with("18.")),
            "Cần PostgreSQL 18.x"
        );
        cluster.initialize()?;
        let password = credential(&fs::read(cluster.dir.join("connection.key"))?, false)?;
        let running = cluster
            .command("pg_ctl")
            .args(["status", "-D", "data"])
            .status()?
            .success();
        let port = if running {
            // A crash may leave our own server alive. Authenticate before taking ownership.
            fs::read_to_string(cluster.dir.join("data/postmaster.pid"))?
                .lines()
                .nth(3)
                .context("Không đọc được cổng PostgreSQL")?
                .parse::<u16>()?
        } else {
            let port = TcpListener::bind((Ipv4Addr::LOCALHOST, 0))?
                .local_addr()?
                .port();
            let opts=format!("-h 127.0.0.1 -p {port} -c shared_buffers=32MB -c max_connections=12 -c unix_socket_directories=");
            let ok = cluster
                .command("pg_ctl")
                .args([
                    "start",
                    "-D",
                    "data",
                    "-l",
                    "server.log",
                    "-w",
                    "-t",
                    "45",
                    "-o",
                    &opts,
                ])
                .status()?;
            ensure!(
                ok.success(),
                "Không khởi động được PostgreSQL 18. Xem postgres-18/server.log"
            );
            port
        };
        let mut config = Config::new();
        config
            .host("127.0.0.1")
            .port(port)
            .user("reup")
            .dbname("postgres")
            .password(password)
            .connect_timeout(Duration::from_secs(5));
        let mut db = config
            .connect(NoTls)
            .context("Không thể kết nối đến PostgreSQL 18 của Reup")?;
        cluster.active.store(true, Ordering::Release);
        let v: i32 = db
            .query_one("SELECT current_setting('server_version_num')::int", &[])?
            .get(0);
        ensure!(v / 10000 == 18, "Yêu cầu máy chủ PostgreSQL 18");
        Ok((cluster, config, db))
    }
    pub(super) fn shutdown(&self) {
        if self.active.swap(false, Ordering::AcqRel) {
            let _ = self
                .command("pg_ctl")
                .args(["stop", "-D", "data", "-m", "fast", "-w", "-t", "20"])
                .status();
        }
    }
}
impl Drop for Cluster {
    fn drop(&mut self) {
        self.shutdown()
    }
}
