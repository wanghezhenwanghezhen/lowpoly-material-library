# Lowpoly Material Library

可复用的低多边形材质库。制作室外地面时，可直接取用带毫米周期的 PBR 贴图。为屋面、门窗或植被寻找材质表现时，可按部件查 R03 配方，先试粗糙度，再试对应色槽。

![同一布光下的跑缝砖、顺纹木和波纹砂，左至右](examples/studio.png)

图中三个试件来自同一份 glTF，使用各自的法线、粗糙度和第一套主色，在 Blender Cycles 中渲染。[下载三块试件](examples/outdoor-samples.glb) · [查看三套配色](examples/swatches.png)

## 从哪里开始

草地可从已有支持面、色锚和种子生成五种实际叶网格。合成地块含湿岸、岸后过渡、低剪、干生细叶和疏斑，附草毡与土层三角剖面练习。[查看同尺度草丛与可运行示例](assets/grass/README.md)

池水可以用 Three.js WebGL2 运行可编辑的水面表现。在地图实际水面上先采集不透明池底的颜色、深度和水面轮廓，再按米制坐标计算折射、吸收和波纹。同一视角可切换原始、写实、Lowpoly 三种表现。[水面模块、参数和试池](assets/water/README.md)

硬质铺地已扩展到 175 项。140 套新增 PBR 包括花砖、地砖、导向与提示盲道、沙砾、嵌铺鹅卵石和石板。每套提供米制周期与四张贴图。[看全部新增铺地缩略图](assets/hardscape/lookbook.md) · [材质规格与接线](assets/hardscape/README.md)

铺地设计与渲染可以共用[铺地材质交接规范](contracts/paving/references/paving-material-review.md)。在仓库根目录运行 `python contracts/paving/scripts/paving_material_review.py verify-contract` 即可读回版本与文件指纹。需要复核目标实帧时，按规范分别提供邻地、人视与地图机位的输入，对照同一块石材的顶面、侧面和普通灰缝。

| 需要 | 内容 |
|---|---|
| 批量选择花砖、盲道、沙砾、卵石或石板 | [新增 140 套硬质铺地](assets/hardscape/lookbook.md)，可用 `python tools/catalog.py --group hardscape` 检索新旧共 175 项。 |
| 在模型上铺石板、木板、花砖或砂石 | [12 套室外 PBR](assets/paving/README.md)，共 48 张贴图，附 UV 方向、物理周期、收口拼样及验证工具。 |
| 对比写实花砖与 Lowpoly 花砖 | [3 张两色基色图](assets/paving/motifs-lowpoly/)，与写实场心、直边和阳角共用 UV；[复算程序](assets/paving/lowpoly_flowers.py)按花纹覆盖率取样。 |
| 为室外部件选材 | [91 个室外候选](materials/outdoor/index.json)，按屋面 16、外墙 21、道路及铺地 18、地形 16、植被 8、水体 5、户外设施 7 项编组。 |
| 检索所有候选和试色 | [R03 总目录](catalog/r03.json)，共 120 个材质候选，每个有三个试色方案。其余 29 个候选保留在总目录，可按 ID 查用。 |
| 查室内和物件专类 | [室内](materials/indoor/index.json)与[物件](materials/objects/index.json)的独立索引已预留，当前收录数均为 0。 |

## 取一个材质

在仓库根目录使用 Python 3.10 或更高版本。

```sh
python tools/catalog.py --group paving
python tools/catalog.py M-009
python tools/catalog.py M-009 --palette 2
```

M-009 是半砖错行的低反差铺砖。起始粗糙度为 0.76，建议试验区间为 0.60–0.90，金属度为 0。第二套试色给出旧玫瑰色 `#B68182`，应用到 `baseColor`。需先用模型单位确定砖长、砖宽和缝宽，再按目标相机距离检查细缝是否还能读清。

每条记录包含材质类、数值起点、粗糙度区间、表面机制及三个调色方案。颜色以 sRGB 十六进制值存储，应用槽见 `application`。17 项有多个语义槽，分别给出灰缝、图案、边框或泡沫等选色。各试色按建议试验顺序排列。亮窗等记录可把发光色作为主槽。M-023 的 `roughness_proxy` 是自定义浅水着色器的代理量，使用时需另行提供水深、岸线和坐标约定。

R03 的数值来自设计推断，色板为候选试配。配方记录中的色值、物理材质类及参数无法单独还原模型几何、贴图图案或灯光。12 套 PBR 贴图有独立的资产编号和测量记录；关联到具体工程时，应保存目标模型、槽位、UV 比例和同机位试帧。

## 验证与重建

```sh
python tools/verify.py
python assets/paving/verify.py
```

第一条命令使用 Python 标准库检查 R03 编号、数值区间、试色槽、室外分类及示例文件指纹，逐字节比较 GLB 内的贴图与独立 PNG，并核对水面源码、试池、已记录的控件测量和 18 帧预览。第二条验证 12 套 PBR 套件。重建独立示例的方法见[试件说明](examples/README.md)。

## 许可

代码使用 Apache-2.0。项目原创材质资料、贴图、示例模型、图片和文档使用 CC BY 4.0。署名为 `lowpoly-material-library contributors`，引用时附本仓库和许可链接，并说明所作修改。[逐类许可与来源](ATTRIBUTION.md)
