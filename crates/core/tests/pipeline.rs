use reup_core::{validate_source, Engine};
use serde_json::{json, Value};
use std::{
    env, fs,
    path::PathBuf,
    time::{SystemTime, UNIX_EPOCH},
};
fn instance() -> Engine {
    let dir = env::temp_dir().join(format!(
        "Reup thử {}",
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .as_nanos()
    ));
    let worker = env::var_os("REUP_WORKER")
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../workers/python/worker.py")
        });
    Engine::open(dir, worker).unwrap()
}
#[test]
fn input_rules() {
    assert!(validate_source("https://www.bilibili.com/video/BV123/").is_ok());
    for url in [
        "https://www.bilibili.com.attacker.invalid/video/1",
        "file:///tmp/example",
        "http://bilibili.com/video/123",
        "https://www.bilibili.com@localhost/video/1",
    ] {
        assert!(validate_source(url).is_err())
    }
}
#[test]
fn persistent_queue() {
    let core = instance();
    let p = json!({"rights":true,"sources":["https://www.bilibili.com/video/BV123/"],"output":core.home,"options":{}});
    let data = json!({"id":1});
    core.call("enqueue", p).unwrap();
    core.call("pause", data.clone()).unwrap();
    let (dir, worker) = (core.home.clone(), core.worker.clone());
    drop(core);
    let core = Engine::open(dir, worker).unwrap();
    assert!(!core.tick().unwrap());
    core.call("resume", data.clone()).unwrap();
    core.call("cancel", data).unwrap();
    assert_eq!(
        core.call("list", Value::Null).unwrap()[0]["status"],
        "cancelled"
    );
    cleanup(core);
}
#[test]
#[ignore = "requires real worker, FFmpeg, models and a video with Chinese subtitles"]
fn full_pipeline() {
    env::remove_var("DEEPSEEK_API_KEY");
    let core = instance();
    let source = env::var("REUP_VIDEO").unwrap();
    let p = json!({"rights":true,"sources":[source],"output":core.home,"options":{"whisper":"tiny","camera":"auto","gpu":env::var_os("REUP_GPU").is_some()}});
    let data = json!({"id":1});
    let check = |expected: &str| {
        let rows = core.call("list", Value::Null).unwrap();
        assert_eq!(rows[0]["status"], expected, "{}", rows[0]);
    };
    core.call("enqueue", p).unwrap();
    core.tick().unwrap();
    check("regions");
    core.call(
        "regions",
        json!({"id":1,"camera":"auto","hud":[0.23,0.9,0.76,0.96]}),
    )
    .unwrap();
    for _ in 0..5 {
        core.tick().unwrap();
    }
    check("failed");
    let d = core.call("detail", data.clone()).unwrap();
    assert!(d["cues"][0]["zh"].as_str().unwrap().contains("红石"));
    core.call("manual", data.clone()).unwrap();
    check("review");
    core.call(
        "draft",
        json!({"id":1,"lines":["Đá đỏ"],"font":"Tahoma","position":0.5}),
    )
    .unwrap();
    let saved = core.call("detail", data.clone()).unwrap();
    assert_eq!(saved["cues"][0]["vi"], "Đá đỏ");
    assert_eq!(saved["options"]["font"], "Tahoma");
    for (stage, expected) in [("preview", "review"), ("render", "done")] {
        core.call(stage, json!({"id":1,"lines":["Mình cần thêm đá đỏ."]}))
            .unwrap();
        core.tick().unwrap();
        check(expected);
    }
    let events = core.call("history", data.clone()).unwrap();
    assert!(events
        .as_array()
        .unwrap()
        .iter()
        .any(|e| e["stage"] == "render" && e["metrics"]["peak"].as_i64().unwrap_or_default() > 0));
    let result = core.call("detail", data).unwrap();
    assert!(!core.job(1).join("part-000000.mp4").exists());
    assert!(
        core.call("models", json!({"model":"tiny"})).unwrap()["bytes"]
            .as_u64()
            .unwrap()
            > 75000000
    );
    assert_eq!(core.call("cleanup", Value::Null).unwrap(), 0);
    let output = PathBuf::from(result["result"].as_str().unwrap());
    for ext in ["mp4", "ass", "srt", "vtt"] {
        assert!(output.with_extension(ext).is_file());
    }
    println!("Verified {} {}", output.display(), result["encoder"]);
    cleanup(core);
}

#[cfg(windows)]
#[test]
fn windows_secret_storage() {
    let core = instance();
    let s = core.call("settings", Value::Null).unwrap();
    let marker = "dpapi-roundtrip-non-secret";
    core.call("save", json!({"prefs":s["prefs"],"key":marker}))
        .unwrap();
    let response = core.call("settings", Value::Null).unwrap();
    assert_eq!(response["configured"], true);
    assert!(!response.to_string().contains(marker));
    assert!(!core.home.join("queue.sqlite").exists());
    cleanup(core);
}

fn cleanup(core: Engine) {
    let dir = core.home.clone();
    drop(core);
    fs::remove_dir_all(dir).unwrap();
}

#[test]
#[ignore = "requires the packaged worker and a local video"]
fn pause_during_ocr() {
    let core = instance();
    let source = env::var("REUP_VIDEO").unwrap();
    let data = json!({"id":1});
    core.call("enqueue",json!({"rights":true,"sources":[source],"output":core.home,"options":{"auto":true,"gpu":false}})).unwrap();
    core.tick().unwrap();
    std::thread::scope(|scope| {
        let job = scope.spawn(|| core.tick());
        for _ in 0..200 {
            let rows = core.call("list", Value::Null).unwrap();
            if rows[0]["status"] == "running" && rows[0]["metrics"].is_object() {
                core.call("pause", data.clone()).unwrap();
                break;
            }
            std::thread::sleep(std::time::Duration::from_millis(50));
        }
        job.join().unwrap().unwrap();
    });
    let rows = core.call("list", Value::Null).unwrap();
    assert_eq!(rows[0]["status"], "paused", "{rows}");
    assert_eq!(rows[0]["stage"], "ocr");
    core.call("resume", data).unwrap();
    core.tick().unwrap();
    assert_eq!(
        core.call("list", Value::Null).unwrap()[0]["stage"],
        "speech"
    );
    cleanup(core);
}
