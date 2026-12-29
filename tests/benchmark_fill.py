"""Compare masked reconstruction with a known clean background, before encoding."""

import json
import time

import cv2
import numpy as np
from inpaint import Background, Lama
from metrics import Monitor
from render import paint


def measure(mode):
    meter = Monitor()
    start = time.monotonic()
    model = Lama(True, lambda _: None) if mode == "lama" else None
    bg = Background(model)
    errors = []
    flicker = []
    prior = None
    opts = {"effect": mode, "hud": [0, 0.75, 1, 1]}
    # Known background, no input from the clean frame to the reconstruction.
    texture = np.indices((180, 320))
    field = (texture[0] // 24 + texture[1] // 24) % 2
    clean = np.where(field[:, :, None], [85, 145, 100], [125, 180, 140]).astype(np.uint8)
    clean[135:] = [20, 195, 250]
    for i in range(6):
        src = clean.copy()
        cv2.putText(src, "HUD TEST", (96, 124), cv2.FONT_HERSHEY_SIMPLEX, 0.74, (255, 255, 255), 2)
        bg.observe(src, i / 24, True)
        paint(src, [[0.28, 0.54, 0.72, 0.79]], opts, bg)
        assert np.array_equal(src[135:], clean[135:])
        diff = src[97:135, 90:230].astype(float) - clean[97:135, 90:230]
        errors.append(np.abs(diff).mean())
        if prior is not None:
            flicker.append(np.abs(diff - prior).mean())
        prior = diff
        meter.update = 0
        meter.read()
    return dict(
        mode=mode,
        seconds=round(time.monotonic() - start, 3),
        mae=round(float(np.mean(errors)), 3),
        flicker=round(float(np.mean(flicker)), 3),
        reuse=bg.reused,
        model_calls=model.calls if model else 0,
        peak_mib=meter.peak,
    )


if __name__ == "__main__":
    for mode in ["blur", "inpaint", "lama"]:
        print(json.dumps(measure(mode)), flush=True)
