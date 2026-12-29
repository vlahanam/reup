"""Run with the packaged runtime. No API keys or network calls required."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

results = {}


def check(name, args):
    start = time.monotonic()
    try:
        proc = subprocess.run(args, capture_output=True, timeout=90)
        results[name] = {
            "passed": proc.returncode == 0,
            "seconds": round(time.monotonic() - start, 3),
        }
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
        results[name] = {"passed": False}
        print("[FAIL]", name, ex)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", type=Path)
    args = parser.parse_args()
    root = Path(sys.executable).parent
    os.environ["REUP_RUNTIME"] = str(root)
    os.environ["REUP_MODELS"] = str(root)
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
            "from models import enable_cuda; enable_cuda(); from faster_whisper import WhisperModel;import numpy as np,os; m=WhisperModel(os.path.join(os.environ['REUP_RUNTIME'],'whisper-tiny'),device='cuda',compute_type='float16');list(m.transcribe(np.zeros(16000,dtype=np.float32), language='zh')[0])",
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
        video = str(args.video.resolve(strict=True))
        checks = {
            "PyAV NVDEC": "assert p.get('decoder')=='NVDEC','PyAV fallback to CPU'",
            "YOLOX CUDA + ByteTrack": "from tracking import People; m=People();m.detect(mat);assert m.net.get_providers()[0]=='CUDAExecutionProvider','YOLOX fallback to CPU'",
            "PP-OCR CUDA": "from models import ort_cuda;assert ort_cuda(True),'NVIDIA or CUDA EP unavailable';from rapidocr_onnxruntime import RapidOCR; m=RapidOCR(det_use_cuda=True,rec_use_cuda=True,use_cls=False); m(mat);assert all(s.get_providers()[0]=='CUDAExecutionProvider' for s in [m.text_det.infer.session,m.text_rec.session.session]),'OCR fallback to CPU'",
        }
        for name, command in checks.items():
            check(
                name,
                [
                    sys.executable,
                    "-c",
                    "import sys;from media import frames;p={'options':{},'path':sys.argv[1]};t,mat=next(frames(p));"
                    + command,
                    video,
                ],
            )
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
    report = Path(__file__).with_name("diagnostics.json")
    report.write_text(json.dumps(results, indent=2), encoding="utf8")
    print("Report:", report)
