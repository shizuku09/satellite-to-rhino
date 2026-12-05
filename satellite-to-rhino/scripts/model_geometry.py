"""Construct and verify Rhino site geometry from projected GIS features."""

import math
import re
from collections import Counter

import contourpy
import numpy as np
import rhino3dm as rh
import shapely
from shapely.geometry import Polygon

from site_data import lines, polygons, project


STYLES = {
    "Terrain_1m_Terraces": (147, 148, 143),
    "Buildings_SourceHeight": (213, 211, 205),
    "Buildings_EstimatedHeight": (191, 186, 177),
    "Vegetation_Green_Areas": (112, 156, 104),
    "Vegetation_Official_Boundaries": (58, 102, 70),
    "Vegetation_Trees": (77, 128, 81),
    "Water_Surfaces": (88, 151, 184),
    "Water_Lines": (63, 125, 170),
    "Review_Green_Building_Overlap": (215, 123, 56),
    "Review_Tree_Points": (214, 78, 57),
}


def terrain_contours(x, y, values, site):
    generator = contourpy.contour_generator(x=x, y=y, z=np.ma.masked_invalid(values),
                                            fill_type="OuterOffset")
    bottom = math.floor(np.nanmin(values))
    top = math.floor(np.nanmax(values))
    result = []
    for elevation in range(bottom, top + 1):
        # contourpy uses lower < z <= upper. Offset levels to include the integer base.
        groups, offsets = generator.filled(elevation - 1e-7, elevation + 1 - 1e-7)
        for coordinates, indices in zip(groups, offsets):
            rings = [coordinates[a:b] for a, b in zip(indices[:-1], indices[1:])]
            polygon = shapely.make_valid(Polygon(rings[0], rings[1:]))
            for part in polygons(polygon.intersection(site)):
                result.append((part, elevation))
    merged = shapely.union_all([polygon for polygon, _ in result])
    gap = site.difference(merged).area
    overlap = sum(p.area for p, _ in result) - merged.area
    if gap > 0.01 or overlap > 0.01:
        raise ValueError(f"Terrain bands have {gap:.4f} m² of gaps and {overlap:.4f} m² of overlap.")
    if not result:
        raise ValueError("No terrain bands were produced.")
    return result


