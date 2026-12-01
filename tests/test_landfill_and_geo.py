import numpy as np
import pytest
from sentinelhub import CRS, BBox

from smet.geo import lonlat_to_pixel, padded, pixel_to_lonlat
from smet.landfill import split_bands

SITE = BBox([23.46, 42.71, 23.48, 42.73], crs=CRS.WGS84)


def test_split_bands_and_centroid():
    data = np.zeros((20, 20, 4), dtype=np.float32)
    data[..., 1:4] = 0.3
    data[4:8, 10:14, 0] = 1.0  # a 4x4 candidate block
    result = split_bands(SITE, data)
    assert result.candidate.sum() == 16
    assert result.candidate_fraction == pytest.approx(16 / 400)
    lon, lat = result.centroid_lonlat()
    assert lonlat_to_pixel(SITE, (20, 20), lon, lat) in {(5, 11), (5, 12), (6, 11), (6, 12)}


def test_no_candidates_means_no_centroid():
    assert split_bands(SITE, np.zeros((5, 5, 4))).centroid_lonlat() is None


def test_pixel_lonlat_round_trip():
    for row, col in [(0, 0), (9, 3), (19, 19)]:
        lon, lat = pixel_to_lonlat(SITE, (20, 20), row, col)
        assert lonlat_to_pixel(SITE, (20, 20), lon, lat) == (row, col)


def test_padded_grows_every_side():
    bigger = padded(SITE, 0.5)
    assert (bigger.min_x, bigger.min_y, bigger.max_x, bigger.max_y) == pytest.approx(
        (22.96, 42.21, 23.98, 43.23))
