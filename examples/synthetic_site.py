"""Generate and verify an offline example, including water and data conflicts."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from pyproj import Transformer
import rasterio
from rasterio.transform import from_origin
import rhino3dm as rh
import shapely
from shapely.geometry import LineString, Point, Polygon, box, mapping


BUILDER = Path(__file__).resolve().parents[1] / "satellite-to-rhino/scripts/build_site.py"


def feature(kind, name, shape, **properties):
    return {"type": "Feature", "geometry": mapping(shape),
            "properties": {"kind": kind, "source_id": name, **properties}}


def run(output):
    output.mkdir(parents=True)
    dem = output / "elevation.tif"
    boundary = output / "boundary.geojson"
    vector = output / "features.geojson"
    coordinates = Transformer.from_crs(32631, 4326, always_xy=True).transform
    e, n = 450000, 5200000
    # A small slope crossing several integer elevation bands.
    grid = np.tile(np.linspace(49.2, 60.8, 80, dtype="float32"), (80, 1))
    with rasterio.open(dem, "w", driver="GTiff", height=80, width=80, count=1,
                       dtype="float32", crs="EPSG:32631", transform=from_origin(e - 100, n + 300, 5, 5)) as image:
        image.write(grid, 1)
    footprint = box(e, n, e + 200, n + 200)
    boundary.write_text(json.dumps(mapping(shapely.transform(footprint, coordinates, interleaved=False))),
                        encoding="utf-8")
    main = box(e + 35, n + 35, e + 100, n + 100)
    hole = box(e + 55, n + 55, e + 75, n + 75)
    building = Polygon(main.exterior.coords, [hole.exterior.coords])
    rows = [
        ("building", "courtyard", building, {"height": 12}),
        ("building", "levels", box(e + 150, n + 25, e + 175, n + 60), {"building:levels": 3}),
        ("building", "unreported", box(e + 125, n + 30, e + 140, n + 55), {}),
        ("green", "park", box(e + 5, n + 5, e + 130, n + 115), {}),
        ("tree", "inside_building", Point(e + 42, n + 42), {"height": 10}),
        ("tree", "inside_courtyard", Point(e + 65, n + 65), {"height": 8}),
        ("tree", "estimated", Point(e + 16, n + 25), {}),
        ("water", "pond", box(e + 120, n + 120, e + 155, n + 155), {}),
        ("water", "stream", LineString([(e + 140, n + 150), (e + 210, n + 190)]), {}),
    ]

    def build(name, include_water, version=None):
        features = [feature(kind, identifier, shapely.transform(shape, coordinates, interleaved=False), **tags)
                    for kind, identifier, shape, tags in rows if include_water or kind != "water"]
        vector.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
        result = output / f"{name}.3dm"
        command = [sys.executable, str(BUILDER), "--boundary", str(boundary), "--dem", str(dem),
                   "--features", str(vector), "--output", str(result)]
        if version is not None:
            command.extend(["--rhino-version", str(version)])
        subprocess.run(command, check=True)
        report = json.loads(result.with_suffix(".report.json").read_text())
        assert report["rhino_version"] == (version or 8)
        assert rh.File3dm.ReadArchiveVersion(str(result)) == (version or 8) * 10
        counts = report["counts"]
        assert counts["Terrain_1m_Terraces"] > 1 and counts["Buildings_SourceHeight"] == 1
        assert counts["Buildings_EstimatedHeight"] == 2 and report["building_fallback_height_m"] == 10.5
        assert counts["Vegetation_Trees"] == 2 and counts["Review_Tree_Points"] == 1
        assert counts["Vegetation_Green_Areas"] > 1 and counts["Review_Green_Building_Overlap"] > 0
        assert bool(counts["Water_Surfaces"]) == bool(counts["Water_Lines"]) == include_water
        model = rh.File3dm.Read(str(result))
        courtyard = next(obj.Geometry for obj in model.Objects if obj.Attributes.Name == "courtyard")
        assert courtyard.IsSolid and courtyard.ProfileCount == 2
        return counts

    build("site_without_water", False)
    rhino8_counts = build("site_with_water", True)
    rhino7_counts = build("site_with_water_rhino7", True, version=7)
    assert rhino7_counts == rhino8_counts
    print("Offline example verified: Rhino 7 and 8 archives, courtyards, terrain, trees, conflicts and water.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    run(parser.parse_args().output.resolve())
