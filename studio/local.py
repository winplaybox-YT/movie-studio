"""Network-free three-second render used by local development and tests."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from studio.package import _timestamp

WIDTH, HEIGHT, FPS = 1280, 720, 24


def render_local(plan_path: Path, output_dir: Path) -> Path:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    scenes = plan.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("Plan must contain at least one scene")
    output_dir.mkdir(parents=True, exist_ok=True)
    video = output_dir / "movie.mp4"
    command = ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", "pipe:0",
        "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=24000",
        "-t", "3", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(video)]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    font_path = next((path for path in ("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagariUI-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf") if Path(path).is_file()), None)
    font = ImageFont.truetype(font_path, 38) if font_path else ImageFont.load_default()
    for frame_number in range(FPS * 3):
        scene_index = min(len(scenes) - 1, frame_number // max(1, (FPS * 3 // len(scenes))))
        scene = scenes[scene_index]
        color = scene.get("color", [24 + scene_index * 40, 43, 80])
        image = Image.new("RGB", (WIDTH, HEIGHT), tuple(color[:3]))
        draw = ImageDraw.Draw(image)
        label = str(scene.get("text") or plan.get("title_hi") or "Epic Bharat Saga")
        draw.text((WIDTH // 2, HEIGHT // 2), label, font=font, fill="white", anchor="mm")
        assert process.stdin is not None
        process.stdin.write(image.tobytes())
    assert process.stdin is not None
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError("ffmpeg local render failed")
    Image.new("RGB", (1280, 720), (25, 40, 70)).save(output_dir / "thumbnail.jpg", quality=82)
    subtitles = []
    for index, scene in enumerate(scenes, 1):
        start = (index - 1) * 3 / len(scenes)
        end = index * 3 / len(scenes)
        subtitles.append(f"{index}\n{_timestamp(start)} --> {_timestamp(end)}\n{scene.get('text', 'कथा')}")
    (output_dir / "captions.srt").write_text("\n\n".join(subtitles) + "\n", encoding="utf-8")
    (output_dir / "script.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    (output_dir / "metadata.json").write_text(json.dumps({"title": plan.get("title_hi", "कथा"),
        "description": "Local network-free test render.", "keywords": [], "tags": [], "hashtags": [],
        "seconds": 3, "scenes": len(scenes)}, ensure_ascii=False, indent=2), encoding="utf-8")
    return video
