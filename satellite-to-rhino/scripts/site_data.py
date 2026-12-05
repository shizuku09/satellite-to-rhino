"""Read a georeferenced site, elevation data, and mapped features."""

import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
import osmnx as ox
from pyproj import CRS, Transformer
import rasterio
from rasterio.features import geometry_mask
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject
import requests
import shapely
from shapely.geometry import box, mapping, Polygon, shape


def polygons(geometry):
    if geometry.geom_type == "Polygon" and geometry.area > 1e-8:
        yield geometry
    for part in getattr(geometry, "geoms", ()):
        yield from polygons(part)


def lines(geometry):
    if geometry.geom_type == "LineString" and geometry.length > 1e-6:
        yield geometry
    for part in getattr(geometry, "geoms", ()):
        yield from lines(part)


def project(geometry, source, target):
    transformer = Transformer.from_crs(source, target, always_xy=True)
    return shapely.transform(geometry, transformer.transform, interleaved=False)


def read_site(bbox, boundary, image):
    if bbox:
        west, south, east, north = bbox
        if not -180 <= west < east <= 180 or not -90 <= south < north <= 90:
            raise ValueError("Use west, south, east, north in WGS84 without crossing the antimeridian.")
        site = box(west, south, east, north)
    elif image:
        with rasterio.open(image) as raster:
            if raster.crs is None or raster.transform.is_identity:
                raise ValueError("The image has no usable georeference. Supply --bbox or --boundary.")
            corners = [raster.transform * pixel for pixel in
                       [(0, 0), (raster.width, 0), (raster.width, raster.height), (0, raster.height)]]
            site = project(Polygon(corners), raster.crs, 4326)
    else:
        data = json.loads(Path(boundary).read_text(encoding="utf-8-sig"))
        if data.get("crs"):
            raise ValueError("Export the boundary as RFC 7946 GeoJSON in WGS84.")
        if data["type"] == "FeatureCollection":
            site = shapely.union_all([shape(f["geometry"]) for f in data["features"]])
        elif data["type"] == "Feature":
            site = shape(data["geometry"])
        else:
            site = shape(data)
    if site.is_empty or not site.is_valid or site.geom_type not in ("Polygon", "MultiPolygon"):
        raise ValueError("The site must be a valid polygon or multipolygon.")
    west, south, east, north = site.bounds
    if not -180 <= west < east <= 180 or not -90 <= south < north <= 90 or east - west >= 180:
        raise ValueError("The region must have valid WGS84 coordinates and cannot cross the antimeridian.")
    center = site.centroid
    crs = CRS.from_proj4(f"+proj=aeqd +lat_0={center.y} +lon_0={center.x} +datum=WGS84 +units=m +type=crs")
    return site, project(site, 4326, crs), crs


def elevation_grid(paths, site, crs):
    # Five-metre interpolation gives smooth model contours from the source.
    cell = 5
    west, south, east, north = site.bounds
    west -= 3 * cell
    north += 3 * cell
    width = math.ceil((east - west) / cell) + 3
    height = math.ceil((north - south) / cell) + 3
    affine = from_origin(west, north, cell, cell)
    values = np.full((height, width), np.nan, dtype="float32")
    used = []
    for path in paths:
        try:
            with rasterio.open(path) as src:
                if src.crs is None:
                    raise ValueError("Elevation raster has no CRS.")
                tile = np.full_like(values, np.nan)
                reproject(rasterio.band(src, 1), tile, dst_transform=affine, dst_crs=crs.to_wkt(),
                          dst_nodata=np.nan, resampling=Resampling.bilinear)
        except rasterio.errors.RasterioError:
            if not str(path).startswith("https://"):
                raise
            continue
        valid = np.isfinite(tile) & ~np.isfinite(values)
        if np.any(valid):
            np.copyto(values, tile, where=valid)
            used.append(path)
    # Include cells touching the site so that the contour domain covers its edges.
    required = geometry_mask([mapping(site.buffer(cell))], values.shape, affine,
                             all_touched=True, invert=True)
    missing = int(np.count_nonzero(required & ~np.isfinite(values)))
    x = west + (np.arange(width) + 0.5) * cell
    y = north - (np.arange(height) + 0.5) * cell
    return x, y, values, missing, used


def get_elevation(local_dem, wgs84, site, crs):
    if local_dem:
        x, y, values, missing, _ = elevation_grid([local_dem], site, crs)
        if missing:
            raise ValueError(f"Local DEM coverage is incomplete: {missing} missing samples around the site.")
        return x, y, values, {"source": "user-supplied DEM", "file": Path(local_dem).name, "sample_m": 5}

    west, south, east, north = wgs84.buffer(0.002).bounds
    coordinates = [(lat, lon) for lat in range(max(-90, math.floor(south)), min(90, math.ceil(north)))
                   for lon in range(max(-180, math.floor(west)), min(180, math.ceil(east)))]
    failures = []
    for resolution, code in [(30, "10"), (90, "30")]:
        base = f"https://copernicus-dem-{resolution}m.s3.amazonaws.com"
        urls = []
        for lat, lon in coordinates:
            la = ("N" if lat >= 0 else "S") + f"{abs(lat):02d}"
            lo = ("E" if lon >= 0 else "W") + f"{abs(lon):03d}"
            name = f"Copernicus_DSM_COG_{code}_{la}_00_{lo}_00_DEM"
            urls.append(f"{base}/{name}/{name}.tif")
        # Read only the required blocks from the public cloud-optimized GeoTIFFs.
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="20",
                          GDAL_HTTP_CONNECTTIMEOUT="8", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif"):
            x, y, values, missing, used = elevation_grid(urls, site, crs)
        if not missing:
            return x, y, values, {
                "source": f"Copernicus DEM GLO-{resolution}", "type": "digital surface model",
                "source_nominal_resolution_m": resolution, "sample_m": 5, "tiles": used,
                "url": "https://registry.opendata.aws/copernicus-dem/",
                "attribution": (
                    f"Contains modified Copernicus DEM GLO-{resolution} data. "
                    "Copernicus DEM © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH "
                    "2014-2018 provided under COPERNICUS by the European Union and ESA."
                ),
                "prior_attempts": failures,
            }
        failures.append(f"GLO-{resolution}: {missing} missing samples around the site")
    raise ValueError("Elevation unavailable. Supply a local --dem. " + "; ".join(failures))


