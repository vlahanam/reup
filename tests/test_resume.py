import subprocess
from pathlib import Path

import av
import numpy as np
import pytest
import render
from media import probe

SOURCE = Path(__file__).parent.resolve() / "fixtures" / "Thử nghiệm.mp4"


def pts(file):
    with av.open(str(file)) as source:
        return np.array([f.time for f in source.decode(video=0)])


def audio(file):
    return subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(file), "-vn", "-c:a", "copy", "-f", "adts", "-"]
    )


def payload(path):
    return dict(
        path=str(path),
        info=probe(path),
        options={"gpu": False},
        tracks=[],
        output=str(Path.cwd()),
        cues=[dict(start=0, end=7, id=1, vi="Phụ đề")],
    )


def test_resume_vfr(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(render, "PART_SECONDS", 2)
    src = tmp_path / "VFR.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(SOURCE),
            "-vf",
            r"select=not(mod(n\,3))+gt(mod(t\,2)\,0.8)",
            "-fps_mode",
            "vfr",
            "-c:a",
            "copy",
            str(src),
        ],
        check=True,
    )
    p = payload(src)

    def interrupt(t):
        if t > 0.59:
            raise InterruptedError

    with pytest.raises(InterruptedError):
        render.export(p, interrupt, False)
    assert not list(tmp_path.glob("* - VI.mp4"))
    assert len(list(tmp_path.glob("part-*.mp4"))) == 2
    Path("part-000001.mp4").write_bytes(b"broken")
    out = render.export(p, lambda v: None, False)
    assert out["resumed"] == 1
    assert not list(tmp_path.glob("part-*"))
    assert audio(src) == audio(out["result"])
    np.testing.assert_allclose(pts(src), pts(out["result"]), atol=0.002)


def test_preview_offset(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    src = tmp_path / "long.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-stream_loop", "2", "-i", str(SOURCE), "-c", "copy", str(src)],
        check=True,
    )
    p = payload(src)
    p["previewStart"] = 8
    out = render.export(p, lambda v: None, True)
    assert out["previewStart"] == 8
    assert abs(probe("preview.mp4")["duration"] - 10) < 0.1
    assert not list(tmp_path.glob("* - VI.mp4"))


def test_scratch_hevc(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    p = payload(SOURCE)
    p["segmentsDir"] = str(tmp_path / "Tạm có dấu")
    p["options"].update(
        codec="hevc",
        format="mkv",
        font="Tahoma",
        panel="Đen",
        color="Vàng",
        outline=3,
        shadow=2,
        position=0.5,
    )
    out = render.export(p, lambda v: None, False)
    assert out["encoder"] == "libx265"
    assert not Path(p["segmentsDir"]).exists()
    ass = Path(out["result"]).with_suffix(".ass").read_text(encoding="utf8")
    assert "Tahoma" in ass and "pos(320,180)" in ass and "3,3,2,5" in ass
    with av.open(out["result"]) as clip:
        assert clip.streams.video[0].codec_context.name == "hevc"
    assert audio(SOURCE) == audio(out["result"])
