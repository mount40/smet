# smet

Satellite screening for landfills and their methane, using free Copernicus data.

1. **Find landfill candidates** in Sentinel-2 L2A imagery (10 m). A pixel is a
   candidate when it is clear of cloud, shadow, water and snow, has little
   vegetation (NDVI < 0.25), is bright in the short-wave infrared, and looks
   built-up or bare (NDBI or the bare-soil index above zero).
   See [`evalscripts/s2_landfill_mask.js`](evalscripts/s2_landfill_mask.js).
2. **Map methane** from Sentinel-5P over the surrounding region: one CH₄ layer
   per day, quality-filtered server-side, averaged per pixel and compared with
   the regional median.
3. **Check a site**: the CH₄ anomaly of the Sentinel-5P pixel that contains the
   landfill candidates.

Sentinel-5P pixels are about 5.5 × 7 km, so step 3 is a screening signal
("this area runs above its surroundings"), not proof that a given site emits.

![Sentinel-2 true colour around Dolni Bogrov, east of Sofia](docs/dolni_bogrov_s2_rgb.png)

## Usage

Create an OAuth client in the
[Copernicus Data Space dashboard](https://shapps.dataspace.copernicus.eu/dashboard/)
(User settings → OAuth clients), then:

```bash
pip install -r requirements.txt
export SH_CLIENT_ID=...
export SH_CLIENT_SECRET=...

python -m smet landfill --bbox 23.46 42.71 23.48 42.73 --start 2025-07-01 --end 2025-07-10
python -m smet methane  --bbox 22.8 42.3 24.2 43.3   --start 2025-06-15 --end 2025-07-15
python -m smet check    --bbox 23.46 42.71 23.48 42.73 --start 2025-06-15 --end 2025-07-15
```

Results (PNG maps and NumPy arrays) are written to `out/`. `--min-qa` sets the
Sentinel-5P quality threshold (percent, default 50).

## What it took to make this work

This started as a hackathon notebook that never produced a methane map. Five
problems were stacked on top of each other, and each one hid the next:

| Symptom | Cause | Fix |
| --- | --- | --- |
| `401 Unauthorized` although the config pointed at Copernicus | In `sentinelhub-py` each data collection carries its own server, which overrides the configured base URL: Sentinel-2 L2A defaults to the commercial Sentinel Hub, Sentinel-5P to CreoDIAS. Neither accepts a Copernicus token. | Re-define both collections with `service_url` set to the Copernicus endpoint (`smet/config.py`). |
| Every methane day failed with `tar: invalid header` | The request asked for an output the evalscript did not define. With several outputs the client expects a TAR, so the server's JSON error was unreadable. | One default output per request, as a multi-band FLOAT32 TIFF. Server errors now arrive intact. |
| (Hidden behind the error above) | The evalscript asked for a `qa_value` band, which does not exist. | Quality is the `minQa` processing parameter, and `dataMask` marks no-data. |
| Colour scales and labels made no sense | CH₄ was treated as mol/m². Sentinel-5P CH₄ is a mixing ratio in **ppb** (typically 1600–2000). | Everything is in ppb. |
| The fallback debug path crashed too | It called `SHConfig.get_current_token()`, which does not exist. | Not needed any more. Errors carry the server's message, and an auth failure stops the run on the first day instead of failing thirty days identically. |

Each of these is pinned by an offline test in [`tests/`](tests/). The suite
needs no network and no credentials:

```bash
pip install -r requirements-dev.txt
pytest
```

## Layout

| Path | What |
| --- | --- |
| `smet/config.py` | Copernicus endpoints, collections pinned to them, credentials from the environment |
| `smet/landfill.py` | Sentinel-2 request and candidate mask |
| `smet/methane.py` | Daily Sentinel-5P requests, QA masking, mean and anomaly, value at a site |
| `smet/geo.py` | Pixel ↔ lon/lat helpers |
| `smet/__main__.py` | The command line |
| `evalscripts/` | The Sentinel Hub evalscripts |

## Data

Contains modified Copernicus Sentinel data (2025), accessed through the
Copernicus Data Space Ecosystem.
