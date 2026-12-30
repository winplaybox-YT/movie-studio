import shutil
import subprocess
from pathlib import Path

import pytest

from studio.local import render_local


def test_tiny_local_render_produces_valid_mp4_and_package(tmp_path):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg and ffprobe are required")
    plan = Path(__file__).parent / "fixtures" / "tiny-plan.json"
    output = tmp_path / "render"
    video = render_local(plan, output)
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=width,height", "-of", "csv=p=0", str(video)], capture_output=True, text=True, check=True)
    assert probe.stdout.strip() == "1280,720"
    assert video.stat().st_size > 0
    assert (output / "thumbnail.jpg").stat().st_size > 0
    assert (output / "captions.srt").read_text(encoding="utf-8").startswith("1\n00:00:00,000")
