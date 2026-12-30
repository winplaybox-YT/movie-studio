"""Cinematic camera motion, transitions, atmosphere, and Hindi title rendering."""
from pathlib import Path

import render as renderer


def render(work: Path, models: Path) -> None:
    renderer.render(work, models)
