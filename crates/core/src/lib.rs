mod cache;
#[cfg(windows)]
mod process_tree;
mod secret;
mod storage;
pub mod translate;
mod worker;
use anyhow::{bail, ensure, Context, Result};
use postgres::Client;
use serde_json::{json, Value};
use std::path::{Path, PathBuf};
use storage::Database;
use translate::{translate, DeepSeek, Settings};

pub struct Engine {
    pub home: PathBuf,
    pub worker: PathBuf,
    db: Database,
    model_check: std::sync::Mutex<()>,
}
const STEPS: [&str; 8] = [
    "import",
    "ocr",
    "speech",
    "camera",
    "align",
    "translate",
    "preview",
    "render",
];
fn id(v: &Value) -> Result<i64> {
    v["id"].as_i64().context("Thiếu ID tác vụ")
}
fn text<'a>(v: &'a Value, key: &str) -> Result<&'a str> {
    v[key].as_str().context("Thiếu dữ liệu")
}
fn settings(db: &mut Client) -> Result<Settings> {
    Ok(db
        .query_opt("SELECT prefs FROM config WHERE single=1", &[])?
        .map(|row| serde_json::from_value(row.get(0)))
        .transpose()?
        .unwrap_or_default())
}
fn stored_key(db: &mut Client) -> Result<Option<Vec<u8>>> {
    Ok(db
        .query_opt("SELECT token FROM config WHERE single=1", &[])?
        .and_then(|row| row.get(0)))
}
fn api_key(db: &mut Client, cfg: &Settings) -> Result<String> {
    let token = stored_key(db)?;
    if let Some(t) = token {
        return Ok(String::from_utf8(secret::protect(&t, false)?)?);
    }
    if cfg.endpoint()?.host_str() == Some("api.deepseek.com") {
        return Ok(std::env::var("DEEPSEEK_API_KEY").unwrap_or_default());
    }
    Ok(String::new())
}
pub fn validate_source(source: &str) -> Result<()> {
    if source.starts_with("https://") {
        let url = reqwest::Url::parse(source)?;
        ensure!(
            matches!(
                url.host_str(),
                Some("www.bilibili.com" | "bilibili.com" | "m.bilibili.com")
            ) && url.path().starts_with("/video/")
                && url.port().is_none()
                && url.username().is_empty()
                && url.password().is_none(),
            "Chỉ hỗ trợ URL video Bilibili đầy đủ"
        );
    } else {
        let path = Path::new(source);
        ensure!(
            path.is_absolute()
                && path.is_file()
                && matches!(
                    path.extension()
                        .and_then(|x| x.to_str())
                        .unwrap_or("")
                        .to_lowercase()
                        .as_str(),
                    "mp4" | "mkv" | "mov" | "webm" | "avi" | "m4v"
                ),
            "Tệp video không hợp lệ"
        );
    }
    Ok(())
}
fn validate_box(rect: &Value) -> Result<()> {
    let coords = rect.as_array().context("Cần chọn vùng")?;
    ensure!(
        coords.len() == 4
            && coords
                .iter()
                .all(|v| v.as_f64().is_some_and(|x| (0.0..=1.0).contains(&x))),
        "Vùng không hợp lệ"
    );
    for k in 0..2 {
        ensure!(
            coords[k + 2].as_f64().unwrap() - coords[k].as_f64().unwrap() >= 0.005,
            "Vùng quá nhỏ"
        );
    }
    Ok(())
}

fn validate_options(opts: &Value) -> Result<()> {
    ensure!(opts.is_object(), "Thiếu cấu hình");
    for key in ["face", "hud", "subtitle"] {
        if !opts[key].is_null() {
            validate_box(&opts[key])?;
        }
    }
    for (key, min, max) in [
        ("size", 0.03, 0.08),
        ("position", 0.05, 0.95),
        ("quality", 15., 32.),
        ("strength", 4., 32.),
    ] {
        if !opts[key].is_null() {
            ensure!(
                opts[key].as_f64().is_some_and(|x| (min..=max).contains(&x)),
                "Kiểm tra {key}"
            );
        }
    }
    Ok(())
}

