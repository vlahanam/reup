"""Temporal reconstruction with scene cuts, local motion and optional LaMa keyframes."""

import cv2
import numpy as np


def motion(previous, current, boundary):
    """Only extrapolate coherent translations supported by visible surroundings."""
    old, new = (cv2.cvtColor(mat, cv2.COLOR_BGR2GRAY) for mat in (previous, current))
    pts = cv2.goodFeaturesToTrack(old, 60, 0.02, 5, mask=boundary)
    if pts is None or len(pts) < 6:
        return None
    dst, ok, err = cv2.calcOpticalFlowPyrLK(old, new, pts, None, winSize=(11, 11), maxLevel=2)
    delta = (dst - pts)[(ok == 1) & (err < 12)]
    if len(delta) < 6:
        return None
    shift = np.median(delta, axis=0)
    if np.median(np.linalg.norm(delta - shift, axis=1)) > 1.2 or np.linalg.norm(shift) > 24:
        return None
    return cv2.warpAffine(
        previous,
        np.float32([[1, 0, shift[0]], [0, 1, shift[1]]]),
        (old.shape[1], old.shape[0]),
        borderMode=cv2.BORDER_REFLECT,
    )


class Lama:
    def __init__(self, gpu, progress):
        from models import resolve, session

        self.net = session(resolve("lama", progress) / "lama_fp32.onnx", gpu)
        self.calls = 0

    def __call__(self, roi, mask):
        self.calls += 1
        image = cv2.resize(roi, (512, 512), interpolation=cv2.INTER_LINEAR)
        hole = cv2.resize(mask, (512, 512), interpolation=cv2.INTER_NEAREST)
        result = self.net.run(
            None,
            {
                "image": image[:, :, ::-1].transpose(2, 0, 1)[None].astype(np.float32) / 255,
                "mask": (hole[None, None] > 0).astype(np.float32),
            },
        )[0][0]
        bgr = np.clip(result.transpose(1, 2, 0)[:, :, ::-1], 0, 255).astype(np.uint8)
        return cv2.resize(bgr, (roi.shape[1], roi.shape[0]), interpolation=cv2.INTER_LINEAR)


class Background:
    def __init__(self, model=None):
        self.frame = None
        self.ts = None
        self.previous = None
        self.model = model
        self.now = 0
        self.history = {}
        self.reused = 0

    def observe(self, mat, ts, active):
        self.now = ts
        thumb = cv2.resize(mat, (64, 36), interpolation=cv2.INTER_AREA)
        if self.previous is not None and cv2.absdiff(thumb, self.previous).mean() > 32:
            self.frame = None
            self.history.clear()
        self.previous = thumb
        if not active:
            self.frame = mat.copy()
            self.ts = ts
        if self.frame is not None and ts - self.ts > 0.75:
            self.frame = None
        self.history = {k: v for k, v in self.history.items() if ts - v[0] < 0.45}

    def fill(self, roi, mask, x, y):
        if not mask.any():
            return
        if mask.all():
            raise ValueError("Không có nền xung quanh vùng phục hồi")
        h, w = mask.shape
        key = (x, y, w, h)
        boundary = cv2.dilate(mask, np.ones((41, 41), np.uint8)) - mask
        candidates = []
        if self.frame is not None:
            candidates.append(self.frame[y : y + h, x : x + w])
        if key in self.history:
            candidates.append(self.history[key][1])
        for candidate in candidates:
            if cv2.countNonZero(boundary) < 100:
                break

            def matches(mat, boundary=boundary, roi=roi):
                return max(cv2.mean(cv2.absdiff(roi, mat), mask=boundary)) < 6

            if not matches(candidate):
                candidate = motion(candidate, roi, boundary)
            if candidate is not None and matches(candidate):
                cv2.copyTo(candidate, mask, roi)
                self.reused += 1
                return
        if self.model is not None:
            cv2.copyTo(self.model(roi, mask), mask, roi)
            if len(self.history) >= 4:
                self.history.pop(next(iter(self.history)))
            self.history[key] = (self.now, roi.copy())
        else:
            roi[:] = cv2.inpaint(roi, mask, 3, cv2.INPAINT_TELEA)
