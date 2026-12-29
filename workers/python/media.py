import json
import os
import shutil
import subprocess
import sys
import uuid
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
        fps=video["avg_frame_rate"] if video.get("avg_frame_rate") not in (None, "0/0") else "30/1",
        offset=float(audio.get("start_time", origin)) - origin,
    )


def download(url, height, progress):
    quality = f"bv*[height<={height}]+ba/b[height<={height}]"
    args = [
        tool("yt-dlp"),
        "--ignore-config",
        "--socket-timeout",
        "30",
        "--retries",
        "4",
        "--fragment-retries",
        "4",
        "--retry-sleep",
        "exp=1:16",
        "--continue",
        "--encoding",
        "utf-8",
        "--no-playlist",
        "--no-overwrites",
        "--restrict-filenames",
        "--newline",
        "--progress",
        "--progress-template",
        "download:transfer|%(progress._percent_str)s|%(progress.speed)s|%(progress.eta)s",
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
            if line.startswith("transfer|"):
                try:
                    _, percent, speed, eta = line.split("|")
                    progress(
                        float(percent.strip().rstrip("%")) / 110,
                        speed=float(speed) if speed != "NA" else None,
                        eta=float(eta) if eta != "NA" else None,
                    )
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
    result = {"path": path, "info": info, "stamp": [stat.st_size, stat.st_mtime_ns]}
    if folder := p["options"].get("scratch"):
        root = Path(folder)
        if not root.is_absolute() or not root.is_dir():
            raise ValueError("Thư mục tạm không còn khả dụng")
        result["segmentsDir"] = str(root / ("Reup-" + uuid.uuid4().hex))
    return result


def decoded(p, start=0, end=float("inf")):
    """Seek to the preceding keyframe. Fall back on software if NVDEC cannot start."""
    import av
    from av.codec.hwaccel import HWAccel
    from models import nvidia

    gpu = p["options"].get("gpu", True) and nvidia()
    for hw in [True, False] if gpu else [False]:
        emitted = False
        try:
            accel = HWAccel("cuda", allow_software_fallback=True) if hw else None
            with av.open(
                p["path"], options={"protocol_whitelist": "file,pipe"}, hwaccel=accel
            ) as video:
                stream = video.streams.video[0]
                origin = stream.start_time
                if start and origin is not None:
                    video.seek(origin + int(start / stream.time_base), stream=stream)
                for frame in video.decode(video=0):
                    if frame.pts is None:
                        continue
                    if origin is None:
                        origin = frame.pts
                    t = float((frame.pts - origin) * stream.time_base)
                    if t < start - 1e-7:
                        continue
                    if t >= end - 1e-7:
                        return
                    emitted = True
                    p["decoder"] = "NVDEC" if stream.codec_context.is_hwaccel else "CPU"
                    yield t, frame
                return
        except (av.error.FFmpegError, RuntimeError, ValueError, NotImplementedError):
            if emitted or not hw:
                raise


def frames(p, interval=0, start=0):
    due = start
    for t, frame in decoded(p, start):
        if t + 1e-6 < due:
            continue
        due = t + interval
        yield t, frame.to_ndarray(format="bgr24")
