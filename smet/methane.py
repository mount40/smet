"""Methane (CH4) from Sentinel-5P L2: daily fetch, QA filtering, anomaly map."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np
from sentinelhub import BBox, MimeType, SentinelHubRequest, SHConfig, bbox_to_dimensions
from sentinelhub.exceptions import DownloadFailedException

from .config import S5P_L2
from .evalscripts import S5P_CH4
from .geo import lonlat_to_pixel

#: Copernicus default for CH4. Pixels with qa_value below this percentage are dropped server-side.
DEFAULT_MIN_QA = 50
#: Sentinel-5P CH4 pixels are roughly 5.5 x 7 km; rendering finer only repeats pixels.
S5P_RESOLUTION_M = 5500


def ch4_request(aoi: BBox, day: date, config: SHConfig, min_qa: int = DEFAULT_MIN_QA,
                resolution: int = S5P_RESOLUTION_M) -> SentinelHubRequest:
    """One day of CH4 over `aoi` as a 2-band FLOAT32 TIFF: CH4 (ppb) and dataMask.

    Quality is filtered with the `minQa` processing parameter: Sentinel-5P has
    no `qa_value` band to request.
    """
    if not 0 <= min_qa <= 100:
        raise ValueError("min_qa is a percentage between 0 and 100")
    return SentinelHubRequest(
        evalscript=S5P_CH4,
        input_data=[
            SentinelHubRequest.input_data(
                data_collection=S5P_L2,
                time_interval=(day, day),  # the whole UTC day
                other_args={"processing": {"minQa": min_qa}},
            )
        ],
        responses=[SentinelHubRequest.output_response("default", MimeType.TIFF)],
        bbox=aoi,
        size=bbox_to_dimensions(aoi, resolution=resolution),
        config=config,
    )


def masked_ch4(data: np.ndarray) -> np.ndarray:
    """CH4 in ppb with no-data and non-physical values set to NaN."""
    data = np.asarray(data, dtype=np.float32)
    ch4, valid = data[..., 0], data[..., 1] > 0
    ok = valid & np.isfinite(ch4) & (ch4 > 0)
    return np.where(ok, ch4, np.nan)


@dataclass
class MethaneSeries:
    aoi: BBox
    days: list[date] = field(default_factory=list)
    layers: list[np.ndarray] = field(default_factory=list)
    skipped: list[tuple[date, str]] = field(default_factory=list)

    @property
    def stack(self) -> np.ndarray:
        return np.stack(self.layers) if self.layers else np.empty((0, 0, 0), dtype=np.float32)


def _is_auth_error(error: DownloadFailedException) -> bool:
    response = getattr(error.request_exception, "response", None)
    return getattr(response, "status_code", None) in (401, 403)


def fetch_series(aoi: BBox, start: date, end: date, config: SHConfig, min_qa: int = DEFAULT_MIN_QA,
                 resolution: int = S5P_RESOLUTION_M, request_factory=ch4_request, log=print) -> MethaneSeries:
    """Fetch one CH4 layer per day from `start` to `end` inclusive.

    Days without usable pixels are recorded in `skipped` with the reason. An
    authentication error stops immediately rather than failing every day the
    same way.
    """
    series = MethaneSeries(aoi=aoi)
    day = start
    while day <= end:
        try:
            data = request_factory(aoi, day, config, min_qa, resolution).get_data()[0]
        except DownloadFailedException as error:
            if _is_auth_error(error):
                raise
            series.skipped.append((day, str(error)))
            log(f"{day}: failed: {error}")
        else:
            layer = masked_ch4(data)
            if np.isfinite(layer).any():
                series.days.append(day)
                series.layers.append(layer)
                log(f"{day}: {int(np.isfinite(layer).sum())} valid pixels")
            else:
                series.skipped.append((day, "no pixels passed minQa over the area"))
                log(f"{day}: no valid pixels")
        day += timedelta(days=1)
    return series


@dataclass
class MethaneSummary:
    mean_ppb: np.ndarray      # per-pixel mean over the valid days
    anomaly_ppb: np.ndarray   # mean minus the regional background
    background_ppb: float     # median of the per-pixel means over the whole area
    valid_days: np.ndarray    # per-pixel count of days that contributed


def summarize(stack: np.ndarray) -> MethaneSummary:
    """Mean CH4 per pixel and its anomaly against the regional median."""
    if stack.size == 0 or not np.isfinite(stack).any():
        raise ValueError(
            "no valid CH4 pixels in the period; try a longer period, a larger area or a lower min_qa"
        )
    valid_days = np.isfinite(stack).sum(axis=0)
    with np.errstate(invalid="ignore"):
        mean = np.where(valid_days > 0, np.nansum(stack, axis=0) / np.maximum(valid_days, 1), np.nan)
    background = float(np.nanmedian(mean))
    return MethaneSummary(mean_ppb=mean, anomaly_ppb=mean - background,
                          background_ppb=background, valid_days=valid_days)


def anomaly_at(summary: MethaneSummary, aoi: BBox, lon: float, lat: float) -> float:
    """CH4 anomaly (ppb) of the Sentinel-5P pixel that contains (lon, lat)."""
    row, col = lonlat_to_pixel(aoi, summary.anomaly_ppb.shape, lon, lat)
    return float(summary.anomaly_ppb[row, col])
