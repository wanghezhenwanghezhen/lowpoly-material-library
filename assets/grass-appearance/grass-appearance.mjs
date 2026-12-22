// grass-appearance/1.0.0 — linear lighting is applied after this sRGB material step.
export const styles = Object.freeze(['部分烘焙', '假草', 'Lowpoly', '写实扫描', '动态绒草']);
export const seasons = Object.freeze(['春天', '傍晚', '秋天']);
export const anchors = Object.freeze(['#8FCE92', '#85C389', '#A3C89D', '#83B47A', '#8EB776']);
export const delta = Object.freeze([
  [0, 0, 0],
  [0.29070881226053635, -0.10547488226059648, 0.04705882352941171],
  [-0.17346335697399518, -0.006319278980627785, 0.0039215686274509665]
].map(Object.freeze));
export const timing = Object.freeze({holdSeconds: 1.4, recoverySeconds: 5 / 3, swayGain: 2});

const clamp = x => Math.min(1, Math.max(0, x));
const smooth = t => t * t * (3 - 2 * t);
function hsv(hex) {
  if (typeof hex !== 'string' || !/^#[\da-f]{6}$/i.test(hex)) throw new TypeError('Expected #RRGGBB');
  const [r, g, b] = hex.slice(1).match(/../g).map(pair => parseInt(pair, 16) / 255);
  const v = Math.max(r, g, b), d = v - Math.min(r, g, b);
  if (d === 0) return [0, 0, v];
  const h = v === r ? (g - b) / d : v === g ? 2 + (b - r) / d : 4 + (r - g) / d;
  return [(h / 6 + 1) % 1, d / v, v];
}
const base = hsv(anchors[0]);
const offsets = anchors.map(hex => hsv(hex).map((x, i) => x - base[i]));

export function palette(hex, styleIndex, seasonIndex) {
  if (!Number.isInteger(styleIndex) || !offsets[styleIndex] ||
      !Number.isInteger(seasonIndex) || !delta[seasonIndex]) throw new RangeError('Invalid style or season');
  const shift = offsets[styleIndex].map((n, i) => n + delta[seasonIndex][i]);
  const [h, a, b] = hsv(hex).map((x, i) => x + shift[i]);
  const hue = (h + 2) % 1, s = clamp(a), v = clamp(b);
  const rgb = [5, 3, 1].map(n => {
    const k = (n + hue * 6) % 6;
    return v - v * s * clamp(Math.min(k, 4 - k));
  });
  const result = '#' + rgb.map(x => Math.round(x * 255).toString(16).padStart(2, '0')).join('').toUpperCase();
  return {input: hex, hex: result, rgb, hsv: [hue, a, b], clipped: s !== a || v !== b};
}

function nonNegative(n) {
  if (!Number.isFinite(n) || n < 0) throw new RangeError('Expected a finite non-negative number');
  return n;
}
function unit(n) {
  if (nonNegative(n) > 1) throw new RangeError('Expected a number in [0, 1]');
  return n;
}

// Measure distance to the entire swept segment, in units of the contact radius.
export function contact(distanceRatio, force = 1, maskByte = 255) {
  if (!Number.isInteger(maskByte) || maskByte < 0 || maskByte > 255) throw new RangeError('Invalid mask byte');
  const edge = smooth(clamp((nonNegative(distanceRatio) - 0.4) / 0.6));
  return unit(force) * (1 - edge) * (maskByte < 40 ? 0 : maskByte / 255);
}

// Same 8-bit quantization as a normalized pressure texture.
export function pressureAt(ageSeconds, weight = 1) {
  const t = clamp((nonNegative(ageSeconds) - timing.holdSeconds) / timing.recoverySeconds);
  return Math.round(255 * unit(weight) * (1 - smooth(t))) / 255;
}

// Wind component in meters before blade-height weighting. Pin the root at f=0.
export function windAt(x, z, seconds, speed = 0.95, pressure = 0) {
  if (![x, z].every(Number.isFinite)) throw new TypeError('Expected finite coordinates');
  const t = (nonNegative(seconds) % 60) * Math.PI / 30;
  const gain = timing.swayGain * (nonNegative(speed) / (0.9 + speed)) * (1 - 0.84 * unit(pressure));
  if (!gain) return [0, 0];
  const phase = x * 1.72 + z * 0.53;
  const gust = Math.sin(phase - 19 * t + 0.48 * Math.sin(1.26 * z - 7 * t));
  const ripple = Math.sin(x * 3.1 - z * 1.04 - 31 * t);
  const along = 0.027 * (0.73 * gust + 0.27 * ripple);
  const across = 0.004 * Math.sin(phase * 0.68 - 13 * t);
  return [gain * (0.955 * along - 0.296 * across), gain * (0.296 * along + 0.955 * across)];
}
