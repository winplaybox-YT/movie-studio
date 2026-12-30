"""Create captions and an upload-ready, high-contrast thumbnail."""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageStat


def _font(models: Path, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [models / "title.ttf", Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")]
    for path in candidates:
        if path.is_file():
            try:
                return ImageFont.truetype(str(path), size)
            except OSError:
                pass
    return ImageFont.load_default()


def _timestamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    secs, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{milliseconds:03}"


def captions_from_timeline(work: Path) -> Path:
    plan = json.loads((work / "timeline.json").read_text(encoding="utf-8"))
    entries = []
    for scene in plan["scenes"]:
        for start, end, text in scene.get("timing", []):
            entries.append((float(start), float(end), " ".join(str(text).split())))
    contents = "\n\n".join(f"{index}\n{_timestamp(start)} --> {_timestamp(end)}\n{text}"
        for index, (start, end, text) in enumerate(entries, 1)) + "\n"
    output = work / "captions.srt"
    output.write_text(contents, encoding="utf-8")
    return output


def make_thumbnail(work: Path, models: Path) -> Path:
    plan = json.loads((work / "plan.json").read_text(encoding="utf-8"))
    arts = [work / "art" / f"{scene['art']}.jpg" for scene in plan["scenes"] if (work / "art" / f"{scene['art']}.jpg").is_file()]
    if not arts:
        raise ValueError("No scene artwork available for the thumbnail")
    best = max(arts, key=lambda path: sum(ImageStat.Stat(Image.open(path).convert("RGB")).stddev))
    image = Image.open(best).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rectangle((0, 430, 1280, 720), fill=(4, 8, 18, 205))
    title = str(plan.get("title_hi") or plan.get("title") or "पौराणिक कथा")
    font = _font(models, 78)
    while draw.textbbox((0, 0), title, font=font, stroke_width=2)[2] > 1180 and getattr(font, "size", 60) > 40:
        font = _font(models, getattr(font, "size", 60) - 4)
    draw.text((640, 540), title, font=font, fill=(255, 222, 154, 255), anchor="mm",
        stroke_width=3, stroke_fill=(0, 0, 0, 255))
    draw.text((640, 650), "EPIC BHARAT SAGA", font=_font(models, 28), fill=(255, 255, 255, 255),
        anchor="mm", stroke_width=1, stroke_fill=(0, 0, 0, 255))
    image = Image.alpha_composite(image.convert("RGBA"), overlay).convert("RGB")
    output = work / "thumbnail.jpg"
    for quality in (92, 86, 78, 70, 62):
        image.save(output, "JPEG", quality=quality, optimize=True)
        if output.stat().st_size <= 2 * 1024 * 1024:
            break
    if output.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("Could not compress thumbnail below 2 MB")
    return output