def measure(value):
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(m|ft|feet|')?\s*", str(value), re.I)
    if not match:
        return None
    length = float(match[1]) * (0.3048 if (match[2] or "m").lower() in {"ft", "feet", "'"} else 1)
    return length if length > 0 else None


def profile(coords, z=0):
    return rh.PolylineCurve([rh.Point3d(float(x), float(y), float(z)) for x, y in coords])


def extrusion(polygon, lo, hi):
    # Overlay can leave near-coincident vertices that Rhino rejects as zero-length edges.
    p = shapely.orient_polygons(polygon.simplify(1e-6, preserve_topology=True))
    g = rh.Extrusion()
    if not g.SetPathAndUp(rh.Point3d(0, 0, lo), rh.Point3d(0, 0, hi), rh.Vector3d(0, 1, 0)):
        raise ValueError("Could not create an extrusion path.")
    if not g.SetOuterProfile(profile(p.exterior.coords), True):
        raise ValueError("Could not create an exterior profile.")
    for interior in p.interiors:
        if not g.AddInnerProfile(profile(interior.coords)):
            raise ValueError("Could not keep an interior ring.")
    if not g.IsValid or not g.IsSolid:
        raise ValueError("Invalid or open extrusion.")
    return g


def flat_face(polygon, z):
    for face in extrusion(polygon, z - 1, z).ToBrep(False).Faces:
        copy = face.DuplicateFace(False)
        bounds = copy.GetBoundingBox()
        if abs(bounds.Min.Z - z) < 1e-7 and abs(bounds.Max.Z - z) < 1e-7 and copy.IsValid:
            return copy
    raise ValueError("Could not extract a planar face.")


def tree_mesh(x, y, z, height, circumference_cm):
    mesh = rh.Mesh()
    mesh.Vertices.UseDoublePrecisionVertices = True
    trunk = max(0.035, min(0.06 * height, circumference_cm / (200 * math.pi)))
    crown = 0.19 * height
    sides = 12
    rings = [(0, trunk), (0.32, trunk), (0.38, 0.52 * crown),
             (0.56, crown), (0.75, 0.95 * crown), (0.93, 0.48 * crown)]
    for fraction, radius in rings:
        for i in range(sides):
            angle = 2 * math.pi * i / sides
            mesh.Vertices.Add(x + radius * math.cos(angle), y + radius * math.sin(angle), z + fraction * height)
    top = len(mesh.Vertices)
    mesh.Vertices.Add(x, y, z + height)
    bottom = len(mesh.Vertices)
    mesh.Vertices.Add(x, y, z)
    for i in range(sides):
        j = (i + 1) % sides
        mesh.Faces.AddFace(bottom, j, i)
        for ring in range(len(rings) - 1):
            k = ring * sides
            mesh.Faces.AddFace(k + i, k + j, k + j + sides, k + i + sides)
        k = (len(rings) - 1) * sides
        mesh.Faces.AddFace(k + i, k + j, top)
    mesh.Normals.ComputeNormals()
    return mesh


def create_model(site, crs, bands, features, report):
    model = rh.File3dm()
    model.Settings.ModelUnitSystem = rh.UnitSystem.Meters
    model.Settings.ModelAbsoluteTolerance = 0.001
    terrain = [polygon for polygon, _ in bands]
    index = shapely.STRtree(terrain)
    origin_z = min(z for _, z in bands) - 1
    layers = {}
    counts = Counter({name: 0 for name in STYLES})
    expected_z = {}
    for name, rgb in STYLES.items():
        layer = rh.Layer()
        layer.Name, layer.Color, layer.Visible = name, (*rgb, 255), not name.startswith("Review_")
        layers[name] = model.Layers.Add(layer)

    def add(layer, geometry, **metadata):
        if not geometry.IsValid:
            raise ValueError(f"Invalid geometry in {layer}: {metadata}")
        attributes = rh.ObjectAttributes()
        attributes.LayerIndex, attributes.WireDensity = layers[layer], -1
        attributes.Name = str(metadata.get("source_id", layer))
        for key, val in metadata.items():
            attributes.SetUserString(key, str(val))
        identifier = model.Objects.Add(geometry, attributes)
        if not identifier.int:
            raise ValueError(f"Rhino rejected geometry in {layer}: {metadata}")
        bbox = geometry.GetBoundingBox()
        expected_z[identifier] = (layer, bbox.Min.Z, bbox.Max.Z)
        counts[layer] += 1

    for number, (polygon, elevation) in enumerate(bands):
        add("Terrain_1m_Terraces", extrusion(polygon, 0, elevation - origin_z),
            terrace_id=number, elevation_m=elevation)

    groups = {kind: [] for kind in ("building", "green", "tree", "water")}
    for kind, identifier, geometry, tags in features:
        local = shapely.make_valid(shapely.force_2d(project(geometry, 4326, crs))).intersection(site)
        if not local.is_empty:
            groups[kind].append((identifier, local, tags))

    def building_height(tags):
        height = measure(tags.get("height"))
        if height:
            return height, "reported_height"
        levels = measure(tags.get("building:levels"))
        if levels:
            return 3 * levels, "levels_x_3m"
        return None, None

    known = [building_height(tags)[0] for _, p, tags in groups["building"] if p.area > 0]
    known = [value for value in known if value is not None]
    fill = sum(known) / len(known) if known else 10
    height_sources = Counter()
    footprints = []
    for identifier, geometry, tags in groups["building"]:
        height, basis = building_height(tags)
        height, basis = (height, basis) if height else (fill, "area_mean" if known else "illustrative_10m")
        layer = "Buildings_SourceHeight" if basis == "reported_height" else "Buildings_EstimatedHeight"
        for p in polygons(geometry):
            elevations = [bands[i][1] for i in index.query(p) if p.intersection(terrain[i]).area > 1e-8]
            if not elevations:
                raise ValueError(f"Building {identifier} has no contributing terrain band.")
            add(layer, extrusion(p, min(elevations) - origin_z, max(elevations) + height - origin_z),
                source_id=identifier, height_m=height, height_source=basis, plan_area_m2=p.area)
            footprints.append(p)
            height_sources[basis] += 1
    buildings = shapely.union_all(footprints)
    greens = shapely.union_all([p for _, g, _ in groups["green"] for p in polygons(g)])
    free, conflict = greens.difference(buildings), greens.intersection(buildings)
    water = shapely.union_all([p for _, g, _ in groups["water"] for p in polygons(g)])
    area = Counter()
    for i, (band, elevation) in enumerate(bands):
        for layer, coverage, offset in [
            ("Vegetation_Green_Areas", free, .005),
            ("Review_Green_Building_Overlap", conflict, .005),
            ("Water_Surfaces", water, .015),
        ]:
            for p in polygons(coverage.intersection(band)):
                add(layer, flat_face(p, elevation - origin_z + offset),
                    terrace_id=i, elevation_m=elevation, plan_area_m2=p.area)
                area[layer] += p.area
    for layer, kind, offset in [("Vegetation_Official_Boundaries", "green", .010),
                                ("Water_Lines", "water", .020)]:
        for identifier, geometry, _ in groups[kind]:
            line_features = [p.boundary for p in polygons(geometry)] if kind == "green" else [geometry]
            for g in line_features:
                for i in index.query(g):
                    band, z = bands[i]
                    for line in lines(g.intersection(band)):
                        add(layer, profile(line.coords, z - origin_z + offset),
                            source_id=identifier, terrace_id=i, elevation_m=z)

    estimated_trees = 0
    duplicate_edge_locations = 0
    for identifier, p, tags in groups["tree"]:
        if p.geom_type != "Point":
            continue
        candidates = index.query(p, predicate="intersects")
        if not len(candidates):
            raise ValueError(f"Tree {identifier} has no supporting terrain band.")
        duplicate_edge_locations += len(candidates) > 1
        band_id = max(candidates, key=lambda i: (bands[i][1], -i))
        elevation = bands[band_id][1]
        z = elevation - origin_z
        height = measure(tags.get("height"))
        meta = dict(source_id=identifier, terrace_id=band_id, elevation_m=elevation,
                    height_m=height or 6, height_source="reported_height" if height else "illustrative_6m")
        if buildings.covers(p):
            add("Review_Tree_Points", rh.Point(rh.Point3d(p.x, p.y, z)), **meta)
        else:
            estimated_trees += height is None
            circumference = measure(tags.get("circumference_cm"))
            if circumference is None:
                circumference = 100 * (measure(tags.get("circumference")) or 0)
            mesh = tree_mesh(p.x, p.y, z, height or 6, circumference)
            if not mesh.IsClosed:
                raise ValueError(f"Tree {identifier} is open.")
            add("Vegetation_Trees", mesh, **meta)

    for layer, target in (("Vegetation_Green_Areas", free), ("Review_Green_Building_Overlap", conflict),
                          ("Water_Surfaces", water)):
        if abs(area[layer] - target.area) > 0.01:
            raise ValueError(f"Area changed during clipping for {layer}.")
    report.update(
        counts=counts, input_feature_counts={kind: len(rows) for kind, rows in groups.items()},
        areas_m2=area, building_height_sources=height_sources,
        building_fallback_height_m=fill, trees_with_estimated_height=estimated_trees,
        trees_on_band_boundaries=duplicate_edge_locations, horizontal_crs_wkt=crs.to_wkt(),
        local_origin_projected_m=[0, 0, origin_z],
        coordinate_rule="Local AEQD X/Y are Rhino X/Y. Source DEM Z = Rhino Z + local origin Z.",
    )
    for key in ("horizontal_crs_wkt", "coordinate_rule", "local_origin_projected_m", "sources"):
        model.Strings[key] = str(report[key])
    return model, expected_z


def verify_file(path, expected, version):
    if rh.File3dm.ReadArchiveVersion(str(path)) != version * 10:
        raise ValueError(f"The saved archive does not match Rhino {version} format.")
    saved = rh.File3dm.Read(str(path))
    if saved is None or saved.Settings.ModelUnitSystem != rh.UnitSystem.Meters or len(saved.Objects) != len(expected):
        raise ValueError("The saved Rhino model could not be read or its object inventory changed.")
    for obj in saved.Objects:
        layer, lo, hi = expected[obj.Attributes.Id]
        geometry = obj.Geometry
        bbox = geometry.GetBoundingBox()
        info = saved.Layers[obj.Attributes.LayerIndex]
        if (not geometry.IsValid or info.Name != layer or info.Visible == layer.startswith("Review_")
                or abs(bbox.Min.Z - lo) > 1e-5 or abs(bbox.Max.Z - hi) > 1e-5):
            raise ValueError(f"Saved object differs from its validated state: {obj.Attributes.Name}")
        if isinstance(geometry, rh.Extrusion) and not geometry.IsSolid:
            raise ValueError(f"Saved extrusion is open: {obj.Attributes.Name}")
        if layer == "Vegetation_Trees" and not geometry.IsClosed:
            raise ValueError(f"Saved tree mesh is open: {obj.Attributes.Name}")
