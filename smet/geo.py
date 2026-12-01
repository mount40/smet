"""Pixel <-> lon/lat conversion for north-up WGS84 rasters."""

from __future__ import annotations

from sentinelhub import BBox


def pixel_to_lonlat(aoi: BBox, shape: tuple[int, int], row: float, col: float) -> tuple[float, float]:
    """Centre of pixel (row, col) in an image of `shape` (height, width) covering `aoi`."""
    height, width = shape
    lon = aoi.min_x + (col + 0.5) * (aoi.max_x - aoi.min_x) / width
    lat = aoi.max_y - (row + 0.5) * (aoi.max_y - aoi.min_y) / height
    return lon, lat


def lonlat_to_pixel(aoi: BBox, shape: tuple[int, int], lon: float, lat: float) -> tuple[int, int]:
    """The (row, col) of the pixel containing (lon, lat), clamped to the image."""
    height, width = shape
    col = int((lon - aoi.min_x) / (aoi.max_x - aoi.min_x) * width)
    row = int((aoi.max_y - lat) / (aoi.max_y - aoi.min_y) * height)
    return min(max(row, 0), height - 1), min(max(col, 0), width - 1)


def padded(aoi: BBox, degrees: float) -> BBox:
    """`aoi` grown by `degrees` on every side."""
    return BBox(
        [aoi.min_x - degrees, aoi.min_y - degrees, aoi.max_x + degrees, aoi.max_y + degrees],
        crs=aoi.crs,
    )
