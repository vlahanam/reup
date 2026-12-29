import difflib
import json
import re
from fractions import Fraction
from pathlib import Path

import numpy as np
from media import execute, frames, tool
from models import enable_cuda, ort_cuda, resolve


def overlaps(a, b):
    return bool(a and b and a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3])


def merge(rows, t, text, rect, confidence, duration, hold=0.2):
    if (
        rows
        and t - rows[-1]["end"] < 0.23
        and difflib.SequenceMatcher(None, text, rows[-1]["zh"]).ratio() >= 0.83
    ):
        row = rows[-1]
        row["end"] = min(t + hold, duration)
        if row["confidence"] < confidence:
            row.update(zh=text, confidence=confidence)
        row["rect"] = [
            f(a, b) for a, b, f in zip(row["rect"], rect, [min, min, max, max], strict=False)
        ]
    else:
        rows.append(
            dict(start=t, end=min(t + hold, duration), zh=text, rect=rect, confidence=confidence)
        )


def ocr(p, progress):
    opts = p["options"]
    if opts.get("ocr") is False:
        return {"visual": []}
    import cv2
    from rapidocr_onnxruntime import RapidOCR

    gpu = ort_cuda(opts.get("gpu", True))
    engine = RapidOCR(
        det_use_cuda=gpu,
        rec_use_cuda=gpu,
        intra_op_num_threads=4,
        inter_op_num_threads=1,
        det_limit_side_len=480,
        use_cls=False,
    )
    manual = opts.get("subtitle")
    roi = manual or [0.03, 0.03, 0.97, 0.98]
    previous = None
    rows = []
    last = -1
    match = None
    duration = p["info"]["duration"]
    rate = Fraction(p["info"].get("fps", "30/1"))
    hold = max(0.2, float(1 / (rate or 30)))
    checkpoint = Path("ocr-v2.json")
    key = [p.get("stamp"), roi, opts.get("hud")]
    resume = 0
    if checkpoint.is_file():
        try:
            old = json.loads(checkpoint.read_text(encoding="utf8"))
            if key == old["key"]:
                rows = old["rows"]
                resume = old["time"]
        except (ValueError, KeyError, TypeError):
            pass
    next_save = resume + 60
    for t, frame in frames(p, 0.19, resume):
        if t >= next_save:
            tmp = checkpoint.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(key=key, time=t, rows=rows)), encoding="utf8")
            tmp.replace(checkpoint)
            next_save = t + 60
        progress(t / duration)
        h, w = frame.shape[:2]
        x, y, r, b = np.rint(np.array(roi) * [w, h, w, h]).astype(int)
        crop = frame[y:b, x:r]
        small = cv2.resize(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), (192, 108))
        if (
            previous is None
            or cv2.absdiff(small, previous).mean(axis=1).max() > 5
            or t - last >= 5
            or (t - last >= 0.6 and not np.array_equal(small, previous))
        ):
            previous = small
            last = t
            result, _ = engine(crop)
            hits = []
            for points, text, score in result or []:
                if score < 0.57 or not re.search("[一-鿿]", text):
                    continue
                a, c = np.min(points, axis=0)
                u, v = np.max(points, axis=0)
                box = [
                    max(0, (x + a) / w - 0.007),
                    max(0, (y + c) / h - 0.01),
                    min(1, (x + u) / w + 0.007),
                    min(1, (y + v) / h + 0.01),
                ]
                if not manual and (
                    abs(box[0] + box[2] - 1) > 0.56 or overlaps(box, opts.get("hud"))
                ):
                    continue
                hits.append((box, text, float(score)))
            match = None
            if hits:
                if not manual:
                    # Choose one centered band and its possible second line.
                    def rank(hit):
                        a, c, u, v = hit[0]
                        return hit[2] + (u - a) - abs(a + u - 1) - 0.4 * abs(c + v - 1.55)

                    anchor = max(hits, key=rank)[0]
                    band = max(0.04, anchor[3] - anchor[1])
                    hits = [q for q in hits if abs(q[0][1] - anchor[1]) < 1.25 * band]
                rect = manual or [
                    float(f(z))
                    for f, z in zip(
                        [min, min, max, max], zip(*(q[0] for q in hits), strict=False), strict=False
                    )
                ]
                match = (" ".join(q[1] for q in hits), rect, min(q[2] for q in hits))
        if match:
            merge(rows, t, *match, duration, hold)
    return {"visual": rows, "ocrDevice": engine.text_det.infer.session.get_providers()[0]}


def speech(p, progress):
    opts = p["options"]
    if not p["info"]["audio"] or opts.get("speech") is False:
        return {"spoken": []}
    if opts.get("gpu", True):
        enable_cuda()
    import ctranslate2

    device = "cuda" if opts.get("gpu", True) and ctranslate2.get_cuda_device_count() > 0 else "cpu"
    try:
        return transcribe(p, progress, device)
    except RuntimeError:
        if device == "cpu":
            raise
        return transcribe(p, progress, "cpu")


