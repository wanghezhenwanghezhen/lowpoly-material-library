# 跑缝砖、顺纹木与波纹砂

[三块试件](outdoor-samples.glb)共用一块方形板的网格和 UV，依次套用 M-009、M-012、M-024 的第一套主色和粗糙度起点。三张板的左右次序与下图一致。

![同机位的三个试片及三套主色](swatches.png)

生成器用错行矩形生成砖缝，用扰动的定向波生成纵向木纤维，用平滑周期波生成砂面。每块试件生成一张 128 × 128 的高度、切线空间法线和粗糙度图。高度及粗糙度按线性单通道读取；roughness 贴图编码最终粗糙度，GLB 的 roughnessFactor 设为 1。三个介质都取金属度 0。示意高度只有归一化相对值，毫米周期应按目标模型另定。示例中的三套新图案可与有物理周期的[铺地贴图](../assets/paving/README.md)分别使用。

下列命令须在仓库根目录运行。安装 Pillow 10 或更高版本后，生成器可写到任意空目录，输出九张贴图、一个 GLB 及一张程序光照示意图。

```sh
python -m pip install Pillow
python tools/build_samples.py --output rebuilt
```

用 Blender 可另外渲染 GLB，脚本会核对载入的三个网格和每个材质的法线、粗糙度接线，然后用相同正交机位、面光源和 Cycles CPU 渲染。末尾参数指定输出位置。

```sh
blender --background --factory-startup --python-exit-code 1 --python tools/render_blender.py -- rebuilt/studio.png
```

发布样张使用 Blender 5.2.1、AgX、24 采样，大小为 900 × 380。导入检查覆盖三个试件及其六个材质输入。Pillow 13.0.0 下的独立重建与发布版 11 个程序化文件的 SHA-256 均一致。渲染像素可能随 Blender、降噪器及平台而变化。[发布文件指纹](sha256.json)
