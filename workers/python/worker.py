"""One process per stage. Keep native library output off the protocol stream."""

import contextlib
import json
import os
import sys
import time
from pathlib import Path


def run(stage, p, progress):
    if "stamp" in p:
        stat = Path(p["path"]).stat()
        if p["stamp"] != [stat.st_size, stat.st_mtime_ns]:
            raise ValueError("Nguồn đã thay đổi. Vui lòng tạo tác vụ mới.")
    if stage == "import":
        from media import prepare

        return prepare(p, progress)
    if stage in ("preview", "render"):
        from render import export

        return export(p, progress, stage == "preview")
    if stage == "camera":
        from tracking import camera

        return camera(p, progress)
    from recognition import align, ocr, speech

    return {"ocr": ocr, "speech": speech, "align": align}[stage](p, progress)


def main():
    request = json.loads(sys.stdin.buffer.readline())
    if request["version"] != 1:
        raise ValueError("IPC version")

    def emit(kind, **data):
        raw = json.dumps(dict(version=1, id=request["id"], type=kind, **data))
        print(raw, file=sys.__stdout__, flush=True)

    last = 0

    def progress(value):
        nonlocal last
        if time.monotonic() - last > 0.4:
            last = time.monotonic()
            emit("progress", value=value)

    try:
        with contextlib.redirect_stdout(sys.stderr):
            progress(0)
            changes = run(request["stage"], request["payload"], progress)
            Path("result.tmp").write_text(
                json.dumps(changes, ensure_ascii=False, allow_nan=False), encoding="utf8"
            )
            os.replace("result.tmp", "result.json")
        emit("completed")
    except Exception as exc:
        message = (
            str(exc)
            if isinstance(exc, (ValueError, FileNotFoundError, ModuleNotFoundError))
            else type(exc).__name__
        )
        if "http" in message.lower():
            message = "Lỗi tải dữ liệu hoặc mô hình"
        emit("failed", error=f"{request['stage']} · {message[:250]}")
        if os.getenv("REUP_DEBUG"):
            raise


if __name__ == "__main__":
    main()
