# Run the site builder

**运行场地建模脚本**

Use Python 3.12. From the skill directory:

使用 Python 3.12，在 Skill 目录中运行以下命令。

```sh
python -m pip install -r requirements.txt
python scripts/build_site.py --bbox 2.3569 48.8860 2.3646 48.89165 --output site.3dm
```

Use exactly one input: `--bbox WEST SOUTH EAST NORTH` in WGS84, `--boundary area.geojson` for an RFC 7946 Polygon/MultiPolygon, or `--image image.tif` for the footprint of a GeoTIFF with a valid CRS and affine transform. For a regular screenshot, translate the confirmed map extent into `--bbox` or `--boundary`. Areas crossing the antimeridian can be processed in two separate runs.

三种范围输入任选一种。`--bbox WEST SOUTH EAST NORTH` 接收 WGS84 西／南／东／北四至。`--boundary area.geojson` 接收符合 RFC 7946 的 Polygon 或 MultiPolygon。`--image image.tif` 从具有有效坐标参考系和仿射变换的 GeoTIFF 读取覆盖范围。普通截图需先确认地图范围，再通过 `--bbox` 或 `--boundary` 传入。跨越 180° 经线的范围可拆成两次运行。

The public-data workflow sends the geographic extent to an Overpass service and reads the relevant blocks of public Copernicus DEM tiles from AWS. Image pixels are kept local. The online workflow uses no GIS service credential. Use a local raster with `--dem elevation.tif` when public elevation is unavailable or you have a better survey. Supply elevations in metres with a defined CRS and coverage extending slightly past the site.

在线流程将地理范围发送给 Overpass 服务，并从 AWS 读取公开 Copernicus DEM 瓦片中所需的数据块。影像像素保留在本地，在线流程无需 GIS 服务凭据。公开高程不可用或已有更好的测绘数据时，可用 `--dem elevation.tif` 读取本地栅格。高程单位须为米，栅格须有明确的坐标参考系，且覆盖范围略大于场地边界。

QGIS is optional. It can help you draw and export a boundary as WGS84 GeoJSON, inspect source layers, or prepare local inputs. The builder performs clipping, reprojection, and elevation banding in Python.

QGIS 为可选工具。你可以用它划定范围并导出 WGS84 GeoJSON、检查源图层或准备本地输入。裁切、重投影和高程分级由 Python 脚本完成。

`--features features.geojson` replaces the online vector query with a WGS84 FeatureCollection. Each feature needs `properties.kind` and can include `source_id`.

`--features features.geojson` 可用本地 WGS84 FeatureCollection 替代在线矢量查询。每个要素须有 `properties.kind`，也可附带 `source_id`。

| Kind<br>类型 | Geometry<br>几何 | Optional properties<br>可选属性 |
| --- | --- | --- |
| `building`<br>建筑 | Polygon or MultiPolygon<br>多边形或多面 | `height` in metres, or `building:levels`<br>高度（米）或楼层数 |
| `green`<br>绿地 | Polygon or MultiPolygon<br>多边形或多面 | |
| `tree`<br>树木 | Point<br>点 | `height` in metres, `circumference_cm`<br>树高（米）、树干周长（厘米） |
| `water`<br>水系 | Polygon, MultiPolygon, LineString, or MultiLineString<br>多边形、多面、线或多线 | |

The output report includes the local projection, vertical offset, data sources, per-layer counts and modelling assumptions. Estimated building heights and conflicts have separate layers. Tree crowns are illustrative. Green polygons describe mapped boundaries. Water areas and linear water features follow the terrain representation for visual context. They do not encode flood surfaces or measured water levels.

输出报告记录局部投影、竖向偏移、数据来源、各图层对象数量与建模假设。估算高度的建筑和待核冲突分别放在专用图层。树冠采用示意几何，绿地面表达已登记的边界。水域面和水线贴合模型地形，用于表达场地背景，无实测水位或洪水淹没标高。

See [OpenStreetMap attribution](https://www.openstreetmap.org/copyright) and [Copernicus DEM](https://registry.opendata.aws/copernicus-dem/) before redistributing independently obtained datasets or generated assets.

再发布单独获取的数据或生成的成果前，请查看 [OpenStreetMap 署名说明](https://www.openstreetmap.org/copyright)和 [Copernicus DEM 数据许可](https://registry.opendata.aws/copernicus-dem/)。

## Open the model in Rhino 7

**用 Rhino 7 打开模型**

The builder writes Rhino 8 files by default. Add `--rhino-version 7` to produce a Rhino 7 `.3dm` directly. The builder verifies the archive format before publishing the output and records the selected version in the report.

脚本默认写出 Rhino 8 文件。加上 `--rhino-version 7` 可直接生成 Rhino 7 格式的 `.3dm`。脚本会在交付文件前核对归档格式，并在报告中记录所选版本。

```sh
python scripts/build_site.py --bbox 2.3569 48.8860 2.3646 48.89165 --rhino-version 7 --output site-rhino7.3dm
```

The offline example checks Rhino 7 and Rhino 8 archives (70 and 80) with matching geometry inventories. These checks use the file library. The Rhino 7 desktop application was outside the verification environment.

离线示例核对 Rhino 7 和 Rhino 8 两种文件的归档版本号（70 和 80），并检查两者的几何对象统计一致。这些检查通过文件库完成，验证环境不包含 Rhino 7 桌面程序。

For a Rhino 8 file you already have, you can still use **File → Save As → Rhino 7 3D Models** in Rhino 8 to make a compatible copy. [McNeel documentation](https://docs.mcneel.com/rhino/8/help/en-us/fileio/rhino_3dm_import_export.htm)

已有的 Rhino 8 文件仍可在 Rhino 8 中通过 **文件 → 另存为 → Rhino 7 3D 模型** 生成兼容副本。 [McNeel 官方文档](https://docs.mcneel.com/rhino/8/help/en-us/fileio/rhino_3dm_import_export.htm)
