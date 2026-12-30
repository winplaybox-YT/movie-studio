"""Hindi voice recording and original procedural score."""
from pathlib import Path

import score as renderer


def record(work: Path, models: Path) -> None:
    renderer.record(work, models)
