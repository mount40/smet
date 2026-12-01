"""Command line: python -m smet {landfill,methane,check} ...

Examples (around Dolni Bogrov, east of Sofia):

    python -m smet landfill --bbox 23.46 42.71 23.48 42.73 --start 2025-07-01 --end 2025-07-10
    python -m smet methane  --bbox 22.8 42.3 24.2 43.3 --start 2025-06-15 --end 2025-07-15
    python -m smet check    --bbox 23.46 42.71 23.48 42.73 --start 2025-06-15 --end 2025-07-15
"""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from sentinelhub import CRS, BBox  # noqa: E402

from .config import make_config, require_credentials  # noqa: E402
from .geo import padded  # noqa: E402
from .landfill import LandfillResult, detect_landfills  # noqa: E402
from .methane import DEFAULT_MIN_QA, MethaneSummary, anomaly_at, fetch_series, summarize  # noqa: E402


def _bbox(values: list[float]) -> BBox:
    return BBox(values, crs=CRS.WGS84)


def _save_landfill(result: LandfillResult, out: Path) -> Path:
    overlay = result.rgb.copy()
    overlay[result.candidate] = 0.6 * overlay[result.candidate] + 0.4 * np.array([1.0, 0.45, 0.0])
    path = out / "landfill_candidates.png"
    plt.imsave(path, np.clip(overlay, 0, 1))
    np.save(out / "landfill_candidates.npy", result.candidate)
    return path


def _save_methane(summary: MethaneSummary, aoi: BBox, out: Path, marker=None) -> Path:
    extent = [aoi.min_x, aoi.max_x, aoi.min_y, aoi.max_y]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    im = axes[0].imshow(summary.mean_ppb, extent=extent, origin="upper", cmap="viridis")
    axes[0].set_title("Mean CH₄ (ppb)")
    fig.colorbar(im, ax=axes[0], fraction=0.046, pad=0.04)
    limit = float(np.nanpercentile(np.abs(summary.anomaly_ppb), 98)) or 1.0
    im = axes[1].imshow(summary.anomaly_ppb, extent=extent, origin="upper", cmap="RdBu_r",
                        vmin=-limit, vmax=limit)
    axes[1].set_title(f"Anomaly vs regional median {summary.background_ppb:.1f} ppb")
    fig.colorbar(im, ax=axes[1], fraction=0.046, pad=0.04)
    for ax in axes:
        ax.set_xlabel("Longitude")
        ax.set_ylabel("Latitude")
        if marker:
            ax.plot(*marker, marker="x", color="black", markersize=10)
    fig.tight_layout()
    path = out / "methane.png"
    fig.savefig(path, dpi=150)
    plt.close(fig)
    np.save(out / "methane_mean_ppb.npy", summary.mean_ppb)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="smet", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["landfill", "methane", "check"])
    parser.add_argument("--bbox", nargs=4, type=float, required=True,
                        metavar=("MIN_LON", "MIN_LAT", "MAX_LON", "MAX_LAT"))
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True)
    parser.add_argument("--min-qa", type=int, default=DEFAULT_MIN_QA)
    parser.add_argument("--pad", type=float, default=0.6,
                        help="degrees of context around the site for the methane map (check only)")
    parser.add_argument("--out", type=Path, default=Path("out"))
    args = parser.parse_args(argv)

    config = make_config()
    require_credentials(config)
    args.out.mkdir(parents=True, exist_ok=True)
    aoi = _bbox(args.bbox)

    if args.command in ("landfill", "check"):
        result = detect_landfills(aoi, (args.start, args.end), config)
        print(f"Landfill candidates: {result.candidate_fraction:.1%} of the area "
              f"-> {_save_landfill(result, args.out)}")
        site = result.centroid_lonlat()

    if args.command == "methane":
        series = fetch_series(aoi, args.start, args.end, config, args.min_qa)
        summary = summarize(series.stack)
        print(f"{len(series.days)} days with data -> {_save_methane(summary, aoi, args.out)}")

    if args.command == "check":
        if site is None:
            print("No landfill candidates found; nothing to check.")
            return 1
        region = padded(aoi, args.pad)
        series = fetch_series(region, args.start, args.end, config, args.min_qa)
        summary = summarize(series.stack)
        anomaly = anomaly_at(summary, region, *site)
        print(f"Site centroid {site[1]:.4f} N, {site[0]:.4f} E: CH₄ {anomaly:+.1f} ppb against a "
              f"regional median of {summary.background_ppb:.1f} ppb over {len(series.days)} days "
              f"-> {_save_methane(summary, region, args.out, marker=site)}")
        print("Note: one Sentinel-5P pixel is ~5.5 x 7 km, so this is a screening signal, "
              "not an attribution to the site.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
