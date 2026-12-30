"""Download public, CPU-compatible model assets when a runner has no cache."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

import httpx

MODEL_DIR = Path(os.getenv("MODEL_DIR", "/tmp/cinema"))
KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx"
VOICES_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"


def _download(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with httpx.stream("GET", url, timeout=600, follow_redirects=True) as response:
        response.raise_for_status()
        with destination.open("wb") as output:
            for chunk in response.iter_bytes(1024 * 1024):
                output.write(chunk)


def ensure_models() -> Path:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    kokoro = Path(os.getenv("KOKORO_MODEL", MODEL_DIR / "kokoro.onnx"))
    voices = Path(os.getenv("KOKORO_VOICES", MODEL_DIR / "voices.bin"))
    for path, url in ((kokoro, KOKORO_URL), (voices, VOICES_URL)):
        if not path.is_file():
            _download(url, path)
    for source, target in ((kokoro, MODEL_DIR / "kokoro.onnx"), (voices, MODEL_DIR / "voices.bin")):
        if source.resolve() != target.resolve():
            shutil.copyfile(source, target)
    font_candidates = [Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"),
        Path("/usr/share/fonts/truetype/noto/NotoSansDevanagariUI-Regular.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")]
    font = next((candidate for candidate in font_candidates if candidate.is_file()), None)
    if font:
        shutil.copyfile(font, MODEL_DIR / "sans.ttf")
        shutil.copyfile(font, MODEL_DIR / "title.ttf")
    return MODEL_DIR


def download_lcm() -> str:
    """Resolve model ID from environment; diffusers downloads into its cached model store."""
    return os.getenv("LCM_MODEL", "SimianLuo/LCM_Dreamshaper_v7")
