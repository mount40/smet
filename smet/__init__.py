"""smet: landfill candidates from Sentinel-2 and methane anomalies from Sentinel-5P."""

from .config import make_config
from .landfill import detect_landfills
from .methane import fetch_series, summarize

__all__ = ["make_config", "detect_landfills", "fetch_series", "summarize"]
