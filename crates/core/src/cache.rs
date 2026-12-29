use crate::Engine;
use std::fs;

// Only worker-generated intermediates. Keep posters, sources and published media.
fn intermediate(name: &str) -> bool {
    if matches!(
        name,
        "sample.mp4"
            | "encoding.mp4"
            | "parts.txt"
            | "speech.wav"
            | "ocr-v2.json"
            | "result.json"
            | "result.tmp"
    ) {
        return true;
    }
    let Some((stem, ext)) = name.rsplit_once('.') else {
        return false;
    };
    if let Some(index) = stem.strip_prefix("part-") {
        return matches!(ext, "json" | "mp4" | "tmp")
            && index.len() == 6
            && index.bytes().all(|c| c.is_ascii_digit());
    }
    if let Some(segment) = stem.strip_prefix("speech-") {
        if let Some((model, start)) = segment.rsplit_once('-') {
            return matches!(ext, "json" | "tmp")
                && matches!(
                    model.strip_prefix("v2-").unwrap_or(model),
                    "tiny" | "small" | "medium" | "large-v3"
                )
                && start.parse::<u64>().is_ok();
        }
    }
    false
}

impl Engine {
    pub(crate) fn clear_segments(&self, id: i64) -> u64 {
        let dir = self.job(id);
        if dir.is_symlink() || dir.parent().is_some_and(|p| p.is_symlink()) {
            return 0;
        }
        let mut freed = 0;
        if let Ok(files) = fs::read_dir(dir) {
            for f in files.flatten() {
                if intermediate(&f.file_name().to_string_lossy())
                    && f.file_type().is_ok_and(|t| t.is_file())
                {
                    if let Ok(info) = f.metadata() {
                        if fs::remove_file(f.path()).is_ok() {
                            freed += info.len();
                        }
                    }
                }
            }
        }
        freed
    }
}

#[test]
fn restrict_cleanup() {
    for file in [
        "source.mp4",
        "part-test.mp4",
        "preview.mp4",
        "speech-talk-5.json",
        "vi.ass",
        "poster.jpg",
    ] {
        assert!(!intermediate(file));
    }
    assert!(intermediate("speech-v2-large-v3-60.json"));
    assert!(intermediate("part-000102.mp4"));
}
