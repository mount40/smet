"""Offline checks of the methane processing."""

from datetime import date

import numpy as np
import pytest
import requests
from sentinelhub import CRS, BBox
from sentinelhub.exceptions import DownloadFailedException

from smet.config import make_config
from smet.methane import anomaly_at, fetch_series, masked_ch4, summarize

REGION = BBox([22.8, 42.3, 24.2, 43.3], crs=CRS.WGS84)
CONFIG = make_config("id", "secret")


def test_no_data_and_non_physical_values_become_nan():
    data = np.array([[[1850.0, 1.0], [1900.0, 0.0]],
                     [[0.0, 1.0], [np.nan, 1.0]]], dtype=np.float32)
    out = masked_ch4(data)
    assert out[0, 0] == pytest.approx(1850.0)
    assert np.isnan(out[0, 1])  # dataMask 0
    assert np.isnan(out[1, 0])  # 0 ppb is not a measurement
    assert np.isnan(out[1, 1])


def test_summary_is_in_ppb_and_relative_to_the_regional_median():
    stack = np.full((3, 4, 4), 1880.0, dtype=np.float32)
    stack[:, 1, 2] = 1920.0         # a persistent hot spot
    stack[0, 3, 3] = np.nan         # one missing day
    summary = summarize(stack)
    assert summary.background_ppb == pytest.approx(1880.0)
    assert summary.anomaly_ppb[1, 2] == pytest.approx(40.0)
    assert summary.valid_days[3, 3] == 2
    assert np.nanmax(summary.anomaly_ppb) == pytest.approx(40.0)


def test_an_empty_period_fails_with_a_useful_message():
    with pytest.raises(ValueError, match="no valid CH4 pixels"):
        summarize(np.full((2, 3, 3), np.nan))


def test_anomaly_at_picks_the_pixel_containing_the_point():
    stack = np.full((1, 10, 14), 1880.0, dtype=np.float32)
    row, col = 4, 7
    stack[0, row, col] = 1930.0
    summary = summarize(stack)
    lon = REGION.min_x + (col + 0.5) * (REGION.max_x - REGION.min_x) / 14
    lat = REGION.max_y - (row + 0.5) * (REGION.max_y - REGION.min_y) / 10
    assert anomaly_at(summary, REGION, lon, lat) == pytest.approx(50.0)


class _FakeRequest:
    def __init__(self, result=None, error=None):
        self.result, self.error = result, error

    def get_data(self):
        if self.error:
            raise self.error
        return [self.result]


def _http_error(status: int) -> DownloadFailedException:
    response = requests.Response()
    response.status_code = status
    return DownloadFailedException(f"HTTP {status}: server says why",
                                   request_exception=requests.HTTPError(response=response))


def test_series_keeps_good_days_and_records_why_others_were_skipped():
    good = np.dstack([np.full((3, 3), 1890.0), np.ones((3, 3))]).astype(np.float32)
    empty = np.dstack([np.zeros((3, 3)), np.zeros((3, 3))]).astype(np.float32)
    answers = {date(2025, 7, 1): _FakeRequest(good),
               date(2025, 7, 2): _FakeRequest(empty),
               date(2025, 7, 3): _FakeRequest(error=_http_error(400))}
    series = fetch_series(REGION, date(2025, 7, 1), date(2025, 7, 3), CONFIG,
                          request_factory=lambda aoi, day, *rest: answers[day], log=lambda *_: None)
    assert series.days == [date(2025, 7, 1)]
    assert series.stack.shape == (1, 3, 3)
    reasons = dict(series.skipped)
    assert "minQa" in reasons[date(2025, 7, 2)]
    assert "server says why" in reasons[date(2025, 7, 3)]  # the server's message survives


def test_an_auth_error_stops_the_series_instead_of_failing_every_day():
    calls = []

    def factory(aoi, day, *rest):
        calls.append(day)
        return _FakeRequest(error=_http_error(401))

    with pytest.raises(DownloadFailedException):
        fetch_series(REGION, date(2025, 7, 1), date(2025, 7, 31), CONFIG,
                     request_factory=factory, log=lambda *_: None)
    assert len(calls) == 1
