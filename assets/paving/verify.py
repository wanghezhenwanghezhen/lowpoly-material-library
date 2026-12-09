"""Verify shipped PBR files and the layout recorded for the 5x5 flower panel."""
import hashlib
import json
import struct
import sys
from pathlib import Path

root = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def degrees(cell):
    name, turns = cell
    return [name, turns * 90]


def sample_edge(edge, tiles):
    from PIL import ImageChops, ImageStat
    parts = []
    for (key, angle), is_first in zip((edge["a"], edge["b"]), (True, False)):
        tile = tiles[key].rotate(-angle)
        w, h = tile.size
        if edge["edge"] == "E":
            x = w - 1 if is_first else 0
            box = (x, 0, x + 1, h)
        else:
            y = h - 1 if is_first else 0
            box = (0, y, w, y + 1)
        parts.append(tile.crop(box))
    means = ImageStat.Stat(ImageChops.difference(*parts)).mean
    return sum(means) / len(means)


sets = read(root / "index.json")["materials"]
assert len({entry["id"] for entry in sets}) == len(sets) == 12
for entry in sets:
    meta = read(root / entry["metadata"])
    assert meta["id"] == entry["id"]
    assert set(meta["maps_sha256"]) == {"basecolor.png", "height.png", "orm.png", "normal.png"}
    for filename, expected in meta["maps_sha256"].items():
        path = root / entry["id"] / filename
        data = path.read_bytes()
        assert hashlib.sha256(data).hexdigest() == expected, path
        assert data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR", path
        assert list(struct.unpack(">II", data[16:24])) == meta["resolution_px"], path
        if filename == "height.png":
            assert data[24:26] == bytes([16, 0]), path

joins = read(root / "flower-joins.json")
layout = joins["rows_top_to_bottom"]
assert len(layout) == 5 and all(len(row) == 5 for row in layout)
expected_edges = {(x, y, side) for x in range(5) for y in range(5)
                  for side in ("E", "S") if (x < 4 if side == "E" else y < 4)}
actual_edges = set()
tiles = {}
if "--pixels" in sys.argv:
    from PIL import Image
    for name in ("flower_field", "flower_border", "flower_corner"):
        with Image.open(root / name / "basecolor.png") as image:
            tiles[name] = image.convert("RGB")
for edge in joins["edges"]:
    x, y = edge["grid"]
    side = edge["edge"]
    actual_edges.add((x, y, side))
    assert edge["a"] == degrees(layout[y][x])
    assert edge["b"] == degrees(layout[y + (side == "S")][x + (side == "E")])
    if tiles:
        assert abs(sample_edge(edge, tiles) - edge["meanActualRGBDelta8"]) < 0.00051, edge
assert len(joins["edges"]) == 40 and actual_edges == expected_edges
print("12 PBR sets, 48 map hashes and PNG headers, 40 unique recorded flower joins verified.")
if tiles:
    print("Resampled all 40 base-color joins from PNGs; all match the recorded means.")
