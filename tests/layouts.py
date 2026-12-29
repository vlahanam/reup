"""Read the bundled Chinese text at three vertical positions using real OCR."""

import os
import subprocess
import tempfile
from pathlib import Path

from media import probe
from recognition import ocr

source = Path(__file__).parent.resolve() / "fixtures" / "Thử nghiệm.mp4"
for y in (10, 146, 252):
    with tempfile.TemporaryDirectory() as folder:
        original = Path.cwd()
        try:
            os.chdir(folder)
            dest = str(Path("position.mp4").resolve())
            subprocess.run(
                [
                    "ffmpeg",
                    "-loglevel",
                    "error",
                    "-i",
                    str(source),
                    "-t",
                    "1.5",
                    "-an",
                    "-vf",
                    f"crop=640:72:0:226,pad=640:360:0:{y}",
                    dest,
                ],
                check=True,
            )
            result = ocr(
                {"path": dest, "info": probe(dest), "options": {"gpu": False}}, lambda _: None
            )
            print(y, result)
            assert result["visual"][0]["zh"] == "我们需要更多的红石"
        finally:
            os.chdir(original)
