import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

import av
import cv2
import numpy as np
from inpaint import Background, Lama
from media import decoded, execute, probe, tool
from models import digest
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
        if mode in ("inpaint", "lama"):
            pad = max(32, min(180, max(u - x, v - y) // 2)) if mode == "lama" else 20
            a, c = max(0, x - pad), max(0, y - pad)
            roi = frame[c : v + pad, a : u + pad]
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


def stream(p, pipe, start, end, progress, background):
    active = []
    windows = sorted(
        [(c["start"], c["end"], c["rect"]) for c in p["cues"] if "rect" in c]
        + [tuple(row) for row in p["tracks"]]
    )
    pos = 0
    time_base = Fraction(1, 1000000)
    info = p["info"]
    with av.open(pipe, "w", format="nut") as mux:
        out = mux.add_stream("rawvideo", rate=Fraction(info.get("fps", "30/1")) or 30)
        out.width, out.height = info["width"], info["height"]
        out.pix_fmt = "bgr24"
        out.time_base = out.codec_context.time_base = time_base
        first = None
        for ts, src in decoded(p, max(0, start - 0.75) if background else start, end):
            while pos < len(windows) and windows[pos][0] <= ts:
                active.append(windows[pos])
                pos += 1
            active = [e for e in active if e[1] > ts]
            mat = src.to_ndarray(format="bgr24")
            if background:
                background.observe(mat, ts, bool(active))
            paint(mat, [e[2] for e in active], p["options"], background)
            if ts < start - 1e-7:
                continue
            if first is None:
                first = ts
            frame = av.VideoFrame.from_ndarray(mat, format="bgr24")
            frame.pts, frame.time_base = round((ts - start) * 1000000), time_base
            for packet in out.encode(frame):
                mux.mux(packet)
            progress(ts)
        for packet in out.encode():
            mux.mux(packet)

    return first


def encode_part(p, path, start, end, progress, encoder, background):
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
        "-vf",
        f"setpts=PTS+{start}/TB,ass=vi.ass,setpts=PTS-STARTPTS",
        "-fps_mode",
        "passthrough",
        "-enc_time_base",
        "1:90000",
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        encoder,
        *quality,
        "-video_track_timescale",
        "90000",
    ]
    with subprocess.Popen([*args, str(path)], stdin=subprocess.PIPE) as proc:
        try:
            first = stream(p, proc.stdin, start, end, progress, background)
        except (BrokenPipeError, av.error.FFmpegError) as exc:
            raise ValueError("Lỗi mã hóa. Kiểm tra codec hoặc dung lượng.") from exc
        finally:
            proc.stdin.close()
        if proc.wait() or first is None:
            raise ValueError("FFmpeg không thể mã hóa đoạn video")
    return first


PART_SECONDS = 120


def encode(p, path, progress, preview, encoder):
    duration = p["info"]["duration"]
    begin = max(0, min(p.get("previewStart", 0), duration - 10)) if preview else 0
    limit = min(duration, begin + 10) if preview else duration
    opts = p["options"]
    model = Lama(opts.get("gpu", True), progress) if opts.get("effect") == "lama" else None
    bg = Background(model) if opts.get("effect") in ("inpaint", "lama") else None
    fingerprint = hashlib.sha256(
        json.dumps(
            [
                3,
                p["path"],
                p.get("stamp"),
                p["info"],
                opts,
                encoder,
                p["tracks"],
                p["cues"],
                PART_SECONDS,
            ],
            sort_keys=True,
            ensure_ascii=False,
        ).encode()
    ).hexdigest()
    folder = Path(".") if preview else Path(p.get("segmentsDir", "."))
    if folder.is_symlink():
        raise ValueError("Thư mục checkpoint không hợp lệ")
    folder.mkdir(exist_ok=True)
    parts = []
    reused = 0
    start = begin

    def report(t):
        progress(0.97 * (t - begin) / (limit - begin))

    while start < limit:
        end = min(limit, start + PART_SECONDS)
        if limit - end < 1:
            end = limit
        if shutil.disk_usage(folder).free < 128 * 1024**2:
            raise ValueError("Ổ lưu checkpoint gần đầy. Giải phóng dung lượng rồi tiếp tục.")
        part = folder / Path("sample.mp4" if preview else f"part-{len(parts):06d}.mp4")
        marker = part.with_suffix(".json")
        first = None
        if not preview and marker.exists() and part.exists():
            try:
                item = json.loads(marker.read_text())
                if item["key"] == fingerprint and item["sha"] == digest(part):
                    first = item["first"]
                    reused += 1
            except (KeyError, ValueError, TypeError):
                pass
        if first is None:
            temp = folder / "encoding.mp4"
            if bg:
                bg = Background(model)
            first = encode_part(p, temp, start, end, report, encoder, bg)
            temp.replace(part)
            if not preview:
                temp = marker.with_suffix(".tmp")
                temp.write_text(json.dumps(dict(key=fingerprint, first=first, sha=digest(part))))
                temp.replace(marker)
        parts.append((part, first))
        report(end)
        start = end

    # Preserve VFR offsets using actual first PTS instead of assumed chunk length.
    concat = folder / "parts.txt"
    concat.write_text(
        "".join(
            f"file {part.name}\nduration {(parts[i + 1][1] if i + 1 < len(parts) else limit) - t:.9f}\n"
            for i, (part, t) in enumerate(parts)
        )
    )
    args = [tool("ffmpeg"), "-v", "error", "-y", "-f", "concat", "-safe", "1", "-i", str(concat)]
    if preview:
        args.extend(["-ss", str(begin)])
    args.extend(
        [
            "-protocol_whitelist",
            "file,pipe",
            "-i",
            p["path"],
            "-map",
            "0:v:0",
            "-map",
            "1:a:0?",
            "-c:v",
            "copy",
            "-c:a",
            "aac" if preview else "copy",
        ]
    )
    if preview:
        args.extend(["-t", str(limit - begin)])
    if path.suffix == ".mp4":
        args.extend(["-movflags", "+faststart"])
    execute([*args, str(path)])
    actual = probe(path)
    info = p["info"]
    if (
        abs(actual["duration"] - (limit - begin)) > 0.5
        or any(actual[k] != info[k] for k in ("width", "height"))
        or (info["audio"] and not actual["audio"])
    ):
        raise ValueError("Kiểm tra đầu ra thất bại")
    return dict(
        previewStart=begin,
        segments=len(parts),
        resumed=reused,
        decoder=p.get("decoder"),
        lamaCalls=model.calls if model else 0,
        fillDevice=model.net.get_providers()[0] if model else None,
    )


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


def export(p, progress, preview, commit=None):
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
        try:
            stats = encode(p, tmp, progress, preview, encoder)
        except ValueError:
            if encoder.startswith("lib"):
                raise
            encoder = select_encoder(False, not preview and opts.get("codec") == "hevc")
            stats = encode(p, tmp, progress, preview, encoder)
        if preview:
            os.replace(tmp, "preview.mp4")
            return {"preview": True, **stats}
        if commit:
            commit()
        result = publish(tmp, directory, Path(p["path"]).stem, suffix)
        # Publication has succeeded. A locked cache file must not fail the job.
        scratch = Path(p.get("segmentsDir", "."))
        for i in range(stats["segments"]):
            for ext in ("mp4", "json"):
                try:
                    (scratch / f"part-{i:06d}.{ext}").unlink(missing_ok=True)
                except OSError:
                    pass
        if "segmentsDir" in p:
            try:
                (scratch / "parts.txt").unlink(missing_ok=True)
                scratch.rmdir()
            except OSError:
                pass
        return {"result": result, "encoder": encoder, **stats}
