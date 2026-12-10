"""Validate sampled turf/soil quad strips using actual triangle coordinates in metres (+Z)."""
import argparse
import json
import math
from pathlib import Path

EPSILON_M = 0.00001


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pair(values, label):
    require(len(values) == 2 and all(math.isfinite(v) for v in values), label)
    return tuple(values)


def check_strip(strip, axis, edge, top, bottom):
    name = strip["slot"]
    corners = [(*edge[0], top[0]), (*edge[1], top[1]),
               (*edge[1], bottom[1]), (*edge[0], bottom[0])]
    triangles = strip["triangles_xyz_m"]
    require(len(triangles) == 2, f"{name}: expected two triangles for one sampled strip")
    decoded = []
    for tri in triangles:
        require(len(tri) == 3, f"{name}: triangle")
        ids = []
        for vertex in tri:
            require(len(vertex) == 3 and all(math.isfinite(v) for v in vertex), f"{name}: vertex")
            match = [i for i, c in enumerate(corners) if math.dist(c, vertex) <= EPSILON_M]
            require(len(match) == 1, f"{name}: side vertex moved, top datum or thickness mismatch")
            ids.append(match[0])
        require(len(set(ids)) == 3, f"{name}: repeated vertex")
        a,b,c = tri
        ab = [v-u for u,v in zip(a,b)]
        ac = [v-u for u,v in zip(a,c)]
        nx = ab[1]*ac[2] - ab[2]*ac[1]
        ny = ab[2]*ac[0] - ab[0]*ac[2]
        require(nx*axis[0]+ny*axis[1] > 0, f"{name}: inward triangle winding")
        decoded.append(set(ids))
    common = decoded[0] & decoded[1]
    require(common in ({0,2},{1,3}), f"{name}: triangles do not share a quad diagonal")


def check(doc):
    require(doc["schema"] == "grass-section/1" and doc["units"] == "metres" and doc["up"] == "+Z", "frame")
    seen = set()
    output = []
    for item in doc["sections"]:
        key = item["id"]
        require(key and key not in seen, "missing or duplicate section ID")
        seen.add(key)
        edge = [pair(p, key) for p in item["edge_xy_m"]]
        require(len(edge) == 2 and math.dist(*edge) > EPSILON_M, f"{key}: edge")
        outward = pair(item["outward_xy"], key)
        dx,dy = (edge[1][i]-edge[0][i] for i in range(2))
        require(abs(math.hypot(*outward)-1) < 1e-5 and
                abs(dx*outward[0]+dy*outward[1]) <= EPSILON_M*math.hypot(dx,dy), f"{key}: outward normal")
        top = pair(item["source_top_z_m"], key)
        neighbour = pair(item["neighbor_top_z_m"], key)
        kind = item["kind"]
        require(item["source_edge"] and item["neighbor_id"], f"{key}: missing source/neighbor ID")
        # A higher lip or frame covers the turf as seen from outside.
        exposed = [max(0.,top[i]-neighbour[i]) for i in range(2)]
        if kind == "diagnostic":
            require(item["diagnostic_window"] and item["visible_in_normal_view"] is False, f"{key}: diagnostic isolation")
        elif kind == "buried":
            require(max(exposed) <= EPSILON_M and item["visible_in_normal_view"] is False, f"{key}: buried side visibility")
        elif kind == "natural":
            require(max(exposed) > EPSILON_M and item["visible_in_normal_view"] is True, f"{key}: no supported natural exposure")
        else:
            raise ValueError(f"{key}: unknown side classification")
        layers = item["layers"]
        require([s["slot"] for s in layers] == ["root_mat","soil"], f"{key}: layer order/slot")
        upper = top
        total = 0.
        for layer in layers:
            depth = layer["depth_m"]
            require(math.isfinite(depth) and depth > EPSILON_M, f"{key}: invalid depth")
            lower = tuple(z-depth for z in upper)
            check_strip(layer, outward, edge, upper, lower)
            upper = lower
            total += depth
        output.append({"id":key,"kind":kind,"section_depth_m":round(total,6),
                       "potential_exposure_m":[round(min(v,total),6) for v in exposed]})
    require(output, "no sampled sections")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    options = parser.parse_args()
    try:
        print(json.dumps(check(json.loads(options.input.read_bytes())), ensure_ascii=False, indent=2))
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        parser.exit(1, f"Section check failed: {exc}\n")
