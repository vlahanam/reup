"""Exercise the real streaming renderer across three hours of pts at low fps."""

import os
import subprocess
import tempfile
import time
from pathlib import Path

from media import probe
from render import export


def exercise():
    src = str(Path("3h.mp4").resolve())
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=320x180:rate=1:duration=10800",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "30",
            src,
        ],
        check=True,
    )
    p = {
        "path": src,
        "options": {"gpu": False, "hud": [0, 0.88, 1, 1]},
        "output": str(Path.cwd()),
        "tracks": [],
        "info": probe(src),
    }
    p["cues"] = [
        dict(
            start=i,
            end=i + 4,
            id=i // 10 + 1,
            rect=[0.3, 0.7, 0.7, 0.78],
            vi="Kiểm tra mốc " + str(i),
        )
        for i in range(0, 10800, 10)
    ]
    start = time.monotonic()
    out = export(p, lambda v: None, False)
    print("elapsed", time.monotonic() - start, "duration", probe(out["result"]))
    print(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "stream=nb_frames,duration,r_frame_rate",
                out["result"],
            ]
        ).decode()
    )
    assert probe(out["result"])["duration"] == 10800


if __name__ == "__main__":
    cwd = Path.cwd()
    with tempfile.TemporaryDirectory() as temp:
        try:
            os.chdir(temp)
            exercise()
        finally:
            os.chdir(cwd)
