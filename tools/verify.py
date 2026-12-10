"""Check the public material catalogs and samples. Uses the Python standard library."""
import hashlib
import json
from pathlib import Path
import re
import struct
import zlib

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / name).read_text("utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_catalog():
    data = read("catalog/r03.json")
    rows = data["materials"]
    ids = [row["id"] for row in rows]
    require(ids == [f"M-{i:03d}" for i in range(1,121)], "Missing or duplicate R03 IDs")
    require(data["color_space"] == "sRGB" and data["status"] == "design_candidate", "Catalog metadata")
    classes = {"MeshStandardMaterial", "MeshPhysicalMaterial", "ShaderMaterial"}
    multi = 0
    for row in rows:
        key = row["id"]
        require(row["material_class"] in classes and row["name"] and row["mechanism"], key)
        values = row["parameters"]
        lo, hi = row["roughness_sweep"]
        roughness_key = "roughness_proxy" if row["material_class"] == "ShaderMaterial" else "roughness"
        require(0 <= lo <= values[roughness_key] <= hi <= 1, f"{key} roughness")
        require(len(row["palettes"]) == 3, f"{key} palette count")
        for index, palette in enumerate(row["palettes"],1):
            require(palette["rank"] == index and palette["id"] == f"{key}-P{index}", f"{key} palette order")
            slots = palette["semantic_slots"]
            require(palette["application"] in slots, f"{key} primary color")
            require(all(re.fullmatch(r"#[0-9A-Fa-f]{6}", c) for c in slots.values()), f"{key} color")
        multi += int(any(len(p["semantic_slots"]) > 1 for p in row["palettes"]))
    groups = read("materials/outdoor/index.json")["groups"]
    selected = [i for g in groups for i in g["materials"]]
    require(len(set(selected)) == len(selected) == 91 and set(selected) <= set(ids), "Outdoor index")
    require(multi == 17, "Multiple-slot material count")
    return rows


def check_r04():
    data = read("catalog/r04.json")
    require(data["revision"] == "R04" and data["color_space"] == "sRGB", "R04 metadata")
    rows = data["materials"]
    require(len(rows) == 240, "R04 count")
    for scope, prefix in (("indoor", "IN"), ("objects", "PR")):
        index = read(f"materials/{scope}/index.json")
        require(index["scope"] == scope and index["status"] == "design_candidate", scope)
        catalog_path = ROOT / "materials" / scope / index["catalog"]
        require(catalog_path.resolve() == (ROOT / "catalog/r04.json").resolve(), "R04 catalog path")
        scoped_rows = [r for r in rows if r["scope"] == scope]
        ids = [r["id"] for r in scoped_rows]
        require(ids == [f"{prefix}-{i:03d}" for i in range(1, 121)], f"{scope} IDs")
        indexed = {}
        for group in index["groups"]:
            require(group["id"] not in indexed and group["name"], f"{scope} duplicate group")
            indexed[group["id"]] = group["materials"]
        require(sorted(key for keys in indexed.values() for key in keys) == ids, f"{scope} membership")
        for row in scoped_rows:
            key = row["id"]
            require(key in indexed[row["subject"]], f"{key} subject")
            require(row["material_class"] in ("MeshStandardMaterial", "MeshPhysicalMaterial"), key)
            low, high = row["roughness_sweep"]
            require(0 <= low <= row["parameters"]["roughness"] <= high <= 1, f"{key} roughness")
            require(row["uv_and_channel"] and row["codex_prompt"] and row["mechanism"], f"{key} guidance")
            require(len(row["palettes"]) == 3, f"{key} palette count")
            for number, palette in enumerate(row["palettes"], 1):
                require(palette["id"] == f"{key}-P{number}" and palette["rank"] == number, f"{key} palette order")
                slots = palette["semantic_slots"]
                require({"baseColor", "secondaryColor"} <= slots.keys() and palette["application"] in slots, f"{key} slots")
                require(all(re.fullmatch(r"#[0-9A-Fa-f]{6}", c) for c in slots.values()), f"{key} colors")


def check_png(data, width, height):
    require(data.startswith(b"\x89PNG\r\n\x1a\n"), "PNG signature")
    offset, names = 8, []
    while offset < len(data):
        length, tag = struct.unpack_from(">I4s",data,offset)
        content = data[offset+8:offset+8+length]
        checksum = struct.unpack_from(">I",data,offset+8+length)[0]
        require(zlib.crc32(tag+content) == checksum, "PNG checksum")
        if tag == b"IHDR":
            require(struct.unpack_from(">II",content)==(width,height), "PNG size")
        names.append(tag)
        offset += length+12
    require(offset==len(data) and names[0]==b"IHDR" and names[-1]==b"IEND", "PNG chunks")


def check_examples(rows):
    directory = ROOT / "examples"
    ids = ("M-009", "M-012", "M-024")
    for key in ids:
        for slot in ("normal","roughness","height"):
            check_png((directory / "maps" / f"{key}-{slot}.png").read_bytes(),128,128)
    check_png((directory / "swatches.png").read_bytes(),864,190)
    check_png((directory / "studio.png").read_bytes(),900,380)
    glb = (directory / "outdoor-samples.glb").read_bytes()
    require(struct.unpack_from("<4sII",glb) == (b"glTF",2,len(glb)), "GLB header")
    json_size, kind = struct.unpack_from("<I4s",glb,12)
    require(kind==b"JSON", "GLB JSON chunk")
    scene = json.loads(glb[20:20+json_size])
    bin_size, kind = struct.unpack_from("<I4s",glb,20+json_size)
    binary = glb[28+json_size:]
    require(kind == b"BIN\0" and len(binary) == scene["buffers"][0]["byteLength"] == bin_size,"GLB binary")
    require([node["name"] for node in scene["nodes"]] == list(ids), "Scene sample IDs")
    require(len(scene["images"])==6 and len(scene["materials"])==3, "GLB resources")
    for i, (key, mat) in enumerate(zip(ids,scene["materials"])):
        require(mat["name"]==key, "GLB material")
        ref = next(r for r in rows if r["id"]==key)
        pbr = mat["pbrMetallicRoughness"]
        require(pbr["metallicFactor"]==ref["parameters"]["metalness"] and pbr["roughnessFactor"]==1, key)
        slots = [("normal",mat["normalTexture"]),("roughness",pbr["metallicRoughnessTexture"])]
        for suffix, texture in slots:
            img = scene["images"][scene["textures"][texture["index"]]["source"]]
            view = scene["bufferViews"][img["bufferView"]]
            start, size = view["byteOffset"], view["byteLength"]
            require(binary[start:start+size] == (directory/"maps"/f"{key}-{suffix}.png").read_bytes(), img["name"])
        require(scene["meshes"][i]["primitives"][0]["material"]==i, "Mesh mapping")
    inventory = read("examples/sha256.json")
    present = {f.relative_to(directory).as_posix() for f in directory.rglob("*") if f.suffix in {".png",".glb"}}
    require(set(inventory)==present, "Sample inventory")
    for name, expected in inventory.items():
        require(hashlib.sha256((directory/name).read_bytes()).hexdigest()==expected,name)


def check_water():
    directory = ROOT / "assets/water"
    contract = read("assets/water/contract.json")
    sample = read("assets/water/sample.json")
    require(contract["modes"] == ["original", "realistic", "lowpoly"], "Water modes")
    for key, name in (("module", "water.mjs"), ("contract", "contract.json"), ("fixture", "basin-demo.mjs")):
        require(hashlib.sha256((directory / name).read_bytes()).hexdigest() == sample["sourceSHA256"][key], name)
    comparisons = sample["mapWaterOnlyComparisons"]
    for row in comparisons.values():
        require(row["dryChangedBeyondOnePixel"] == row["zeroMaskChanged"] == 0, "Reported dry pixels changed")
    require(comparisons["freeze-both"]["wetChanged"] == 0, "Frozen water changed")
    require(comparisons["t1"]["wetChanged"] > 0, "Moving water showed no change")
    for filename, expected_frames in (("comparison.webp", 0), ("motion.webp", 18)):
        data = (directory / filename).read_bytes()
        require(data[:4] == b"RIFF" and data[8:12] == b"WEBP", filename)
        require(int.from_bytes(data[4:8], "little") + 8 == len(data), filename)
        offset, animated_frames = 12, 0
        while offset < len(data):
            kind, size = struct.unpack_from("<4sI", data, offset)
            if kind == b"ANMF":
                animated_frames += 1
            offset += 8 + size + size % 2
        require(offset == len(data) and animated_frames == expected_frames, filename)


def check_grass():
    directory = ROOT / "assets/grass"
    release = read("assets/grass/release.json")
    for name, expected in release["files_sha256"].items():
        path = (directory / name).resolve()
        require(path.is_relative_to(directory.resolve()), "Grass inventory path")
        require(hashlib.sha256(path.read_bytes()).hexdigest() == expected, name)
    rules = read("assets/grass/assets/grass-modules-r2/module-rules.json")
    shapes = read("assets/grass/assets/grass-modules-r2/leaf-prefabs.json")["models"]
    used = {p for module in rules["modules"].values() for p in module["prefabs"]}
    require(len(rules["modules"]) == 5 and len(shapes) == 7 and used == set(shapes), "Grass module and prefab references")


if __name__ == "__main__":
    check_examples(check_catalog())
    check_r04()
    check_water()
    check_grass()
    print("R03 verified: 120 recipes, 360 palettes, 91 outdoor IDs, 17 multi-slot recipes.")
    print("R04 verified: 120 indoor and 120 object recipes, with 720 palettes across both scopes.")
    print("Examples verified: 9 data maps, 1 illustration, 1 studio render, 3 embedded glTF materials.")
    print("Water sample verified: module, contract, procedural basin, recorded control comparisons and 18-frame preview.")
    print("Grass assets verified: 5 grass modules, 7 leaf shapes and synthetic fixture sources.")
