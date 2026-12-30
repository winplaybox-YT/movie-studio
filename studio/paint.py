"""Scene artwork generation using the reusable procedural pipeline implementation."""
from pathlib import Path

import paint as renderer


def paint(work: Path, models: Path) -> None:
    renderer.paint(work, models)
