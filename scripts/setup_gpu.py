"""Install application-local CUDA libraries only. Does not change Windows PATH."""

import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from models import CUDA, fetch


def install():
    items = json.loads(Path(__file__).with_name("cuda.json").read_text())
    if CUDA.exists():
        print("CUDA 12 already installed in runtime.")
        return
    if shutil.disk_usage(CUDA.parent).free < 6 * 1024**3:
        raise ValueError("At least 6 GiB free space required")
    with tempfile.TemporaryDirectory(dir=CUDA.parent) as tmp:
        stage = Path(tmp) / "libs"
        stage.mkdir()
        for name, (url, sha, size) in items.items():
            print(name, flush=True)
            wheel = Path(tmp) / name
            fetch(wheel, url, sha, size, lambda v: print(f"\r{v:.0%}", end="", flush=True))
            print()
            with zipfile.ZipFile(wheel) as archive:
                for entry in archive.namelist():
                    file = Path(entry).name
                    if file.lower().startswith("license"):
                        file = name + ".LICENSE"
                    elif not file.lower().endswith(".dll"):
                        continue
                    with archive.open(entry) as source, (stage / file).open("wb") as dest:
                        shutil.copyfileobj(source, dest)
            wheel.unlink()
        for file in ["cudnn64_9.dll", "cublas64_12.dll", "cudart64_12.dll", "cufft64_11.dll"]:
            if not (stage / file).is_file():
                raise ValueError("Missing " + file)
        stage.rename(CUDA)
    print("Installed. Run Check-RTX.cmd to test.")


if __name__ == "__main__":
    install()