GREEN = {
    "leisure": ["park", "garden", "nature_reserve", "recreation_ground"],
    "landuse": ["forest", "grass", "meadow", "village_green", "allotments", "recreation_ground"],
    "natural": ["wood", "scrub", "grassland"],
}
FLOW = ["river", "stream", "canal", "drain", "ditch", "riverbank"]
KINDS = {"building", "green", "tree", "water"}


def feature_kind(geometry, tags):
    kind = geometry.geom_type
    natural = tags.get("natural")
    waterway = tags.get("waterway")
    if kind in ("Polygon", "MultiPolygon"):
        if tags.get("building") not in (None, "no"):
            return "building"
        if natural == "water" or waterway == "riverbank" or tags.get("landuse") in ("reservoir", "basin"):
            return "water"
        if any(tags.get(key) in values for key, values in GREEN.items()):
            return "green"
    if kind == "Point" and natural == "tree":
        return "tree"
    if kind in ("LineString", "MultiLineString") and (waterway in FLOW or natural == "coastline"):
        if tags.get("tunnel") in (None, "no") and tags.get("location") != "underground":
            return "water"
    return None


def local_features(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if data.get("type") != "FeatureCollection" or data.get("crs"):
        raise ValueError("--features requires a WGS84 GeoJSON FeatureCollection.")
    rows = []
    for i, feature in enumerate(data["features"]):
        tags = feature["properties"]
        if tags.get("kind") not in KINDS or feature["geometry"] is None:
            raise ValueError(f"Feature {i + 1} needs a valid kind and geometry.")
        rows.append((tags["kind"], str(tags.get("source_id", i + 1)), shape(feature["geometry"]), tags))
    return rows, {"source": "local vector data", "file": Path(path).name, "status": "ok" if rows else "empty"}


def get_features(wgs84, path, directory):
    if path:
        return local_features(path)
    tags = {"building": True, "natural": ["tree", "water", *GREEN["natural"], "coastline"],
            "leisure": GREEN["leisure"], "landuse": [*GREEN["landuse"], "reservoir", "basin"],
            "waterway": FLOW}
    source = {"source": "OpenStreetMap", "attribution": "© OpenStreetMap contributors",
              "license": "ODbL 1.0", "url": "https://www.openstreetmap.org/copyright"}
    west, south, east, north = wgs84.bounds
    bbox = ",".join(f"{value:.8f}".rstrip("0").rstrip(".") for value in (south, west, north, east))
    selectors = []
    for key, values in tags.items():
        condition = f'["{key}"]' if values is True else f'["{key}"~"^({"|".join(values)})$"]'
        selectors.append(f"nwr{condition};")
    query = f"[out:xml][timeout:22][bbox:{bbox}];(" + "".join(selectors) + ");out body;>;out skel qt;"
    endpoints = ("https://overpass.openstreetmap.fr/api/interpreter",
                 "https://overpass.private.coffee/api/interpreter")
    failures = []
    for endpoint in endpoints:
        try:
            response = requests.get(endpoint, params={"data": query}, timeout=(10, 50), headers={
                "User-Agent": "SatelliteToRhino/0.1 (site model; OSM data)",
                "Accept": "application/xml, application/json",
            })
            if not response.ok:
                raise ValueError(f"HTTP {response.status_code}")
            document = ET.fromstring(response.content)
            if document.tag != "osm" or document.find("remark") is not None:
                raise ValueError(document.findtext("remark") or "Unexpected response body")
        except (requests.RequestException, ET.ParseError, ValueError) as exc:
            failures.append(f"{endpoint}: {exc}")
            continue
        source["endpoint"] = endpoint
        meta = document.find("meta")
        if meta is not None and meta.get("osm_base"):
            source["osm_snapshot"] = meta.get("osm_base")
        if not any(child.tag in ("node", "way", "relation") for child in document):
            return [], {**source, "status": "empty"}
        osm = directory / "features.osm"
        osm.write_bytes(response.content)
        try:
            frame = ox.features.features_from_xml(osm, polygon=wgs84, tags=tags)
        except ox._errors.InsufficientResponseError as exc:
            if str(exc).startswith("No matching features"):
                return [], {**source, "status": "empty"}
            raise RuntimeError(f"OpenStreetMap returned an incomplete response: {exc}") from exc
        break
    else:
        raise RuntimeError("OpenStreetMap query failed. Supply local --features. " + "; ".join(failures))
    rows = []
    for identifier, row in frame.iterrows():
        geometry = row.geometry
        props = {key: value for key, value in row.items() if key != "geometry" and isinstance(value, str)}
        kind = feature_kind(geometry, props)
        if kind:
            rows.append((kind, "/".join(str(part) for part in identifier), geometry, props))
    return rows, {**source, "status": "ok" if rows else "empty"}
