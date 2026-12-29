"""Run with the packaged runtime. No API keys or network calls required."""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def check(name, args):
    try:
        proc = subprocess.run(args, capture_output=True, timeout=90)
        if not proc.returncode:
            print("[PASS]", name, proc.stdout.decode(errors="replace").strip()[:200])
            return
        output = proc.stderr.decode(errors="replace").strip().splitlines()
        print(
            "[FAIL]",
            name,
            (output[-1] if args[0] == sys.executable else output[0])[:200]
            if output
            else proc.returncode,
        )
    except (OSError, subprocess.TimeoutExpired) as ex:
        print("[FAIL]", name, ex)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", type=Path)
    args = parser.parse_args()
    root = Path(sys.executable).parent
    os.environ["REUP_RUNTIME"] = str(root)
    ff = [str(root / "ffmpeg.exe"), "-hide_banner", "-v", "error"]
    if smi := shutil.which("nvidia-smi.exe"):
        check("NVIDIA", [smi, "--query-gpu=name,memory.total,driver_version", "--format=csv"])
    else:
        print("[SKIP] nvidia-smi unavailable")
    check(
        "AI dependencies",
        [
            sys.executable,
            "-c",
            "import cv2,av,onnxruntime,supervision,faster_whisper,rapidocr_onnxruntime",
        ],
    )
    check(
        "Whisper CUDA FP16",
        [
            sys.executable,
            "-c",
            "from faster_whisper import WhisperModel;import numpy as np,os; m=WhisperModel(os.path.join(os.environ['REUP_RUNTIME'],'whisper-tiny'),device='cuda',compute_type='float16');list(m.transcribe(np.zeros(16000,dtype=np.float32), language='zh')[0])",
        ],
    )
    for codec in ["h264_nvenc", "hevc_nvenc", "h264_qsv", "libx264"]:
        check(
            codec,
            [
                *ff,
                "-f",
                "lavfi",
                "-i",
                "color=s=1280x720",
                "-frames:v",
                "5",
                "-c:v",
                codec,
                "-f",
                "null",
                "-",
            ],
        )
    if args.video:
        check(
            "NVDEC",
            [
                *ff,
                "-hwaccel",
                "cuda",
                "-hwaccel_output_format",
                "cuda",
                "-protocol_whitelist",
                "file,pipe",
                "-i",
                str(args.video.resolve(strict=True)),
                "-frames:v",
                "30",
                "-an",
                "-f",
                "null",
                "-",
            ],
        )
    else:
        print("[SKIP] Supply --video to test NVDEC")
