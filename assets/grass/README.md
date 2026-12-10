# 从草域生成五种草丛

草域编译器把原始支持三角、排除区、真实纹理的取色范围和种子绑定到草根。模块编译器从这些根点生成湿岸挺叶、岸后过渡、低剪密铺、干生细叶和疏斑五类网格。每种草丛由多个生长点和带折脊、卷曲或剪切端的叶片组成。下面各取合成地块中的一丛，用同一正交投影和比例绘制其实际三角。

![同尺度的五类程序草丛](modules.png)

功能草丛之间另有一层厘米级短叶，沿同一草域的净面生成，空出保留疏斑与草丛核心。下面从同一相机依次只开功能草丛、只开细叶和同时开启两层，草底未参与绘制。

![同一机位的两张草叶网格开关](layers.webp)

## 重建示例

使用 Python 3.10+、Pillow 10.1+、Shapely 2，在此目录运行。示例用自带的合成色样。将生成文件放在单独的输出目录，保留输入的草域和位置种子。

```sh
python scripts/grass_domains.py examples/grass-modules-input.json --out demo-domain.json
python scripts/grass_modules.py demo-domain.json --out demo-mesh
python scripts/grass_modules.py demo-domain.json --check demo-mesh
python scripts/grass_sward.py demo-domain.json demo-mesh/grass-modules.json --out demo-mesh
python scripts/grass_sward.py demo-domain.json demo-mesh/grass-modules.json --check demo-mesh
python scripts/preview_modules.py demo-mesh/grass-modules.json demo-preview.png
python scripts/check_grass_section.py examples/grass-sections.json
```

合成场地两块草域共 131 处宏锚，生成 4,238 片叶和 63,512 个三角。网格二进制的 SHA-256 为 `2006277f1b54c6eb188f7f06d38d1c653eace3196b4dc94b5331ae40da54b759`。其中湿岸、岸后、低剪、干生与疏斑依次分到 18、27、34、27、25 个宏锚。单次编译还会写出叶片 ID、微簇、根的支持面、材质色锚及实际顶点和索引范围。

同一夹具的短叶网格有 531,672 个三角，SHA-256 为 `e4cce9716c31d04cfefb8889fb40bce2483e46c594276e27e6ed084ed54040f9`。将两种网格输出在同一个 `demo-mesh` 目录后，运行 `python -m http.server 8000`，打开 [demo.html](demo.html) 的本机服务页面切换两层。页面默认加载 Three.js r185，也可用 `demo.html?three=./three.module.js` 指定自己提供的等版模块与其相邻依赖。

[Three.js 接入模块](three-grass.mjs)核对配套网格、草域与 SHA 后创建两层。用 `setLayerVisible("sward", false)` 保留宏丛；也可用 `setModuleVisible(layer, domain, module, visible)` 分别查看某一功能区。450×320 的合成试场中，相比只开宏丛，加上细叶改变 57,067 个像素；开关恢复后逐像素相同。[WebGL2 记录](toggle-sample.json)

## 接入模型

米制 +Z 上轴，颜色采用线性 sRGB。`grass-modules.json` 记录配套二进制的字节偏移及数组长度。渲染端读取 `position`、`color`、`uv`、`heightT` 和 Uint32 `index`，计算法线并绑定顶点色。宏锚可作为位置标签；显示时使用生成后的叶网格。五种模块的米制尺寸和密度可在[功能规则](assets/grass-modules-r2/module-rules.json)中调整，七种叶形的源顶点和三角序列见[叶型模板](assets/grass-modules-r2/leaf-prefabs.json)。

草顶保留已有支持标高，根毡和表土向下分层。剖面检查器读取两个端点间每层实际的两个三角，对照源顶高、各层厚度、相邻顶高和外法线。示例中的自然裸边有 56–63 mm 可见落差；另两段的石框高过草顶，其中一段在诊断视图切开。真实场地需要从实际网格抽取采样边与邻面，并用固定机位和对象 ID 检查正常视图与剖面视图。[独立剖面练习](examples/grass-sections.json)

项目可以使用自己的草底纹理。两个可选的 Poly Haven 草底来源均由 Charlotte Baglioni 制作，原始幅宽 2 米，提供基色、OpenGL 法线和 ARM。链接与 SHA-256 见[纹理清单](texture-sources.json)。这些外部贴图由作者以 CC0 发布；本示例只附作者与来源记录。[Leafy Grass](https://polyhaven.com/a/leafy_grass) · [Withered Grass](https://polyhaven.com/a/withered_grass) · [来源许可](https://polyhaven.com/license)

代码按 Apache-2.0 发布。原创模板、规则、示例和图版按 CC BY 4.0 发布，署名 lowpoly-material-library contributors。[许可和来源](../../ATTRIBUTION.md)
