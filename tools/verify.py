"""Check the R03 catalog and its public samples. Uses the Python standard library."""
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
    for scope in ("indoor", "objects"):
        index = read(f"materials/{scope}/index.json")
        require(index["status"] == "reserved" and index["groups"] == [], scope)
    return rows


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


if __name__ == "__main__":
    check_examples(check_catalog())
    print("R03 verified: 120 recipes, 360 palettes, 91 outdoor IDs, 17 multi-slot recipes.")
    print("Examples verified: 9 data maps, 1 illustration, 1 studio render, 3 embedded glTF materials.")
