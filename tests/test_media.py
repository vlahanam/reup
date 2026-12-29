import numpy as np
import pytest
from inpaint import Background
from recognition import align, merge
from render import paint, publish
from subtitles import stamp, subtitles


@pytest.mark.parametrize("effect", ["blur", "pixel", "inpaint"])
def test_effect_respects_hud(effect):
    original = np.random.default_rng(42).integers(0, 256, (128, 160, 3), np.uint8)
    image = original.copy()
    paint(image, [[0.25, 0.25, 0.75, 0.75]], {"hud": [0, 0.5, 1, 1], "effect": effect})
    assert np.array_equal(image[64:], original[64:])
    assert np.array_equal(image[:32], original[:32])
    assert not np.array_equal(image, original)


def test_temporal_recovery_and_cut():
    base = np.full((100, 160, 3), 100, np.uint8)
    base[40:60, 68:73] = 180
    blocked = base.copy()
    blocked[40:60, 60:100] = 255
    bg = Background()
    bg.observe(base, 0, False)
    bg.observe(blocked, 0.05, True)
    paint(blocked, [[0.375, 0.4, 0.625, 0.6]], {"effect": "inpaint"}, bg)
    assert np.array_equal(blocked, base)
    bg.observe(np.zeros_like(base), 0.1, True)
    assert bg.frame is None


def test_speech_does_not_create_blur():
    p = {"visual": [], "options": {}, "spoken": [{"start": 0, "end": 1, "zh": "游戏"}]}
    assert "rect" not in align(p, None)["cues"][0]


def test_coalesce_and_flag():
    rows = []
    for t in [0, 0.2, 0.4]:
        merge(rows, t, "红石", [0, 0.7, 1, 0.85], 0.9, 1)
    assert len(rows) == 1
    result = align(
        {"options": {}, "visual": rows, "spoken": [{"zh": "你好", "start": 0, "end": 0.5}]}, None
    )
    assert result["warning"]
    assert result["cues"][0]["zh"] == "红石"


def test_unicode_no_overwrite(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    subtitles(
        {
            "info": {"width": 640, "height": 360},
            "options": {},
            "cues": [{"start": 0.4, "end": 1.5, "id": 3, "vi": "Đá đỏ {\\pos(1,2)}"}],
        }
    )
    assert "Đá đỏ" in (tmp_path / "vi.srt").read_text(encoding="utf8")
    assert r"{\pos(1,2)}" not in (tmp_path / "vi.ass").read_text(encoding="utf8")
    assert stamp(59.9999, "ass") == "0:01:00.00"
    (tmp_path / "Gốc - VI.mp4").write_bytes(b"keep")
    tmp = tmp_path / "test.mp4"
    tmp.write_bytes(b"output")
    assert publish(tmp, tmp_path, "Gốc", ".mp4").endswith("Gốc - VI (1).mp4")
    assert (tmp_path / "Gốc - VI.mp4").read_bytes() == b"keep"
