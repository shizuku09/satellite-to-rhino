# Satellite to Rhino

A Codex Skill and command-line tool for making an editable Rhino site model from a satellite image extent. It builds one-metre terrain terraces, closed building extrusions, green areas, individual trees and mapped water.

## Install in Codex

Copy the inner `satellite-to-rhino` folder to your Codex `skills` folder so that `skills/satellite-to-rhino/SKILL.md` exists. Open a new chat and use `$satellite-to-rhino` with an image and its map extent. A georeferenced GeoTIFF can supply the extent on its own. For an ordinary screenshot, supply exact bounds or a boundary file.

## Run locally

With Python 3.12, run the following from the repository root, preferably inside a virtual environment.

```sh
python -m pip install -r satellite-to-rhino/requirements.txt
python satellite-to-rhino/scripts/build_site.py --bbox 2.3569 48.8860 2.3646 48.89165 --output output/paris.3dm
```

The builder reads the generated Rhino file back and writes a companion `.report.json` with sources, counts, height estimates and the coordinate transformation. Rhino 8 can open the result. See the [workflow](satellite-to-rhino/references/workflow.md) for GeoTIFF, GeoJSON, and offline inputs.

Run a reproducible example without network access after installing dependencies.

```sh
python examples/synthetic_site.py output/example
```

The example generates its own input files and validates the resulting Rhino model. It operates in a new output folder.

## Data and license

The default live sources are OpenStreetMap and Copernicus DEM. Availability and mapping detail vary by site. The one-metre modelling interval describes the terraces. The underlying elevation accuracy depends on the input. Trees are individually mapped points where available, and water geometry shows mapped location and extent.

The Skill and its original scripts use [MIT](LICENSE). Third-party data retain their own licenses. See [OpenStreetMap attribution](https://www.openstreetmap.org/copyright) and the [Copernicus DEM registry](https://registry.opendata.aws/copernicus-dem/).
