# Satellite to Rhino

A Codex Skill and command-line tool for making an editable Rhino site model from a satellite image extent. It builds one-metre terrain terraces, closed building extrusions, green areas, individual trees and mapped water.

这是一个 Codex Skill 和命令行工具。它根据卫星图的地理范围生成可编辑的 Rhino 场地模型，包括 1 米高差台地、封闭建筑挤出体、绿地、已有点位记录的单株树木，以及有测绘记录的水系。

## Install in Codex

**在 Codex 中安装**

Copy the inner `satellite-to-rhino` folder to your Codex `skills` folder so that `skills/satellite-to-rhino/SKILL.md` exists. Open a new chat and use `$satellite-to-rhino` with an image and its map extent. A georeferenced GeoTIFF can supply the extent on its own. For an ordinary screenshot, supply exact bounds or a boundary file.

将仓库内层的 `satellite-to-rhino` 文件夹复制到 Codex 的 `skills` 目录，确认存在 `skills/satellite-to-rhino/SKILL.md`。在新聊天中调用 `$satellite-to-rhino`，提交影像及其地理范围。带坐标的 GeoTIFF 可以直接读取范围，普通截图还需要准确四至或边界文件。

## Run locally

**本地运行**

With Python 3.12, run the following from the repository root, preferably inside a virtual environment.

使用 Python 3.12，在仓库根目录运行以下命令。建议在 Python 虚拟环境中安装依赖。

The builder runs in Python without QGIS, Rhino, or an MCP server. QGIS is optional for drawing a boundary, inspecting GIS layers, or exporting local inputs. The builder handles coordinate transformations, terrain bands, and model generation in Python.

建模脚本在 Python 中运行，无需安装 QGIS、Rhino 或 MCP。可以选用 QGIS 划定边界、查看 GIS 图层或导出本地输入。坐标转换、地形分级和模型生成都由 Python 脚本完成。

```sh
python -m pip install -r satellite-to-rhino/requirements.txt
python satellite-to-rhino/scripts/build_site.py --bbox 2.3569 48.8860 2.3646 48.89165 --output output/paris.3dm
```

The builder reads the generated Rhino file back and writes a companion `.report.json` with the output format, sources, counts, height estimates and the coordinate transformation. See the [workflow](satellite-to-rhino/references/workflow.md) for GeoTIFF, GeoJSON, and offline inputs.

脚本会重新读取生成的 Rhino 文件并校验，同时输出一份 `.report.json`，记录输出版本、数据来源、对象数量、高度估算和坐标转换。GeoTIFF、GeoJSON 和离线输入的用法见[流程说明](satellite-to-rhino/references/workflow.md)。

Run a reproducible example without network access after installing dependencies.

安装依赖后，可离线运行以下可复现示例。

```sh
python examples/synthetic_site.py output/example
```

The example generates its own input files and validates the resulting Rhino model. It operates in a new output folder.

示例会在新建的输出目录中生成输入数据，并校验生成的 Rhino 模型。

## Rhino versions

**Rhino 版本兼容性**

The builder writes Rhino 8 `.3dm` files by default. Add `--rhino-version 7` to write a Rhino 7 file directly. When invoking the Skill, specify “Rhino 7 format” in your request. See the [command example](satellite-to-rhino/references/workflow.md#open-the-model-in-rhino-7).

默认写出 Rhino 8 格式的 `.3dm`。加上 `--rhino-version 7` 可直接生成 Rhino 7 文件。调用 Skill 时，在请求里注明「输出 Rhino 7 格式」即可。参见[命令示例](satellite-to-rhino/references/workflow.md#open-the-model-in-rhino-7)。

## Data and license

**数据与许可证**

The default live sources are OpenStreetMap and Copernicus DEM. Availability and mapping detail vary by site. The one-metre modelling interval describes the terraces. The underlying elevation accuracy depends on the input. Trees are individually mapped points where available, and water geometry shows mapped location and extent.

默认在线数据来自 OpenStreetMap 和 Copernicus DEM，覆盖和详尽程度因地点而异。1 米是模型台地的高差，原始高程的精度取决于输入数据。树木来自已有的单株点位记录，水系几何反映测绘数据中的位置和范围。

The Skill and its original scripts use [MIT](LICENSE). Third-party data retain their own licenses. See [OpenStreetMap attribution](https://www.openstreetmap.org/copyright) and the [Copernicus DEM registry](https://registry.opendata.aws/copernicus-dem/).

Skill 及原创脚本采用 [MIT 许可证](LICENSE)。第三方数据沿用各自的许可证，详见 [OpenStreetMap 署名说明](https://www.openstreetmap.org/copyright)和 [Copernicus DEM 数据登记页](https://registry.opendata.aws/copernicus-dem/)。
