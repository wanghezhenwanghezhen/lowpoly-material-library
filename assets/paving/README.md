# 室外铺地与金属收口 · 12 套 PBR

![石材、木板、花砖、砂石和金属在柔光及掠光下的表现](pbr-lighting.jpg)

每套目录含四张可直接取用的 PNG，以及记录毫米周期、纹素密度、UV 轴向、高度解码和逐图 SHA-256 的 `material.json`。[机器可读索引](index.json)

| 材质 ID | 放在哪 | 重复周期 U × V |
|---|---|---|
| stone、stone_edge | 整板、半板、窄界石与侧缘 | 600 × 300 mm |
| wood | 长板、短板与侧裙纵纹，U 顺纤维 | 1200 × 150 mm |
| wood_end | 木板横切端面 | 150 × 75 mm |
| flower_field、flower_border、flower_corner | 场心、双带直边、90° 阳角 | 300 × 300 mm 模数 |
| pebble、pebble_alt、pebble_light | 石子路三种石粒表皮 | 100 × 100 mm |
| bed | 砂床、外露缝底 | 160 × 160 mm |
| metal | 幕墙脚部、折板、端盖 | 400 × 200 mm |

**接线。** 基色使用 sRGB。切线空间法线为 OpenGL +Y；法线、ORM 和高度按数据读取。ORM 红、绿、蓝分别对应微遮蔽、粗糙度、金属度。高度为 16 位单通道，按各自的毫米范围解码，再换算到模型单位。把完整法线和同等强度位移同时用于近景时要检查起伏是否重复。

**铺法。** 整板按 600 × 300 mm 模数排，4 mm 缝对应 596 × 296 mm 净料。半板截取同一物理周期。花砖净面 297 mm，模数内含 3 mm 缝，纹样覆盖净面，缝归基层。按顶视图让直边外侧朝外，角砖从西北角顺时针按 90° 的倍数旋转。镜像会改变接口方向；接异材处需量实体净距与倒角后的可见宽度。

![5×5 花砖四个阳角、直边和场心](flower-5x5.jpg)

**Lowpoly 两色花砖候选。** 对同一套净面和 UV，可换用独立的[场心](motifs-lowpoly/flower_field.png)、[直边](motifs-lowpoly/flower_border.png)和[阳角](motifs-lowpoly/flower_corner.png)基色图。三张均为 192 × 192 px。程序在加骨料前提取花纹覆盖率，再按 4 × 4 样本缩小，保留金色芯线所占的留白。可用 `python lowpoly_flowers.py --check` 对 110,592 个输出纹素复算。保留原 PBR 与实例变换即可进行同机位材质比较。

[拼样四十道接口的采样记录](flower-joins.json)给出了各块角度、纹样端口和边缘色差。[逐材质测量](surface-measurements.json)记录法线对高度的回算、粗糙度范围及周期接边。样张来自固定光照的 GGX 近似。应用到模型后还须检查实际 UV、几何、接缝、相机与目标屏幕尺寸。

**来源及许可。** 以上图像基于固定种子、周期噪声与解析花纹生成。公开版保留 48 张原始贴图和两张原创预览。图像、文档与材质数据适用 CC BY 4.0；生成代码适用 Apache-2.0。署名请使用 lowpoly-material-library contributors，并附仓库地址与修改说明。

使用 Python、NumPy、Pillow 与 SciPy，在独立副本中运行 `python generate.py` 可重建套件，指定 `python generate.py stone` 可生成单套。仓库内的文件指纹标识已发布字节。运行 `python verify.py` 使用 Python 标准库验证现有贴图与布局记录。

安装 Pillow 后运行 `python verify.py --pixels`，可按布局旋转每块砖，从三张花砖基色 PNG 重新采样 40 道相邻边，并与记录的 RGB 平均差逐条比较。
