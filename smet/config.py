"""Copernicus Data Space Ecosystem (CDSE) configuration.

sentinelhub-py ships each DataCollection with its own default server, and that
server wins over the base URL in SHConfig: Sentinel-2 L2A defaults to the
commercial ``services.sentinel-hub.com`` and Sentinel-5P to
``creodias.sentinel-hub.com``. A CDSE token is rejected by both (HTTP 401).
The collections below are therefore re-defined to point at CDSE explicitly.
"""

from __future__ import annotations

import os

from sentinelhub import DataCollection, SHConfig

CDSE_BASE_URL = "https://sh.dataspace.copernicus.eu"
CDSE_TOKEN_URL = (
    "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token"
)

S2_L2A = DataCollection.SENTINEL2_L2A.define_from("cdse-s2l2a", service_url=CDSE_BASE_URL)
S5P_L2 = DataCollection.SENTINEL5P.define_from("cdse-s5pl2", service_url=CDSE_BASE_URL)


def make_config(client_id: str | None = None, client_secret: str | None = None) -> SHConfig:
    """Build an SHConfig for CDSE.

    Credentials come from the arguments or from the SH_CLIENT_ID and
    SH_CLIENT_SECRET environment variables. They are never stored on disk.
    """
    config = SHConfig()
    config.sh_base_url = CDSE_BASE_URL
    config.sh_token_url = CDSE_TOKEN_URL
    config.sh_client_id = client_id or os.environ.get("SH_CLIENT_ID", "")
    config.sh_client_secret = client_secret or os.environ.get("SH_CLIENT_SECRET", "")
    return config


def require_credentials(config: SHConfig) -> None:
    if not (config.sh_client_id and config.sh_client_secret):
        raise SystemExit(
            "Set SH_CLIENT_ID and SH_CLIENT_SECRET to a CDSE OAuth client "
            "(https://shapps.dataspace.copernicus.eu/dashboard/ → User settings → OAuth clients)."
        )
