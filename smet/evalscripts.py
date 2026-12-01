"""Load the evalscripts shipped in ../evalscripts."""

from __future__ import annotations

import re
from pathlib import Path

EVALSCRIPT_DIR = Path(__file__).resolve().parent.parent / "evalscripts"


def load(name: str) -> str:
    return (EVALSCRIPT_DIR / name).read_text(encoding="utf-8")


def input_bands(evalscript: str) -> list[str]:
    """The band names listed in setup().input, e.g. ["CH4", "dataMask"]."""
    match = re.search(r"bands\s*:\s*\[([^\]]*)\]", evalscript)
    if not match:
        return []
    return re.findall(r'"([^"]+)"', match.group(1))


def output_band_count(evalscript: str) -> int:
    """Band count of the single default output in setup().output."""
    match = re.search(r"output\s*:\s*\{\s*bands\s*:\s*(\d+)", evalscript)
    if not match:
        raise ValueError("expected a single default output with an explicit band count")
    return int(match.group(1))


S2_LANDFILL = load("s2_landfill_mask.js")
S5P_CH4 = load("s5p_ch4.js")
