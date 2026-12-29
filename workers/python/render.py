import os
import shutil
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

import av
import cv2
import numpy as np
from inpaint import Background
from media import probe, tool
from subtitles import subtitles


def select_encoder(gpu, hevc):
    codec = "hevc" if hevc else "h264"
    if gpu:
        for kind in ("nvenc", "qsv"):
            encoder = f"{codec}_{kind}"
            trial = [
                tool("ffmpeg"),
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=s=320x240",
                "-frames:v",
                "2",
                "-c:v",
                encoder,
                "-f",
                "null",
                "-",
            ]
            if subprocess.run(trial, capture_output=True, timeout=20).returncode == 0:
                return encoder
    return "libx265" if hevc else "libx264"


def pixels(box, w, h):
    return np.rint(np.array(box) * [w, h, w, h]).astype(int)


def paint(frame, boxes, opts, background=None):
    h, w = frame.shape[:2]
    protect = opts.get("hud")
    if protect:
        left, t, r, b = pixels(protect, w, h)
        hud = frame[t:b, left:r].copy()
    for box in boxes:
        x, y, u, v = pixels(box, w, h)
        crop = frame[y:v, x:u]
        if not crop.size:
            continue
        mode = opts.get("effect")
        strength = opts.get("strength", 15)
        if mode == "inpaint":
            # Restrict Telea to a local window. Surrounding pixels seed the fill.
            a, c = max(0, x - 10), max(0, y - 10)
            roi = frame[c : v + 10, a : u + 10]
            mask = np.zeros(roi.shape[:2], np.uint8)
            mask[y - c : v - c, x - a : u - a] = 255
            if protect:
                mask[max(0, t - c) : max(0, b - c), max(0, left - a) : max(0, r - a)] = 0
            (background or Background()).fill(roi, mask, a, c)
        elif mode == "pixel":
            small = cv2.resize(
                crop,
                (max(1, (u - x) // strength), max(1, (v - y) // strength)),
                interpolation=cv2.INTER_AREA,
            )
            crop[:] = cv2.resize(small, (u - x, v - y), interpolation=cv2.INTER_NEAREST)
        else:
            crop[:] = cv2.GaussianBlur(crop, (0, 0), strength * 0.55)
    if protect:
        frame[t:b, left:r] = hud


def stream(p, pipe, limit, progress):
    background = Background() if p["options"].get("effect") == "inpaint" else None
    active = []
    windows = sorted(
        [(c["start"], c["end"], c["rect"]) for c in p["cues"] if "rect" in c]
        + [tuple(row) for row in p["tracks"]]
    )
    pos = 0
    time_base = Fraction(1, 1000000)
    with (
        av.open(p["path"], options={"protocol_whitelist": "file,pipe"}) as source,
        av.open(pipe, "w", format="nut") as mux,
    ):
        original = source.streams.video[0]
        out = mux.add_stream("rawvideo", rate=original.average_rate or 30)
        out.width, out.height = original.width, original.height
        out.pix_fmt = "bgr24"
        out.time_base = time_base
        out.codec_context.time_base = time_base
        origin = None
        for src in source.decode(video=0):
            if src.pts is None:
                continue
            if origin is None:
                origin = src.time
            ts = src.time - origin
            if ts >= limit:
                break
            while pos < len(windows) and windows[pos][0] <= ts:
                active.append(windows[pos])
                pos += 1
            active = [e for e in active if e[1] > ts]
            mat = src.to_ndarray(format="bgr24")
            if background:
                background.observe(mat, ts, bool(active))
            paint(mat, [e[2] for e in active], p["options"], background)
            frame = av.VideoFrame.from_ndarray(mat, format="bgr24")
            frame.pts, frame.time_base = round(ts * 1000000), time_base
            for packet in out.encode(frame):
                mux.mux(packet)
            progress(ts / limit)
        for packet in out.encode():
            mux.mux(packet)


def encode(p, path, progress, preview, encoder):
    info = p["info"]
    limit = min(10.0, info["duration"]) if preview else info["duration"]
    q = str(p["options"].get("quality", 20))
    quality = (
        ["-cq", q, "-b:v", "0"]
        if encoder.endswith("nvenc")
        else ["-global_quality" if encoder.endswith("qsv") else "-crf", q]
    )
    args = [
        tool("ffmpeg"),
        "-y",
        "-v",
        "error",
        "-f",
        "nut",
        "-i",
        "pipe:0",
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        p["path"],
        "-map",
        "0:v:0",
        "-map",
        "1:a:0?",
        "-vf",
        "ass=vi.ass",
        "-fps_mode",
        "passthrough",
        "-enc_time_base",
        "1:90000",
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        encoder,
        *quality,
        "-c:a",
        "aac" if preview else "copy",
    ]
    if preview:
        args.extend(["-t", str(limit)])
    if path.suffix == ".mp4":
        args.extend(["-movflags", "+faststart"])
    with subprocess.Popen([*args, str(path)], stdin=subprocess.PIPE) as proc:
        try:
            stream(p, proc.stdin, limit, progress)
        except (BrokenPipeError, av.error.FFmpegError) as exc:
            raise ValueError("Lỗi mã hóa, thử CPU hoặc MKV để giữ âm thanh.") from exc
        finally:
            proc.stdin.close()
        if proc.wait():
            raise ValueError("FFmpeg không thể xuất. Thử CPU hoặc MKV để giữ âm thanh.")
    actual = probe(path)
    if (
        abs(actual["duration"] - limit) > 0.5
        or any(actual[k] != info[k] for k in ("width", "height"))
        or (info["audio"] and not actual["audio"])
    ):
        raise ValueError("Kiểm tra đầu ra thất bại")


def publish(tmp, directory, stem, suffix):
    for i in range(10000):
        name = f"{stem} - VI" + (f" ({i})" if i else "")
        target = directory / (name + suffix)
        sidecars = [directory / (name + "." + ext) for ext in ["ass", "srt", "vtt"]]
        if target.exists() or any(x.exists() for x in sidecars):
            continue
        created = []
        try:
            for dest in sidecars:
                with dest.open("xb") as f:
                    created.append(dest)
                    f.write(Path("vi" + dest.suffix).read_bytes())
            if os.name == "nt":
                os.rename(tmp, target)
            else:
                os.link(tmp, target)
            return str(target)
        except Exception:
            for path in created:
                path.unlink(missing_ok=True)
            raise
    raise ValueError("Quá nhiều tên trùng")


def export(p, progress, preview):
    subtitles(p)
    opts = p["options"]
    directory = Path.cwd() if preview else Path(p["output"])
    suffix = ".mkv" if not preview and opts.get("format") == "mkv" else ".mp4"
    if (
        suffix == ".mp4"
        and not preview
        and p["info"]["audio"] not in (None, "aac", "mp3", "alac", "ac3", "eac3")
    ):
        raise ValueError("Chọn MKV để giữ codec âm thanh này")
    encoder = select_encoder(opts.get("gpu", True), not preview and opts.get("codec") == "hevc")
    if shutil.disk_usage(directory).free < 64 * 1024**2:
        raise ValueError("Không đủ dung lượng trống")
    with tempfile.TemporaryDirectory(dir=directory, prefix=".reup-") as folder:
        tmp = Path(folder) / ("render" + suffix)
        encode(p, tmp, progress, preview, encoder)
        if preview:
            os.replace(tmp, "preview.mp4")
            return {"preview": True}
        return {"result": publish(tmp, directory, Path(p["path"]).stem, suffix), "encoder": encoder}
