import textwrap
from pathlib import Path


def stamp(seconds, style):
    scale = 100 if style == "ass" else 1000
    s, frac = divmod(round(seconds * scale), scale)
    h, m = divmod(s // 60, 60)
    if style == "ass":
        return f"{h}:{m:02}:{s % 60:02}.{frac:02}"
    sep = "," if style == "srt" else "."
    return f"{h:02}:{m:02}:{s % 60:02}{sep}{frac:03}"


def subtitles(p):
    w, h = p["info"]["width"], p["info"]["height"]
    size = max(13, round(h * p["options"].get("size", 0.052)))
    opts = p["options"]
    face = opts.get("font", "Arial")
    if face not in ("Arial", "Segoe UI", "Tahoma"):
        raise ValueError("Phông chữ không hợp lệ")
    color = {"Vàng": "00E5FF", "Xanh ngọc": "B5E365"}.get(opts.get("color"), "FFFFFF")
    outline = min(6, max(0, int(opts.get("outline", max(1, size // 17)))))
    shadow = min(6, max(0, int(opts.get("shadow", 1))))
    panel = {"Đen": "70000000", "Xanh đậm": "70503116"}.get(opts.get("panel"))
    border = 3 if panel else 1
    stroke = panel or "00101010"
    lines = {
        "ass": [
            f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{face},{size},&H00{color},&H00FFFFFF,&H{stroke},&H80000000,-1,0,0,0,100,100,0,0,{border},{outline},{shadow},5,12,12,12,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"""
        ],
        "srt": [],
        "vtt": ["WEBVTT\n"],
    }
    for c in p["cues"]:
        text = " ".join(c["vi"].split())
        a, b = c["start"], c["end"]
        for style in ("srt", "vtt"):
            lines[style].append(f"{c['id']}\n{stamp(a, style)} --> {stamp(b, style)}\n{text}\n")
        x, y, r, d = c.get("rect", [0.25, 0.72, 0.75, 0.84])
        safe = text.replace("{", "(").replace("}", ")").replace(chr(92), "／")
        width = max(10, int(w * 0.82 / (size * 0.57)))
        chunks = textwrap.wrap(safe, width=width)
        font = min(size, max(12, int(size * 2 / max(2, len(chunks)))))
        chunks = textwrap.wrap(safe, width=round(width * size / font))
        content = r"\N".join(chunks)
        margin = min(0.46, len(max(chunks, key=len)) * font * 0.31 / w)
        cx = round(w * min(1 - margin, max(margin, (x + r) / 2)))
        cy = round(h * min(0.9, max(0.1, opts.get("position") or (y + d) / 2)))
        hud = p["options"].get("hud")
        if (
            hud
            and cy + font * len(chunks) * 0.7 >= hud[1] * h
            and cy - font * len(chunks) * 0.7 < hud[3] * h
        ):
            padding = font * len(chunks) * 0.8
            above = round(hud[1] * h - padding)
            below = round(hud[3] * h + padding)
            if above >= padding:
                cy = above
            elif below <= h - padding:
                cy = below
            else:
                raise ValueError("Không đủ chỗ đặt phụ đề ngoài HUD. Giảm cỡ chữ hoặc đổi vùng.")
        tag = rf"{{\pos({cx},{cy})\fs{font}}}"
        lines["ass"].append(
            f"Dialogue: 0,{stamp(a, 'ass')},{stamp(b, 'ass')},Default,,0,0,0,,{tag}{content}"
        )
    for ext, rows in lines.items():
        Path("vi." + ext).write_text("\n".join(rows) + "\n", encoding="utf8")
