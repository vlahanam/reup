"""Versioned, integrity-checked local models and optional NVIDIA runtime."""

import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MANIFEST = json.loads((ROOT / "models.json").read_text())
CUDA = ROOT / "cuda12"
_dll_dir = None


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024**2):
            h.update(block)
    return h.hexdigest()


def fetch(dest, url, sha, size, progress):
    if dest.is_file() and dest.stat().st_size == size and digest(dest) == sha:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(dest.parent).free < size + 128 * 1024**2:
        raise ValueError("Thiếu dung lượng để tải " + dest.name)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        file = Path(tmp) / "download"
        for attempt in range(3):
            try:
                with urllib.request.urlopen(url, timeout=50) as src, file.open("wb") as f:
                    while block := src.read(1024**2):
                        if f.tell() + len(block) > size:
                            raise ValueError("Sai kích thước " + dest.name)
                        f.write(block)
                        progress(f.tell() / size)
                if file.stat().st_size == size and digest(file) == sha:
                    file.replace(dest)
                    return
            except OSError:
                pass
            time.sleep(2**attempt)
        raise ValueError(f"Không tải hoặc xác minh được {dest.name}. Kiểm tra mạng và thử lại.")


def resolve(name, progress):
    spec = MANIFEST[name]
    folder = "lama" if name == "lama" else "whisper-" + name
    local = ROOT / folder
    if not local.exists():
        local = Path(os.environ.get("REUP_CACHE", Path.home() / ".cache/reup")) / folder
    for filename, (sha, size) in spec["files"].items():
        fetch(local / filename, spec["base"] + filename, sha, size, lambda v: progress(0))
    return local


def nvidia():
    return shutil.which("nvidia-smi") is not None


def enable_cuda():
    global _dll_dir
    if os.name == "nt" and CUDA.is_dir() and _dll_dir is None:
        _dll_dir = os.add_dll_directory(str(CUDA))
        os.environ["PATH"] = str(CUDA) + os.pathsep + os.environ["PATH"]


def ort_cuda(gpu):
    if not gpu or not nvidia():
        return False
    import onnxruntime as ort

    if "CUDAExecutionProvider" not in ort.get_available_providers():
        return False
    enable_cuda()
    if sys.platform == "win32" and CUDA.is_dir():
        ort.preload_dlls(directory=str(CUDA))
    return True


def session(model, gpu):
    import onnxruntime as ort

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 4
    providers = ["CPUExecutionProvider"]
    if ort_cuda(gpu):
        providers.insert(
            0,
            (
                "CUDAExecutionProvider",
                {
                    "gpu_mem_limit": 6 * 1024**3,
                    "arena_extend_strategy": "kSameAsRequested",
                    "cudnn_conv_algo_search": "HEURISTIC",
                },
            ),
        )
    return ort.InferenceSession(str(model), opts, providers=providers)
