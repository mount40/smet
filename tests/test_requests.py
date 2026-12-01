"""Offline checks of the request plumbing. No network and no credentials needed.

Each test pins one of the bugs that kept the original hackathon notebook from
ever producing a result.
"""

from datetime import date

import pytest
from sentinelhub import CRS, BBox

from smet.config import CDSE_BASE_URL, S2_L2A, S5P_L2, make_config
from smet.evalscripts import S2_LANDFILL, S5P_CH4, input_bands, output_band_count
from smet.landfill import landfill_request
from smet.methane import DEFAULT_MIN_QA, ch4_request

SITE = BBox([23.46, 42.71, 23.48, 42.73], crs=CRS.WGS84)
REGION = BBox([22.8, 42.3, 24.2, 43.3], crs=CRS.WGS84)
CONFIG = make_config("test-id", "test-secret")


def _payload(request):
    return request.get_download_list()[0]


# Bug 1 + 2: the library's per-collection default servers (commercial Sentinel
# Hub for S2, CreoDIAS for S5P) reject a Copernicus token with HTTP 401.
@pytest.mark.parametrize(
    "request_",
    [landfill_request(SITE, ("2025-07-01", "2025-07-10"), CONFIG),
     ch4_request(REGION, date(2025, 7, 1), CONFIG)],
    ids=["sentinel-2", "sentinel-5p"],
)
def test_requests_go_to_copernicus(request_):
    assert _payload(request_).url.startswith(CDSE_BASE_URL)


# Bug 3: a requested output the evalscript does not define is rejected, and with
# several outputs the JSON error arrives where the client expects a TAR.
@pytest.mark.parametrize("request_", [
    landfill_request(SITE, ("2025-07-01", "2025-07-10"), CONFIG),
    ch4_request(REGION, date(2025, 7, 1), CONFIG),
])
def test_single_default_tiff_output(request_):
    responses = _payload(request_).post_values["output"]["responses"]
    assert [r["identifier"] for r in responses] == ["default"]
    assert responses[0]["format"]["type"] == "image/tiff"


def test_output_band_counts_match_the_parsers():
    assert output_band_count(S2_LANDFILL) == 4  # candidate + RGB
    assert output_band_count(S5P_CH4) == 2      # CH4 + dataMask


# Bug 4: Sentinel-5P has no qa_value band; quality is the minQa parameter.
@pytest.mark.parametrize("script,collection", [(S2_LANDFILL, S2_L2A), (S5P_CH4, S5P_L2)])
def test_evalscript_only_asks_for_bands_that_exist(script, collection):
    available = {b.name for b in collection.bands} | {b.name for b in collection.metabands}
    assert set(input_bands(script)) <= available


def test_quality_is_filtered_with_min_qa():
    data = _payload(ch4_request(REGION, date(2025, 7, 1), CONFIG, min_qa=75)).post_values["input"]["data"][0]
    assert data["type"] == "sentinel-5p-l2"
    assert data["processing"]["minQa"] == 75
    default = _payload(ch4_request(REGION, date(2025, 7, 1), CONFIG)).post_values["input"]["data"][0]
    assert default["processing"]["minQa"] == DEFAULT_MIN_QA == 50


def test_min_qa_must_be_a_percentage():
    with pytest.raises(ValueError):
        ch4_request(REGION, date(2025, 7, 1), CONFIG, min_qa=150)


def test_one_request_covers_exactly_one_utc_day():
    time_range = _payload(ch4_request(REGION, date(2025, 7, 1), CONFIG)).post_values["input"]["data"][0][
        "dataFilter"]["timeRange"]
    assert time_range["from"].startswith("2025-07-01T00:00:00")
    assert time_range["to"].startswith("2025-07-01T23:59:59")


def test_credentials_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("SH_CLIENT_ID", "from-env")
    monkeypatch.setenv("SH_CLIENT_SECRET", "secret-from-env")
    config = make_config()
    assert config.sh_client_id == "from-env"
    assert config.sh_base_url == CDSE_BASE_URL
