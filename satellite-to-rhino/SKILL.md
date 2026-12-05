---
name: satellite-to-rhino
description: >-
  Generate an editable Rhino .3dm site model with buildings, one-metre terrain terraces, green areas, individually mapped trees, and mapped water. Use when the user supplies a satellite image, geographic boundary, or map extent and wants a Rhino context model.
  根据卫星图、地理边界或地图范围生成可编辑的 Rhino 场地模型，包含建筑、1 米高差台地、绿地、已登记的单株树木和有测绘记录的水系。
---

# Satellite to Rhino

1. Resolve the exact modelling footprint. Accept a georeferenced GeoTIFF, WGS84 west/south/east/north bounds, or a WGS84 polygon GeoJSON. A plain screenshot or a map link with only a centre point does not establish the extent. Ask for the bounds or a boundary file when necessary. Use imagery only for the footprint.

   确定准确的建模范围。接受带坐标的 GeoTIFF、WGS84 西／南／东／北四至或 WGS84 面状 GeoJSON。只有普通截图或地图中心点时，请补充四至或边界文件。影像仅用于确定范围。

2. Run `scripts/build_site.py` with the selected input and a new `--output path.3dm`. Use Python 3.12 with the packages in `requirements.txt`. Get public elevation and OpenStreetMap vectors automatically, or pass user-provided data with `--dem` and/or `--features`. For the CLI and local vector schema, read [workflow.md](references/workflow.md).

   使用 Python 3.12 安装 `requirements.txt` 中的依赖，用选定的输入运行 `scripts/build_site.py`，通过 `--output path.3dm` 指定新文件。可自动获取公开高程和 OpenStreetMap 矢量，也可用 `--dem` 或 `--features` 读取用户提供的数据。命令及本地矢量格式见[流程说明](references/workflow.md)。

3. Inspect the emitted `.report.json`. State which data were available, which heights were estimated, and which items need review. A successful query with zero water, tree, or other features is only evidence of what was mapped. If a required source fails, report the actual failure and use a valid local source if available.

   检查生成的 `.report.json`，说明实际获取的数据、估算的高度和待核对象。查询成功但水系、树木等要素为零，只说明数据源没有返回相应记录。必需数据源获取失败时，说明具体原因，并在有可用本地数据时改用本地数据。

4. Deliver the new model and report. If Rhino 8 is available, open the output and check an overview plus a close-up. If using Rhino MCP, target only the output document or a headless read. Preserve the user's active work. Review layers are hidden by default. Toggle the buildings off as needed to inspect conflicts.

   交付新模型和报告。有 Rhino 8 时，打开输出文件核查全场和局部视图。使用 Rhino MCP 时，只操作输出文件或在后台读取文件，保护用户正在编辑的文档。待核图层默认隐藏，检查冲突时可暂时关闭建筑层。

   Write Rhino 8 by default. For Rhino 7 delivery, pass `--rhino-version 7` to the builder. See the [version example](references/workflow.md#open-the-model-in-rhino-7).

   默认输出 Rhino 8。要交付给 Rhino 7 用户时，给建模脚本传入 `--rhino-version 7`，直接生成 Rhino 7 文件。参见[版本示例](references/workflow.md#open-the-model-in-rhino-7)。

QGIS and desktop Rhino are optional. Use QGIS for input preparation when useful. The Python builder handles geometry and writes the model format directly.

QGIS 和 Rhino 桌面程序均为可选工具。可用 QGIS 准备输入数据，由 Python 脚本处理几何并直接写出模型文件。

The one-metre bands express elevation in the model. Source sampling, accuracy, and vertical reference depend on the elevation product. The model uses editable building extrusions and simplified trees, with no phototextures.

1 米高差用于表达模型中的地形。采样间距、精度和高程基准由所用高程产品决定。模型使用可编辑的建筑挤出体和简化树形，无实景照片贴图。
