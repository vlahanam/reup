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
    lines = {
        "ass": [
            f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{size},&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,{max(1, size // 17)},1,5,12,12,12,1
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
        cy = round(h * min(0.9, max(0.1, (y + d) / 2)))
        hud = p["options"].get("hud")
        if (
            hud
            and cy + font * len(chunks) * 0.7 >= hud[1] * h
            and cy - font * len(chunks) * 0.7 < hud[3] * h
        ):
            cy = max(font, round(hud[1] * h - font * len(chunks) * 0.8))
        tag = rf"{{\pos({cx},{cy})\fs{font}}}"
        lines["ass"].append(
            f"Dialogue: 0,{stamp(a, 'ass')},{stamp(b, 'ass')},Default,,0,0,0,,{tag}{content}"
        )
    for ext, rows in lines.items():
        Path("vi." + ext).write_text("\n".join(rows) + "\n", encoding="utf8")
