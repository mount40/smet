"""Landfill candidates from Sentinel-2 L2A."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sentinelhub import BBox, MimeType, MosaickingOrder, SentinelHubRequest, SHConfig, bbox_to_dimensions

from .config import S2_L2A
from .evalscripts import S2_LANDFILL
from .geo import pixel_to_lonlat


@dataclass
class LandfillResult:
    aoi: BBox
    candidate: np.ndarray  # bool, (H, W)
    rgb: np.ndarray        # float in [0, 1], (H, W, 3)

    @property
    def candidate_fraction(self) -> float:
        return float(self.candidate.mean()) if self.candidate.size else 0.0

    def centroid_lonlat(self) -> tuple[float, float] | None:
        """Centre of mass of the candidate pixels, or None if there are none."""
        rows, cols = np.nonzero(self.candidate)
        if rows.size == 0:
            return None
        return pixel_to_lonlat(self.aoi, self.candidate.shape, rows.mean(), cols.mean())


def landfill_request(aoi: BBox, time_interval, config: SHConfig, resolution: int = 10) -> SentinelHubRequest:
    """One request, one 4-band FLOAT32 TIFF: candidate mask + RGB.

    A single default output keeps the response a plain TIFF. With several named
    outputs Sentinel Hub returns a TAR, and when the server answers with a JSON
    error instead, the client fails on "tar: invalid header" and hides the
    server's message.
    """
    return SentinelHubRequest(
        evalscript=S2_LANDFILL,
        input_data=[
            SentinelHubRequest.input_data(
                data_collection=S2_L2A,
                time_interval=time_interval,
                mosaicking_order=MosaickingOrder.LEAST_CC,
            )
        ],
        responses=[SentinelHubRequest.output_response("default", MimeType.TIFF)],
        bbox=aoi,
        size=bbox_to_dimensions(aoi, resolution=resolution),
        config=config,
    )


def split_bands(aoi: BBox, data: np.ndarray) -> LandfillResult:
    data = np.asarray(data, dtype=np.float32)
    candidate = data[..., 0] > 0.5
    rgb = np.clip(data[..., 1:4], 0.0, 1.0)
    return LandfillResult(aoi=aoi, candidate=candidate, rgb=rgb)


def detect_landfills(aoi: BBox, time_interval, config: SHConfig, resolution: int = 10) -> LandfillResult:
    data = landfill_request(aoi, time_interval, config, resolution).get_data()[0]
    return split_bands(aoi, data)
