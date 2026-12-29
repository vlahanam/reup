use super::*;
use crate::Engine;
use serde_json::json;
use std::{env, fs, path::PathBuf};

fn worker_path() -> PathBuf {
    env::var_os("REUP_WORKER")
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            Path::new(env!("CARGO_MANIFEST_DIR")).join("../../workers/python/worker.py")
        })
}

#[test]
fn upgrade_is_atomic_once_and_retains_ids() -> Result<()> {
    let dir = tempfile::tempdir()?;
    let home = dir.path().to_owned();
    let old = home.join("queue.sqlite");
    let worker = worker_path();
    let open = || Engine::open(home.clone(), worker.clone());
    let python = worker.with_file_name("python.exe");
    let execute = |code: &str| -> Result<()> {
        let mut cmd = if python.exists() {
            Command::new(&python)
        } else {
            Command::new("python")
        };
        ensure!(
            cmd.arg("-c").arg(code).arg(&old).status()?.success(),
            "Không tạo được tệp kiểm thử"
        );
        Ok(())
    };
    execute(
        r#"
import sqlite3,sys
with sqlite3.connect(sys.argv[1]) as db:
 db.executescript('''
 CREATE TABLE config(single INTEGER PRIMARY KEY,prefs TEXT NOT NULL,token BLOB);
 INSERT INTO config VALUES(1,'{"batch":7}',X'00ABFF');
 CREATE TABLE jobs(id INTEGER PRIMARY KEY,status TEXT,step INTEGER,progress REAL,payload TEXT,error TEXT,created INTEGER);
 INSERT INTO jobs VALUES(23,'running',2,0.25,'{"source":"demo.mp4","stamp":[9000,1798518160686514741]}','',1100);
 CREATE TABLE events(job INTEGER,stage TEXT,status TEXT,at INTEGER);
 INSERT INTO events VALUES(23,'speech','running',1101);
 CREATE TABLE translations(k TEXT PRIMARY KEY,v TEXT NOT NULL);
 INSERT INTO translations VALUES('prior','invalid-json');
 ''')
"#,
    )?;
    assert!(open().is_err());
    execute(
        r#"
import sqlite3,sys
with sqlite3.connect(sys.argv[1]) as db:
 db.execute('''UPDATE translations SET v='{"items":[{"id":1,"vi":"Xin chào"}]}' ''')
"#,
    )?;
    let bytes = fs::read(&old)?;
    {
        let app = open()?;
        assert!(open().is_err());
        let list = app.call("list", Value::Null)?;
        assert_eq!(list[0]["status"], "paused");
        assert_eq!(list[0]["progress"], 0.25);
        assert_eq!(list[0]["id"], 23);
        assert_eq!(
            app.call("detail", json!({"id":23}))?["stamp"][1],
            1798518160686514741_i64
        );
        let mut client = app.db.lock()?;
        let row = client.query_one("SELECT prefs,token FROM config", &[])?;
        assert_eq!(row.get::<_, Value>(0)["batch"], 7);
        assert_eq!(row.get::<_, Vec<u8>>(1), [0, 171, 255]);
        let row = client.query_one("SELECT v FROM translations WHERE k='prior'", &[])?;
        assert_eq!(row.get::<_, Value>(0)["items"][0]["vi"], "Xin chào");
    }
    let app = open()?;
    assert_eq!(
        app.db
            .lock()?
            .query_one("SELECT COUNT(*) FROM events WHERE job=23", &[])?
            .get::<_, i64>(0),
        1
    );
    let ids=app.call("enqueue",json!({"rights":true,"sources":["https://www.bilibili.com/video/BV123/"],"options":{},"output":home}))?;
    assert_eq!(ids, json!([24]));
    assert_eq!(fs::read(old)?, bytes);
    Ok(())
}