impl Engine {
    pub fn open(home: PathBuf, worker: PathBuf) -> Result<Self> {
        // Tauri can return verbatim Windows paths. PostgreSQL invokes sibling
        // binaries via cmd.exe, which cannot resolve //?/C:/... paths.
        #[cfg(windows)]
        let (home, worker) = (
            dunce::simplified(&home).to_path_buf(),
            dunce::simplified(&worker).to_path_buf(),
        );
        let db = Database::open(&home, &worker)?;
        Ok(Self {
            home,
            worker,
            db,
            model_check: Default::default(),
        })
    }
    pub fn shutdown(&self) {
        self.db.shutdown()
    }
    pub fn job(&self, n: i64) -> PathBuf {
        self.home.join("jobs").join(n.to_string())
    }
    pub fn call(&self, action: &str, data: Value) -> Result<Value> {
        let mut db = self.db.lock()?;
        match action {
            "models" => {
                drop(db);
                let _guard = self
                    .model_check
                    .try_lock()
                    .map_err(|_| anyhow::anyhow!("Đang xác minh mô hình"))?;
                return self.process(0, "models", &json!({"model":data["model"]}), |_| Ok(()));
            }
            "cleanup" => {
                let rows = db.query(
                    "SELECT id FROM jobs WHERE status IN ('done','cancelled')",
                    &[],
                )?;
                drop(db);
                let bytes: u64 = rows
                    .into_iter()
                    .map(|r| self.clear_segments(r.get(0)))
                    .sum();
                return Ok(json!(bytes));
            }
            "settings" => {
                let s = settings(&mut db)?;
                return Ok(json!({"prefs":s,"configured":!api_key(&mut db,&s)?.is_empty()}));
            }
            "save" => {
                let cfg: Settings = serde_json::from_value(data["prefs"].clone())?;
                cfg.endpoint()?;
                let key = data["key"].as_str().unwrap_or("").trim();
                let token = if !key.is_empty() {
                    Some(secret::protect(key.as_bytes(), true)?)
                } else if data["clear"] != true && settings(&mut db)?.base == cfg.base {
                    stored_key(&mut db)?
                } else {
                    None
                };
                db.execute(
                    "INSERT INTO config(single,prefs,token) VALUES(1,$1,$2)
                    ON CONFLICT(single) DO UPDATE SET prefs=excluded.prefs,token=excluded.token",
                    &[&serde_json::to_value(&cfg)?, &token],
                )?;
            }
            "test" => {
                let cfg = settings(&mut db)?;
                let mut cues = [json!({"id":1,"zh":"我们需要更多的红石。","start":0,"end":2})];
                let provider = DeepSeek(api_key(&mut db, &cfg)?);
                drop(db);
                translate(None, &provider, &cfg, &mut cues, |_| Ok(()))?;
                return Ok(cues[0]["vi"].clone());
            }
            "history" => {
                let rows=db.query("SELECT stage,status,at,elapsed_ms,metrics FROM events WHERE job=$1 ORDER BY at DESC,ctid DESC LIMIT 100",&[&id(&data)?])?;
                return Ok(Value::Array(rows.iter().map(|r| json!({
                    "stage":r.get::<_,String>(0),"status":r.get::<_,String>(1),"at":r.get::<_,i64>(2),"ms":r.get::<_,Option<i64>>(3),"metrics":r.get::<_,Option<Value>>(4)
                })).collect()));
            }
            "list" => {
                let mut jobs = Vec::new();
                for r in db.query("SELECT id,status,step,progress,payload->>'source',error,created,payload->>'result',metrics,extract(epoch from (clock_timestamp()-started))::float8,payload->>'encoder',payload->>'device',payload->>'decoder',payload->>'ocrDevice',payload->>'cameraDevice'
                    FROM jobs ORDER BY id DESC",&[])?{
                    jobs.push(json!({
                        "id":r.get::<_,i64>(0),
                        "status":r.get::<_,String>(1),
                        "stage":STEPS[r.get::<_,i32>(2) as usize],
                        "progress":r.get::<_,f64>(3),
                        "source":r.get::<_,String>(4),
                        "output":r.get::<_,Option<String>>(7),
                        "error":r.get::<_,String>(5),
                        "created":r.get::<_,i64>(6),
                        "metrics":r.get::<_,Option<Value>>(8),
                        "elapsed":r.get::<_,Option<f64>>(9),
                        "encoder":r.get::<_,Option<String>>(10),
                        "asr":r.get::<_,Option<String>>(11),
                        "decoder":r.get::<_,Option<String>>(12),
                        "ocr":r.get::<_,Option<String>>(13),
                        "camera":r.get::<_,Option<String>>(14)
                    }));
                }
                return Ok(json!(jobs));
            }
            "detail" => {
                return Ok(db
                    .query_one("SELECT payload FROM jobs WHERE id=$1", &[&id(&data)?])?
                    .get(0))
            }
            "enqueue" => {
                let sources = data["sources"].as_array().context("Chưa có video")?;
                ensure!(
                    data["rights"] == true && !sources.is_empty() && sources.len() <= 100,
                    "Xác nhận quyền sử dụng và chọn 1–100 video"
                );
                validate_options(&data["options"])?;
                let output = Path::new(text(&data, "output")?);
                ensure!(
                    output.is_absolute() && output.is_dir(),
                    "Chọn thư mục đầu ra hợp lệ"
                );
                let mut tx = db.transaction()?;
                let mut ids = vec![];
                for v in sources {
                    let source = v.as_str().context("Nguồn không hợp lệ")?.trim();
                    validate_source(source)?;
                    let p = json!({"source":source,"output":output,"options":data["options"]});
                    let row=tx.query_one("INSERT INTO jobs(status,step,progress,payload) VALUES('queued',0,0,$1) RETURNING id",&[&p])?;
                    ids.push(row.get::<_, i64>(0));
                }
                tx.commit()?;
                return Ok(json!(ids));
            }
            "pause" | "cancel" | "resume" => {
                let sql=match action{
 "pause"=>"UPDATE jobs SET status=CASE status WHEN 'running' THEN 'pausing' ELSE 'paused' END WHERE id=$1 AND status IN ('queued','running') AND NOT(status='running' AND step=7 AND progress>=0.99)",
 "cancel"=>"UPDATE jobs SET status='cancelled' WHERE id=$1 AND status NOT IN ('done','cancelled') AND NOT(status='running' AND step=7 AND progress>=0.99)",
 _=>"UPDATE jobs SET status='queued',error='' WHERE id=$1 AND status IN ('failed','paused')"
 };
                ensure!(
                    db.execute(sql, &[&id(&data)?])? == 1,
                    "Trạng thái tác vụ đã thay đổi"
                );
            }
            "reselect" => {
                ensure!(db.execute("UPDATE jobs SET status='regions',error='',step=1,payload=jsonb_set(payload,'{options,auto}','false'::jsonb) WHERE id=$1 AND status='failed' AND step BETWEEN 1 AND 4",&[&id(&data)?])?==1,"Không thể chọn lại vùng");
            }
            "edit" => {
                ensure!(db.execute("UPDATE jobs SET status='review',error='' WHERE id=$1 AND step>=6 AND status='failed'",&[&id(&data)?])?==1,"Không thể sửa tác vụ");
            }
            "manual" => {
                ensure!(db.execute("UPDATE jobs SET status='review',error='' WHERE id=$1 AND step=5 AND status='failed'",&[&id(&data)?])?==1,"Chưa có phụ đề");
            }
            "regions" | "preview" | "render" | "draft" => {
                let n = id(&data)?;
                let mut tx = db.transaction()?;
                let row = tx.query_one(
                    "SELECT status,payload FROM jobs WHERE id=$1 FOR UPDATE",
                    &[&n],
                )?;
                let state: &str = row.get(0);
                let mut p: Value = row.get(1);
                let step = if action == "regions" {
                    ensure!(state == "regions", "Không ở bước chọn vùng");
                    for key in ["subtitle", "face", "hud", "camera"] {
                        p["options"][key] = data[key].clone();
                    }
                    if p["options"]["camera"] == "manual" {
                        ensure!(p["options"]["face"].is_array(), "Cần khoanh vùng người dẫn");
                    }
                    1
                } else {
                    ensure!(state == "review", "Chưa sẵn sàng để duyệt");
                    let lines = data["lines"].as_array().context("Thiếu phụ đề")?;
                    let cues = p["cues"].as_array_mut().context("Thiếu dữ liệu")?;
                    ensure!(lines.len() == cues.len(), "Sai số câu");
                    for (line, cue) in lines.iter().zip(cues) {
                        let v = line.as_str().unwrap_or("").trim();
                        ensure!(
                            (action == "draft" || !v.is_empty()) && v.len() < 2048,
                            "Câu trống hoặc quá dài"
                        );
                        cue["vi"] = json!(v);
                    }
                    if let Some(rect) = data["face"].as_array() {
                        validate_box(&data["face"])?;
                        p["tracks"] = json!([[0, p["info"]["duration"], rect]]);
                    }
                    for key in [
                        "size", "font", "position", "color", "effect", "format", "codec", "gpu",
                        "outline", "panel", "shadow",
                    ] {
                        if let Some(value) = data.get(key) {
                            p["options"][key] = value.clone();
                        }
                    }
                    if action == "preview" {
                        p["previewStart"] = json!(data["start"].as_f64().unwrap_or_default());
                    }
                    validate_options(&p["options"])?;
                    if action == "draft" {
                        tx.execute("UPDATE jobs SET payload=$1 WHERE id=$2", &[&p, &n])?;
                        tx.commit()?;
                        return Ok(Value::Null);
                    }
                    if action == "render" {
                        7
                    } else {
                        6
                    }
                };
                validate_options(&p["options"])?;
                tx.execute("UPDATE jobs SET status='queued',payload=$1,step=$2,progress=0,error='' WHERE id=$3",&[&p,&step,&n])?;
                tx.commit()?;
            }
            _ => bail!("Lệnh không hỗ trợ"),
        }
        Ok(Value::Null)
    }
    pub fn tick(&self) -> Result<bool> {
        let Some(row) = self.db.lock()?.query_opt(
            "UPDATE jobs SET status='running',progress=0,started=clock_timestamp(),metrics=NULL WHERE id=(
                SELECT id FROM jobs WHERE status='queued' ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED
            ) RETURNING id,step,payload",
            &[],
        )?
        else {
            return Ok(false);
        };
        let n: i64 = row.get(0);
        let step = row.get::<_, i32>(1);
        let mut p: Value = row.get(2);
        let stage = STEPS[step as usize];
        self.db.lock()?.execute(
            "INSERT INTO events(job,stage,status) VALUES($1,$2,'running')",
            &[&n, &stage],
        )?;
        let start = std::time::Instant::now();
        let progress = |v: f64| -> Result<()> {
            ensure!(
                self.db.lock()?.execute(
                    "UPDATE jobs SET progress=$1 WHERE id=$2 AND status='running'",
                    &[&v.clamp(0., 1.), &n]
                )? == 1,
                "Đã hủy"
            );
            Ok(())
        };
        let run = || -> Result<Value> {
            if stage == "translate" {
                let mut db = self.db.lock()?;
                let cfg = settings(&mut db)?;
                let provider = DeepSeek(api_key(&mut db, &cfg)?);
                drop(db);
                let mut cues = p["cues"].clone();
                translate(
                    Some(&self.db),
                    &provider,
                    &cfg,
                    cues.as_array_mut().context("Thiếu phụ đề")?,
                    progress,
                )?;
                return Ok(json!({"cues":cues}));
            }
            match self.process(n, stage, &p, progress) {
                Err(e)
                    if matches!(stage, "ocr" | "camera" | "speech")
                        && p["options"]["gpu"] != false
                        && e.to_string().starts_with("Worker thoát đột ngột") =>
                {
                    progress(0.)?;
                    self.db.lock()?.execute(
                        "INSERT INTO events(job,stage,status) VALUES($1,$2,'retry_cpu')",
                        &[&n, &stage],
                    )?;
                    let mut retry = p.clone();
                    retry["options"]["gpu"] = json!(false);
                    self.process(n, stage, &retry, progress)
                }
                result => result,
            }
        };
        match run() {
            Ok(changes) => {
                p.as_object_mut().unwrap().extend(
                    changes
                        .as_object()
                        .context("Worker trả sai định dạng")?
                        .clone(),
                );
                let mut next = (step + 1).min(7);
                let status = match stage {
                    "import" if p["options"]["auto"] != true => "regions",
                    "translate" if p["options"]["auto"] == true && p["warning"] != true => {
                        next = 7;
                        "queued"
                    }
                    "translate" | "preview" => "review",
                    "render" => "done",
                    _ => "queued",
                };
                self.db.lock()?.execute(
                    "UPDATE jobs SET payload=$1,
                    status=CASE WHEN status='pausing' AND $2::text='queued' THEN 'paused' ELSE $2 END,
                    step=$3,progress=$4 WHERE id=$5 AND status IN ('running','pausing')",
                    &[&p,&status,&next,&if status=="done"{1.0_f64}else{0.0},&n])?;
            }
            Err(e) => {
                self.db.lock()?.execute(
                    "UPDATE jobs SET status=CASE WHEN status='pausing' THEN 'paused' ELSE 'failed' END,error=CASE WHEN status='pausing' THEN '' ELSE $1 END WHERE id=$2 AND status!='cancelled'",
                    &[&e.to_string(), &n],
                )?;
            }
        }
        self.db.lock()?.execute(
            "INSERT INTO events(job,stage,status,elapsed_ms,metrics) SELECT id,$1,status,$3,metrics FROM jobs WHERE id=$2",
            &[&stage, &n,&(start.elapsed().as_millis() as i64)],
        )?;
        if stage == "render"
            && self
                .db
                .lock()?
                .query_opt("SELECT id FROM jobs WHERE id=$1 AND status='done'", &[&n])?
                .is_some()
        {
            self.clear_segments(n);
        }
        eprintln!("job={n} stage={stage} finished");
        Ok(true)
    }
}
