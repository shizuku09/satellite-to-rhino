# Run the site builder

Use Python 3.12. From the skill directory:

```sh
python -m pip install -r requirements.txt
python scripts/build_site.py --bbox 2.3569 48.8860 2.3646 48.89165 --output site.3dm
```

Use exactly one input: `--bbox WEST SOUTH EAST NORTH` in WGS84, `--boundary area.geojson` for an RFC 7946 Polygon/MultiPolygon, or `--image image.tif` for the footprint of a GeoTIFF with a valid CRS and affine transform. For a regular screenshot, translate the confirmed map extent into `--bbox` or `--boundary`. Areas crossing the antimeridian can be processed in two separate runs.

The public-data workflow sends the geographic extent to an Overpass service and reads the relevant blocks of public Copernicus DEM tiles from AWS. Image pixels are kept local. The online workflow uses no GIS service credential. Use a local raster with `--dem elevation.tif` when public elevation is unavailable or you have a better survey. Supply elevations in metres with a defined CRS and coverage extending slightly past the site.

`--features features.geojson` replaces the online vector query with a WGS84 FeatureCollection. Each feature needs `properties.kind` and can include `source_id`:

| Kind | Geometry | Optional properties |
| --- | --- | --- |
| `building` | Polygon or MultiPolygon | `height` in metres, or `building:levels` |
| `green` | Polygon or MultiPolygon | |
| `tree` | Point | `height` in metres, `circumference_cm` |
| `water` | Polygon, MultiPolygon, LineString, or MultiLineString | |

The output report includes the local projection, vertical offset, data sources, per-layer counts and modelling assumptions. Estimated building heights and conflicts have separate layers. Tree crowns are illustrative. Green polygons describe mapped boundaries. Water areas and linear water features follow the terrain representation for visual context. They do not encode flood surfaces or measured water levels.

See [OpenStreetMap attribution](https://www.openstreetmap.org/copyright) and [Copernicus DEM](https://registry.opendata.aws/copernicus-dem/) before redistributing independently obtained datasets or generated assets.