def transcribe(p, progress, device):
    from faster_whisper import WhisperModel

    opts = p["options"]
    size = opts.get("whisper", "small")
    if size not in ("tiny", "small", "medium", "large-v3"):
        raise ValueError("Mô hình ASR không hợp lệ")
    local = resolve(size, progress)
    model = WhisperModel(
        str(local),
        device=device,
        compute_type="float16" if device == "cuda" else "int8",
        cpu_threads=4,
    )
    rows = []
    duration = p["info"]["duration"]
    try:
        for start in range(0, int(duration) + 1, 60):
            if start >= duration - 0.02:
                break
            progress(start / duration)
            checkpoint = Path(f"speech-v2-{size}-{start}.json")
            if checkpoint.is_file():
                try:
                    segment = json.loads(checkpoint.read_text(encoding="utf8"))
                    if segment["stamp"] == p["stamp"]:
                        rows.extend(segment["lines"])
                        continue
                except (ValueError, KeyError, TypeError):
                    pass
            count = len(rows)
            origin = max(0, start - 2)
            offset = p["info"].get("offset", 0)
            seek = max(0, origin - offset)
            base = seek + offset
            if base >= start + 62:
                continue
            execute(
                [
                    tool("ffmpeg"),
                    "-v",
                    "error",
                    "-y",
                    "-ss",
                    str(seek),
                    "-protocol_whitelist",
                    "file,pipe",
                    "-i",
                    p["path"],
                    "-t",
                    str(start + 62 - base),
                    "-vn",
                    "-ac",
                    "1",
                    "-ar",
                    "16000",
                    "speech.wav",
                ]
            )
            segments, _ = model.transcribe(
                "speech.wav",
                language="zh",
                vad_filter=True,
                condition_on_previous_text=False,
                beam_size=3,
                word_timestamps=True,
            )
            for s in segments:
                if s.no_speech_prob >= 0.65 or not s.text.strip():
                    continue
                # Each word belongs to exactly one minute by its midpoint.
                words = [
                    w for w in (s.words or []) if start <= base + (w.start + w.end) / 2 < start + 60
                ]
                if s.words and not words:
                    continue
                if not words and not start <= base + (s.start + s.end) / 2 < start + 60:
                    continue
                text = "".join(w.word for w in words).strip() if words else s.text.strip()
                left = max(start, base + (words[0].start if words else s.start))
                right = min(duration, start + 60, base + (words[-1].end if words else s.end))
                if text and right > left:
                    rows.append(dict(start=left, end=right, zh=text))
            draft = checkpoint.with_suffix(".tmp")
            draft.write_text(
                json.dumps({"stamp": p["stamp"], "lines": rows[count:]}), encoding="utf8"
            )
            draft.replace(checkpoint)
    finally:
        Path("speech.wav").unlink(missing_ok=True)
    return {"spoken": rows, "device": device}


def align(p, progress):
    rows = p["visual"]
    flags = p.get("missing_face", False) or (not rows and p["options"].get("ocr", True))
    hud = p["options"].get("hud")
    if any(overlaps(box, hud) for _, _, box in p.get("tracks", [])):
        flags = True
    for cue in rows:
        cue["check"] = cue["confidence"] < 0.8 or overlaps(cue["rect"], hud)
    pos = 0
    extra = []
    for line in p["spoken"]:
        while pos < len(rows) and rows[pos]["end"] <= line["start"]:
            pos += 1
        hits = []
        for j in range(pos, len(rows)):
            if rows[j]["start"] >= line["end"]:
                break
            overlap = min(rows[j]["end"], line["end"]) - max(rows[j]["start"], line["start"])
            if overlap >= 0.2 * min(rows[j]["end"] - rows[j]["start"], line["end"] - line["start"]):
                hits.append(rows[j])
        if not hits:
            extra.append(line)
        else:
            score = difflib.SequenceMatcher(
                None, "".join(c["zh"] for c in hits), line["zh"]
            ).ratio()
            for c in hits:
                c["asr"] = c.get("asr", "") + line["zh"]
                if score < 0.45:
                    c["check"] = True
                elif len(hits) == 1 and c["confidence"] < 0.75:
                    c["zh"] = line["zh"]
    cues = sorted(rows + extra, key=lambda c: c["start"])
    if not cues:
        raise ValueError("Không tìm thấy phụ đề hoặc tiếng nói. Kiểm tra vùng chữ và cấu hình ASR.")
    for i, c in enumerate(cues, 1):
        c["id"] = i
        flags = flags or c.get("check", False)
    return {"cues": cues, "visual": [], "spoken": [], "warning": flags}
