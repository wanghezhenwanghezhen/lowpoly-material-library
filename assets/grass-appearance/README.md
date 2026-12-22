# 草地配色与压痕 · 1.0.0

用浏览器打开 [index.html](index.html)，先改左上角的原色，再点选任意一组配色。选择「动态绒草」后拖动时间和风力滑块，可观察合成草样。网页内嵌与 [JS 模块](grass-appearance.mjs) 一致的源码，可离线使用。示意图用二维几何表达叶形与受压关系，色块提供材质色号。

## 从原色计算

```js
import {palette, contact, pressureAt, windAt} from './grass-appearance.mjs';

const sample = palette('#8FCE92', 2, 0);
console.log(sample.hex, sample.clipped);  // #A3C89D false

const weight = contact(0.2);
const pressure = pressureAt(1.8, weight);
const sway = windAt(1, 2, 3, 0.95, pressure);
```

传入受光前的 sRGB 色号 `#RRGGBB`，按下表选索引。表中各列共用同一输入 `#8FCE92`。

| 草地方案 | 0 春天 | 1 傍晚 | 2 秋天 |
| --- | --- | --- | --- |
| 0 部分烘焙 | #8FCE92 | #AEB7DA | #CFCF91 |
| 1 假草 | #85C389 | #A3ABCF | #C3C487 |
| 2 Lowpoly | #A3C89D | #BDC6D4 | #C9C19F |
| 3 写实扫描 | #83B47A | #96A7C0 | #B5AA7C |
| 4 动态绒草 | #8EB776 | #92B1C3 | #B89E78 |

所有地块、草底、短草和草丛各用自己的原色。对每份原色只计算一次 `HSV(原色) + [HSV(所选春天色) − HSV(部分烘焙春天色)] + delta[时相]`，避免重复叠加。H 用整圈作单位，取模到 [0, 1)。返回的 `hsv` 保留限幅前的 S 和 V，`rgb` 为限幅后 0 至 1 的 sRGB 分量，`hex` 为 8 位色号。多个输入在限幅和取整前保持相对色差。若 `clipped` 为真，应复核极亮或低饱和度样本。无彩色按色相 0 处理。进入线性渲染流程时先解码 sRGB，再叠加纹理与光照。

## 压草与风场

1. 量草根到球心扫过的地面线段的最短距离，除以正的接触半径，传给 `contact(distanceRatio, force = 1, maskByte = 255)`。力度取 0 至 1，支持面遮罩小于 40 的字节值会被排除。半径内侧 40% 为满压区，外圈平滑衰减。
2. 每个受压位置独立记录权重、滚动方向及最后接触时间。只在接触范围内刷新，重复接触时跳过比当前强度低 0.035 以上的弱触点，其余取较大权重。离开后将经过秒数传给 `pressureAt(ageSeconds, weight)`。保持 1.4 秒后，以 5/3 秒完成平滑回弹。结果按 8 位压力纹理量化。
3. `windAt(x, z, seconds, speed, pressure)` 的 x、z 用世界米制坐标，时间为秒，风力为非负无量纲值。结果为水平位移分量，周期 60 秒，风摆增益 2。函数内已乘 `1 − 0.84 × pressure`。风力调为零时，压草仍可独立工作。
4. 以叶根到叶尖归一化高度 f 给风和倒伏位移乘 `f × (0.42 + 0.58 × f)`，根部固定。满压时沿球路方向倒伏 0.144 米，叶高乘 `1 − 0.80 × pressure`。实施时保留原有湿度、静态倾角与边缘遮罩。

运行 `node test.mjs` 检查 15 个锚色、相对偏移、输入边界、风摆周期、回弹和离线页内嵌版本。修改模块时，同步更新页面中内嵌的相同模块段。
