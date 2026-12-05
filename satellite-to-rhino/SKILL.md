---
name: satellite-to-rhino
description: Generate an editable Rhino .3dm site model with buildings, one-metre terrain terraces, green areas, individually mapped trees, and mapped water. Use when the user supplies a satellite image, geographic boundary, or map extent and wants a Rhino context model.
---

# Satellite to Rhino

1. Resolve the exact modelling footprint. Accept a georeferenced GeoTIFF, WGS84 west/south/east/north bounds, or a WGS84 polygon GeoJSON. A plain screenshot or a map link with only a centre point does not establish the extent. Ask for the bounds or a boundary file when necessary. Use imagery only for the footprint.
2. Run `scripts/build_site.py` with the selected input and a new `--output path.3dm`. Use Python 3.12 with the packages in `requirements.txt`. Get public elevation and OpenStreetMap vectors automatically, or pass user-provided data with `--dem` and/or `--features`. For the CLI and local vector schema, read [workflow.md](references/workflow.md).
3. Inspect the emitted `.report.json`. State which data were available, which heights were estimated, and which items need review. A successful query with zero water, tree, or other features is only evidence of what was mapped. If a required source fails, report the actual failure and use a valid local source if available.
4. Deliver the new model and report. If Rhino 8 is available, open the output and check an overview plus a close-up. If using Rhino MCP, target only the output document or a headless read. Preserve the user's active work. Review layers are hidden by default. Toggle the buildings off as needed to inspect conflicts.

The one-metre bands express elevation in the model. Source sampling, accuracy, and vertical reference depend on the elevation product. The model uses editable building extrusions and simplified trees, with no phototextures.
