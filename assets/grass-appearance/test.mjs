import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {palette, anchors, timing, contact, pressureAt, windAt} from './grass-appearance.mjs';

const read = file => readFileSync(new URL(file, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
assert.ok(read('index.html').includes(read('grass-appearance.mjs').trim()), 'Refresh the inline module');
const expected = [
  ['#8FCE92', '#AEB7DA', '#CFCF91'],
  ['#85C389', '#A3ABCF', '#C3C487'],
  ['#A3C89D', '#BDC6D4', '#C9C19F'],
  ['#83B47A', '#96A7C0', '#B5AA7C'],
  ['#8EB776', '#92B1C3', '#B89E78']
];
expected.forEach((row, k) => row.forEach((hex, s) => {
  const c = palette(anchors[0], k, s);
  assert.equal(c.hex, hex);
  assert.equal(c.clipped, false);
  const other = palette('#70a070', k, s);
  assert.equal(other.clipped, false);
  c.hsv.forEach((x, i) => {
    const dev = x - other.hsv[i] - (palette(anchors[0],0,0).hsv[i] - palette('#70a070',0,0).hsv[i]);
    assert.ok(Math.abs(dev) < 1e-12);
  });
}));
assert.equal(palette('#000000', 0, 0).hex, '#000000');
assert.equal(palette('#ffffff', 2, 1).clipped, true);
assert.ok(palette('#ff0000', 0, 2).hsv[0] > 0.8);
assert.throws(() => palette('#fff', 2, 1), TypeError);
assert.throws(() => palette('#ffffff', 2, 3), RangeError);
assert.throws(() => palette('#ffffff', 2.5, 1), RangeError);
assert.equal(contact(0.4), 1);
assert.equal(contact(1), 0);
assert.equal(contact(0, 1, 39), 0);
assert.ok(Math.abs(contact(0.7) - 0.5) < 1e-12);
assert.throws(() => pressureAt(-1), RangeError);
assert.equal(pressureAt(1.4), 1);
assert.equal(pressureAt(1.4 + timing.recoverySeconds), 0);
let last = 1;
for (let i = 0; i <= 320; i++) {
  const p = pressureAt(i / 100);
  assert.ok(p >= 0 && p <= last);
  last = p;
}
assert.deepEqual(windAt(1, 2, 3, 0), [0, 0]);
const free = windAt(1, 2, 3);
assert.ok(Math.hypot(...free) > 0);
assert.deepEqual(free, windAt(1, 2, 63));
windAt(1, 2, 3, 0.95, 1).forEach((x, i) => assert.ok(Math.abs(x - free[i] * 0.16) < 1e-12));
console.log('PASS · palette, bounds, pressure, wind, offline module');
