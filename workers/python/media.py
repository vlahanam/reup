import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def tool(name):
    if os.getenv("REUP_RUNTIME"):
        return str(Path(os.environ["REUP_RUNTIME"]) / (name + ".exe"))
    if getattr(sys, "frozen", False):
        return str(Path(sys.executable).parent / (name + ".exe"))
    return name


def execute(args):
    proc = subprocess.run(args, capture_output=True)
    if proc.returncode:
        raise ValueError(
            f"{Path(args[0]).name} thất bại ({proc.returncode}). Kiểm tra nguồn, codec và dung lượng."
        )
    return proc.stdout


def probe(path):
    info = json.loads(
        execute(
            [
                tool("ffprobe"),
                "-v",
                "error",
                "-protocol_whitelist",
                "file,pipe",
                "-show_format",
                "-show_streams",
                "-of",
                "json",
                str(path),
            ]
        )
    )
    video = next(
        (
            s
            for s in info["streams"]
            if s["codec_type"] == "video" and not s["disposition"]["attached_pic"]
        ),
        None,
    )
    if not video:
        raise ValueError("Không có hình ảnh")
    audio = next((s for s in info["streams"] if s["codec_type"] == "audio"), {})
    if any(s.get("rotation") for s in video.get("side_data_list", [])):
        raise ValueError("Cần chuẩn hóa hướng video trước khi xử lý")
    duration = float(info["format"].get("duration", 0))
    if duration <= 0:
        raise ValueError("Không xác định thời lượng")
    origin = float(video.get("start_time", 0))
    return dict(
        width=video["width"],
        height=video["height"],
        duration=duration,
        audio=audio.get("codec_name"),
        offset=float(audio.get("start_time", origin)) - origin,
    )


def download(url, height, progress):
    quality = f"bv*[height<={height}]+ba/b[height<={height}]"
    args = [
        tool("yt-dlp"),
        "--ignore-config",
        "--encoding",
        "utf-8",
        "--no-playlist",
        "--no-overwrites",
        "--restrict-filenames",
        "--newline",
        "--progress",
        "--progress-template",
        "download:%(progress._percent_str)s",
        "--print",
        "after_move:filepath",
        "--no-simulate",
        "--ffmpeg-location",
        tool("ffmpeg")
        if getattr(sys, "frozen", False) or os.getenv("REUP_RUNTIME")
        else str(Path(shutil.which("ffmpeg")).parent),
        "-f",
        quality,
        "-o",
        "source.%(ext)s",
        "--",
        url,
    ]
    result = None
    with subprocess.Popen(
        args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf8", errors="replace"
    ) as proc:
        for line in proc.stdout:
            line = line.strip()
            if line.endswith("%"):
                try:
                    progress(float(line[:-1]) / 110)
                except ValueError:
                    pass
            elif Path(line).name.startswith("source."):
                result = Path(line).resolve()
        if proc.wait() or result is None or result.parent != Path.cwd() or not result.is_file():
            raise ValueError("Không tải được Bilibili. Kiểm tra quyền truy cập và chất lượng.")
    return str(result)


def prepare(p, progress):
    path = p["source"]
    if path.startswith("https://"):
        path = download(path, int(p["options"].get("height", 1080)), progress)
    info = probe(path)
    execute(
        [
            tool("ffmpeg"),
            "-loglevel",
            "error",
            "-y",
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            path,
            "-frames:v",
            "1",
            "-vf",
            "scale='min(1280,iw)':-2",
            "poster.jpg",
        ]
    )
    stat = Path(path).stat()
    return {"path": path, "info": info, "stamp": [stat.st_size, stat.st_mtime_ns]}


def frames(p, interval=0):
    import av

    with av.open(p["path"], options={"protocol_whitelist": "file,pipe"}) as video:
        origin = None
        due = 0
        for frame in video.decode(video=0):
            if frame.pts is None:
                continue
            if origin is None:
                origin = frame.time
            t = frame.time - origin
            if t + 1e-6 < due:
                continue
            due = t + interval
            yield t, frame.to_ndarray(format="bgr24")
