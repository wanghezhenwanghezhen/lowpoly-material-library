# 许可和来源

署名使用 **lowpoly-material-library contributors**。引用时附材质 ID、[原库地址](https://github.com/wanghezhenwanghezhen/lowpoly-material-library)、相应许可和修改说明。例如「M-009 跑缝低反差铺砖，lowpoly-material-library contributors，CC BY 4.0，已调整粗糙度及底色」。

| 文件范围 | 来源和权利范围 | 许可 |
|---|---|---|
| `assets/grass/scripts/*.py`、`assets/grass/three-grass.mjs`、`assets/grass/demo.html` | 项目原创的草域及叶网格生成、双层显示、三角投影和草底剖面检查代码。Three.js 由运行端提供 | [Apache-2.0](LICENSE) |
| `assets/grass/` 的原创 JSON、PPM、PNG、WebP 与文档 | 原创叶型模板、功能规则、合成小地块与色样、剖面练习、实际网格图版。外部材质清单登记链接和 SHA | [CC BY 4.0](LICENSES/CC-BY-4.0.txt) |
| 草底清单指向的两套 Poly Haven 扫描材质 | Charlotte Baglioni 的 Leafy Grass 与 Withered Grass，均为 2 米幅宽；原始贴图由 Poly Haven 分发 | [原作者素材许可 CC0](https://polyhaven.com/license) · [两套原始来源](assets/grass/texture-sources.json) |
| `assets/water/` 下的 JavaScript 模块、着色器和演示代码 | 项目独立编写的水面效果和程序试池，Three.js 由使用者提供 | [Apache-2.0](LICENSE) |
| `assets/water/` 下的原创文档、JSON、图像或动画 | 本项目的水面接口、参数、测量结果及程序试池渲染；[水面试池说明](assets/water/README.md) | [CC BY 4.0](LICENSES/CC-BY-4.0.txt) |
| `assets/hardscape/*.py` | 原创铺地图案、石粒分布、PBR 生成与检查程序 | [Apache-2.0](LICENSE) |
| `assets/hardscape/` 的图像、JSON 与文档 | 原创程序生成的铺地纹样、四通道资料、试样和目录 | [CC BY 4.0](LICENSES/CC-BY-4.0.txt) |
| `assets/directory/r03-frames.js` 中的试片 | R03 配方在固定机位和中性灯光下生成的 480 张 WebP 试片 | [CC BY 4.0](LICENSES/CC-BY-4.0.txt) |
| `tools/*.py` | 为本库编写的检索、校验、程序制图、GLB 建模和渲染代码 | [Apache-2.0](LICENSE) |
| `assets/paving/*.py` | 项目铺地套件的程序制图与验证代码 | [Apache-2.0](LICENSE) |
| `contracts/paving/**/*.py` | 铺地材质接缝、图像剖面和版本检查程序，以及可重复的合成测试 | [Apache-2.0](LICENSE) |
| `contracts/paving/` 中的 Markdown 与 JSON | 原创材质交接规范和合成数据 | [CC BY 4.0](LICENSES/CC-BY-4.0.txt) |
| `catalog/r03.json`、`catalog/r04.json`、`materials/*/index.json` | 项目编写的材质资料和分类。保留拟合起点、技术描述、试配及已定义的语义槽 | [CC BY 4.0](LICENSES/CC-BY-4.0.txt) |
| `assets/r04/three-r185-offline.js` | Three.js Authors 的离线渲染库 | [MIT 许可原文](assets/r04/THREE-MIT-LICENSE.txt) |
| `assets/r04/` 的项目预览代码与原创合成试片 | 预览由本库的 R04 材质参数和候选色槽生成 | 预览程序 [Apache-2.0](LICENSE)，试片、色值及说明 [CC BY 4.0](LICENSES/CC-BY-4.0.txt) |
| `assets/paving/` 中的 PNG、JPG、JSON 及说明 | 项目按固定种子、周期函数和解析花纹制作的贴图、图版、布局及测量资料，见[套件说明](assets/paving/README.md) | [CC BY 4.0](LICENSES/CC-BY-4.0.txt) |
| `examples/` 的 PNG、GLB 及指纹 | 由库内脚本从数字参数生成的试件、贴图、示意图及渲染图 | [CC BY 4.0](LICENSES/CC-BY-4.0.txt) |
| 各级 Markdown 文档 | 项目原创说明 | [CC BY 4.0](LICENSES/CC-BY-4.0.txt) |

R03 公开目录从 SHA-256 为 `779c6289b205d27680be1234b4adbd53eb5cc39a477664a37f89d1c4aba64933` 的审阅版本导出。发布整理时，将 120 个独立配方包与核心记录比对，并逐一核对其 360 个试色记录。室外分类是本库按适用部件做的编辑选择。归档中的参考影像、参考图坐标、检测结果和离线引擎不参与本库分发。

R04 数据由室内和物件两份 2026-12-10 审阅包导出。源 ZIP 的 SHA-256 分别为 `6dc978adf1449541aefb5c2ecc441bd662a72bc197b498a1c27f0fff686a5eb4` 与 `aff10b6577aa22ca7c14c89a4ec48f465a6b3f5807dfc8e48caf37b65c5d878b`。公开目录包含原创配方、按部件分类、纹理通道说明和 720 套试配。

Apache 和 Creative Commons 许可文件为发布机构提供的原文，适用各自的文本说明。Python、Pillow、NumPy、SciPy 与 Blender 是用户自行安装的工具。[Apache 官方文本](https://www.apache.org/licenses/LICENSE-2.0.txt) · [CC BY 4.0 官方文本](https://creativecommons.org/licenses/by/4.0/legalcode.txt)
