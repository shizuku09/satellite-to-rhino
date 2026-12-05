"""Build one Rhino site model from a georeferenced area of interest."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile

from model_geometry import create_model, terrain_contours, verify_file
from site_data import get_elevation, get_features, read_site


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    area = parser.add_mutually_exclusive_group(required=True)
    area.add_argument("--bbox", nargs=4, type=float, metavar=("WEST", "SOUTH", "EAST", "NORTH"))
    area.add_argument("--boundary", type=Path, help="WGS84 Polygon/MultiPolygon GeoJSON")
    area.add_argument("--image", type=Path, help="Georeferenced GeoTIFF, used for its footprint")
    parser.add_argument("--dem", type=Path, help="Optional local elevation raster in metres")
    parser.add_argument("--features", type=Path, help="Optional local WGS84 feature collection")
    parser.add_argument("--output", type=Path, required=True, help="A new .3dm path")
    parser.add_argument("--rhino-version", type=int, choices=(7, 8), default=8,
                        help="Rhino .3dm output format (default: 8)")
    args = parser.parse_args()

    output = args.output.resolve()
    report_file = output.with_suffix(".report.json")
    if output.suffix.lower() != ".3dm":
        parser.error("--output must end in .3dm")
    if output.exists() or report_file.exists():
        parser.error("Output already exists. Choose a new name.")

    try:
        wgs84, site, crs = read_site(args.bbox, args.boundary, args.image)
        report = {
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "extent_wgs84": list(wgs84.bounds),
            "area_m2": site.area,
            "vertical_interval_m": 1,
            "rhino_version": args.rhino_version,
            "sources": {},
            "notes": [
                "Terrace interval describes visualization, not source elevation accuracy.",
                "Vector coverage varies. Zero mapped features does not establish absence.",
                "Water geometry represents mapped extent and alignment at approximate terrain heights.",
            ],
        }
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="rhino-site-", dir=output.parent) as temp:
            directory = Path(temp)
            x, y, values, elevation = get_elevation(args.dem, wgs84, site, crs)
            report["sources"]["elevation"] = elevation
            features, vector = get_features(wgs84, args.features, directory)
            report["sources"]["features"] = vector
            bands = terrain_contours(x, y, values, site)
            model, expected = create_model(site, crs, bands, features, report)
            temporary_model = directory / output.name
            if not model.Write(str(temporary_model), args.rhino_version):
                raise ValueError(f"Could not write the Rhino {args.rhino_version} model.")
            verify_file(temporary_model, expected, args.rhino_version)
            report["validation"] = "3dm reopened and all objects checked"
            temporary_report = directory / report_file.name
            temporary_report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            # Exclusive links publish each complete file without replacing an existing result.
            output.hardlink_to(temporary_model)
            try:
                report_file.hardlink_to(temporary_report)
            except OSError:
                output.unlink()
                raise
        print(f"Model: {output}\nReport: {report_file}")
        for layer, count in report["counts"].items():
            print(f"{layer}: {count}")
        return 0
    except Exception as exc:
        print(f"Site model failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
