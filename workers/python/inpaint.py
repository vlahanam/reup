"""Bounded-memory temporal fill for short stationary occlusions."""

import cv2
import numpy as np


class Background:
    def __init__(self):
        self.frame = None
        self.ts = None
        self.previous = None

    def observe(self, mat, ts, active):
        # Never reuse pixels from a known occlusion. Cut history on scene changes.
        thumb = cv2.resize(mat, (64, 36), interpolation=cv2.INTER_AREA)
        if self.previous is not None and cv2.absdiff(thumb, self.previous).mean() > 32:
            self.frame = None
        self.previous = thumb
        if not active:
            self.frame = mat
            self.ts = ts
        if self.frame is not None and ts - self.ts > 0.75:
            self.frame = None

    def fill(self, roi, mask, x, y):
        if self.frame is not None:
            h, w = mask.shape
            candidate = self.frame[y : y + h, x : x + w]
            boundary = cv2.dilate(mask, np.ones((11, 11), np.uint8)) - mask
            if (
                cv2.countNonZero(boundary) > 100
                and max(cv2.mean(cv2.absdiff(roi, candidate), mask=boundary)) < 5
            ):
                cv2.copyTo(candidate, mask, roi)
                return
        if mask.all():
            raise ValueError("Không có nền xung quanh vùng phục hồi")
        roi[:] = cv2.inpaint(roi, mask, 3, cv2.INPAINT_TELEA)
