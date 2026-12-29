"""Build a self-contained win_amd64 runtime around the Tauri release executable."""

import argparse
import hashlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / ".tools"
WORKER = ROOT / "workers/python"
BASE = "https://huggingface.co/Systran/faster-whisper-tiny/resolve/d90ca5fe260221311c53c58e660288d3deb8d356/"
MODEL = {
    "config.json": "a73a28cdfe1c43ccc7202fa333d1f89c202477271407ae9a7f19afa52039cac8",
    "model.bin": "dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1",
    "tokenizer.json": "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    "vocabulary.txt": "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
}


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def download(path, url, expected):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and digest(path) == expected:
        return path
    tmp = path.with_suffix(".download")
    with urllib.request.urlopen(url, timeout=120) as source, tmp.open("wb") as out:
        shutil.copyfileobj(source, out)
    if digest(tmp) != expected:
        raise ValueError(f"SHA-256 mismatch for {path.name}")
    tmp.replace(path)
    return path


def postgres_runtime(platform):
    hashes = {
        "linux": "10a1954a80519c634b59a9c452c3a4c5ea24c409fa0a65ba28b76f36157edecc",
        "windows": "789d0261833f6c1fc9ea9e0a882ba5ef5d49366144516a44ed6fd7461d08c3f8",
    }
    version = "18.7.0"
    package = f"embedded-postgres-binaries-{platform}-amd64"
    jar = download(
        TOOLS / f"{platform}-pg.jar",
        f"https://repo.maven.apache.org/maven2/io/zonky/test/postgres/{package}/{version}/{package}-{version}.jar",
        hashes[platform],
    )
    dest = TOOLS / f"pg-{platform}-{version}"
    with tempfile.TemporaryDirectory(dir=TOOLS) as temp:
        stage = Path(temp)
        with (
            zipfile.ZipFile(jar) as archive,
            archive.open(f"postgres-{platform}-x86_64.txz") as blob,
            tarfile.open(fileobj=blob, mode="r|xz") as files,
        ):
            files.extractall(stage, filter="data")
        if dest.exists():
            shutil.rmtree(dest)
        stage.rename(dest)
    return dest


def prepare(runtime):
    embed = download(
        TOOLS / "embed.zip",
        "https://www.python.org/ftp/python/3.11.9/python-3.11.9-embed-amd64.zip",
        "009d6bf7e3b2ddca3d784fa09f90fe54336d5b60f0e0f305c37f400bf83cfd3b",
    )
    with zipfile.ZipFile(embed) as archive:
        archive.extractall(runtime)
    (runtime / "python311._pth").write_text(
        "python311.zip\n.\nLib/site-packages\nimport site\n", encoding="ascii"
    )
    ff = download(
        TOOLS / "ff.zip",
        "https://www.gyan.dev/ffmpeg/builds/packages/ffmpeg-9.1-essentials_build.zip",
        "b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd",
    )
    with zipfile.ZipFile(ff) as archive:
        for file in archive.namelist():
            name = Path(file).name
            if name in ("ffmpeg.exe", "ffprobe.exe", "LICENSE"):
                with archive.open(file) as binary, (runtime / name).open("wb") as out:
                    shutil.copyfileobj(binary, out)
    download(
        runtime / "yt-dlp.exe",
        "https://github.com/yt-dlp/yt-dlp/releases/download/2026.12.12/yt-dlp.exe",
        "4ecf269cf8d492df9a1e5c8b52658a2b531bb18cb7739045229707fa3d8c76b6",
    )
    download(
        runtime / "yolox_tiny.onnx",
        "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0/yolox_tiny.onnx",
        "427cc366d34e27ff7a03e2899b5e3671425c262ea2291f88bb942bc1cc70b0f7",
    )
    for name, sha in MODEL.items():
        download(runtime / "whisper-tiny" / name, BASE + name, sha)
    return runtime


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", type=Path, default=ROOT / "target/release/reup.exe")
    parser.add_argument("--postgres-only", choices=["linux", "windows"])
    args = parser.parse_args()
    if args.postgres_only:
        print(postgres_runtime(args.postgres_only) / "bin")
        return
    pg = postgres_runtime("windows")
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    runtime = prepare(TOOLS / "portable/runtime")
    site = runtime / "Lib/site-packages"
    lock = WORKER / "windows.lock"
    marker = TOOLS / "windows.sha256"
    if not site.is_dir() or not marker.exists() or marker.read_text() != digest(lock):
        staging = TOOLS / "win-wheels-staging"
        if staging.exists():
            shutil.rmtree(staging)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--no-compile",
                "--target",
                str(staging),
                "--platform",
                "win_amd64",
                "--python-version",
                "3.11",
                "--no-deps",
                "--only-binary=:all:",
                "-r",
                str(lock),
            ],
            check=True,
        )
        site.parent.mkdir(exist_ok=True)
        if site.exists():
            shutil.rmtree(site)
        staging.rename(site)
        marker.write_text(digest(lock))
    for file in [*WORKER.glob("*.py"), WORKER / "models.json"]:
        shutil.copy2(file, runtime)
    dest = out / "ReupStudio-win64.zip"
    with zipfile.ZipFile(dest.with_suffix(".tmp"), "w", zipfile.ZIP_DEFLATED, compresslevel=3) as z:
        z.write(args.binary, "ReupStudio/ReupStudio.exe")
        z.write(ROOT / "tests/fixtures/Thử nghiệm.mp4", "ReupStudio/sample.mp4")
        loader = args.binary.with_name("WebView2Loader.dll")
        if loader.exists():
            z.write(loader, "ReupStudio/WebView2Loader.dll")
        for file in pg.rglob("*"):
            if file.is_file():
                z.write(file, "ReupStudio/runtime/postgres/" + file.relative_to(pg).as_posix())
        for file in runtime.rglob("*"):
            if file.is_file() and "__pycache__" not in file.parts:
                z.write(file, "ReupStudio/runtime/" + file.relative_to(runtime).as_posix())
        for file in [
            "scripts/check_windows.py",
            "scripts/setup_gpu.py",
            "scripts/cuda.json",
            "scripts/Setup-RTX.cmd",
            "scripts/Check-RTX.cmd",
            "docs/WINDOWS.md",
            "workers/python/windows.lock",
        ]:
            z.write(ROOT / file, "ReupStudio/" + Path(file).name)
    dest.with_suffix(".tmp").replace(dest)
    dest.with_suffix(".sha256").write_text(digest(dest) + "  " + dest.name + "\n")
    print(dest)


if __name__ == "__main__":
    main()
