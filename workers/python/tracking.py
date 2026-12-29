import hashlib
import os
import sys
from pathlib import Path

import numpy as np
from media import frames

WEIGHTS = "yolox_tiny.onnx"
DIGEST = "427cc366d34e27ff7a03e2899b5e3671425c262ea2291f88bb942bc1cc70b0f7"


class People:
    def __init__(self, gpu=True):
        import supervision as sv
        from models import session

        default = (
            Path(sys.executable).parent
            if getattr(sys, "frozen", False)
            else Path(__file__).resolve().parents[2] / ".tools/models"
        )
        model = Path(os.getenv("REUP_MODELS", default)) / WEIGHTS
        if not model.exists() or hashlib.sha256(model.read_bytes()).hexdigest() != DIGEST:
            raise ValueError("Cần tải đúng YOLOX Tiny vào thư mục models")
        self.net = session(model, gpu)
        self.tracker = sv.ByteTrack(frame_rate=5, minimum_consecutive_frames=2)
        self.grid = np.array(
            [(x, y, s) for s in [8, 16, 32] for y in range(416 // s) for x in range(416 // s)]
        )

    def detect(self, frame):
        import cv2
        import supervision as sv

        h, w = frame.shape[:2]
        ratio = 416 / max(w, h)
        a, b = int(w * ratio), int(h * ratio)
        mat = np.full((416, 416, 3), 114, np.float32)
        mat[:b, :a] = cv2.resize(frame, (a, b))
        raw = self.net.run(None, {self.net.get_inputs()[0].name: mat.transpose(2, 0, 1)[None]})[0][
            0
        ]
        score = raw[:, 4] * raw[:, 5]
        use = (score > 0.16) & (raw[:, 5:].argmax(1) == 0)
        stride = self.grid[use, 2:3] / ratio
        center = (raw[use, :2] + self.grid[use, :2]) * stride
        half = np.exp(raw[use, 2:4]) * stride / 2
        rect = np.concatenate([center - half, center + half], axis=1).astype(np.float32)
        det = sv.Detections(
            xyxy=rect, confidence=score[use], class_id=np.zeros(len(rect), int)
        ).with_nms(0.45)
        return self.tracker.update_with_detections(det)


def camera(p, progress):
    opts = p["options"]
    mode = opts.get("camera", "off")
    if mode == "manual":
        if not opts.get("face"):
            raise ValueError("Chưa khoanh vùng người dẫn")
        return {"tracks": [[0, p["info"]["duration"], opts["face"]]]}
    if mode != "auto":
        return {"tracks": []}
    people = People(opts.get("gpu", True))
    active = None
    tracks = []
    duration = p["info"]["duration"]
    for t, frame in frames(p, 0.19):
        progress(t / duration)
        h, w = frame.shape[:2]
        hits = people.detect(frame)
        candidates = sorted(
            zip(hits.xyxy, hits.tracker_id, strict=False),
            key=lambda pair: (pair[1] != active, -abs((pair[0][0] + pair[0][2]) / w - 1)),
        )
        for box, track_id in candidates:
            a, b, c, d = box / [w, h, w, h]
            if active != track_id and ((c < 0.72 and a > 0.28) or c - a > 0.52 or d - b > 0.8):
                continue
            if active is not None and active != track_id and tracks[-1][1] > t:
                continue
            same = active == track_id
            active = track_id
            region = np.clip([a - 0.04, b - 0.06, c + 0.04, d + 0.06], 0, 1).tolist()
            begin = max(0, t - 0.42) if not tracks else t
            if tracks and tracks[-1][1] > t:
                tracks[-1][1] = t
                if same:
                    last = tracks[-1][2]
                    for i, value in enumerate(region):
                        # Expand immediately. Ease inward to avoid uncovered edges.
                        bound = min if i < 2 else max
                        region[i] = bound(value, 0.55 * last[i] + 0.45 * value)
            tracks.append([begin, min(duration, t + 0.48), region])
            break
    return {
        "tracks": tracks,
        "cameraDevice": people.net.get_providers()[0],
        "missing_face": not tracks or sum(b - a for a, b, _ in tracks) < duration * 0.8,
    }
