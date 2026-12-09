"""Rebuild the three original sample surfaces, their glTF scene and CPU illustration.

Run from any directory with Python 3.10+ and Pillow 10+. Images are generated
from periodic mathematical functions and catalog colors. No input images.
"""
from __future__ import annotations
import argparse
import json
import math
from pathlib import Path
import struct
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SIZE = 128
TAU = math.tau
SAMPLES = ("M-009", "M-012", "M-024")


def relief(material_id, u, v):
    if material_id == "M-009":
        row = math.floor(v * 8)
        x = (u * 4 + row * 0.5) % 1
        y = v * 8 % 1
        edge = min(x, 1 - x, y * 0.5, (1 - y) * 0.5)
        inside = min(1, edge / 0.045)
        return 0.30 + 0.37 * inside + 0.022 * math.sin(TAU * (9*u + 7*v)) * inside
    if material_id == "M-012":
        wave = math.sin(TAU * u) * 0.15 + 0.08 * math.sin(TAU * (2*u + v))
        return 0.52 + 0.12 * math.sin(TAU * (10*v + wave)) + 0.045 * math.sin(TAU * (23*v + wave))
    if material_id == "M-024":
        bend = 0.22 * math.sin(TAU * u) + 0.12 * math.sin(TAU * (u + v))
        return 0.5 + 0.17 * math.sin(TAU * (5*v + bend))
    raise ValueError(f"No sample function for {material_id}")


def byte(value):
    return max(0, min(255, round(value*255)))


def linear(value):
    value /= 255
    return value/12.92 if value <= 0.04045 else ((value + 0.055)/1.055)**2.4


def swatch(palette):
    return bytes.fromhex(palette["semantic_slots"]["baseColor"][1:])


def make_maps(row, out):
    key = row["id"]
    height = [[relief(key, (x + .5)/SIZE, (y + .5)/SIZE) for x in range(SIZE)] for y in range(SIZE)]
    normal, rough, scalar = [], [], []
    for y in range(SIZE):
        for x in range(SIZE):
            h = height[y][x]
            dx = 1.15 * (height[y][(x+1)%SIZE] - height[y][(x-1)%SIZE])
            # Bitangent follows increasing V, which is downward in these PNGs.
            dy = 1.15 * (height[(y+1)%SIZE][x] - height[(y-1)%SIZE][x])
            length = math.sqrt(1 + dx*dx + dy*dy)
            normal.append(tuple(byte(.5+.5*c/length) for c in (-dx, -dy, 1.0)))
            r = row["parameters"]["roughness"] + .14 * (.5-h)
            rough.append(byte(r))
            scalar.append(byte(h))
    for suffix, mode, data in [("normal","RGB",normal), ("roughness","L",rough), ("height","L",scalar)]:
        im = Image.new(mode,(SIZE,SIZE))
        im.putdata(data)
        im.save(out / f"{key}-{suffix}.png")


def example_scene(rows, out):
    vertices = []
    # Faces have independent normals and UVs. The top has tangent +X and +V
    # along +Z (image rows increase downwards). All windings face outwards.
    faces = [
        ((0,1,0), [(-1,.16,1),(1,.16,1),(1,.16,-1),(-1,.16,-1)]),
        ((0,-1,0), [(-1,0,-1),(1,0,-1),(1,0,1),(-1,0,1)]),
        ((0,0,1), [(-1,0,1),(1,0,1),(1,.16,1),(-1,.16,1)]),
        ((0,0,-1), [(1,0,-1),(-1,0,-1),(-1,.16,-1),(1,.16,-1)]),
        ((1,0,0), [(1,0,1),(1,0,-1),(1,.16,-1),(1,.16,1)]),
        ((-1,0,0), [(-1,0,-1),(-1,0,1),(-1,.16,1),(-1,.16,-1)]),
    ]
    for face_number, (normal, points) in enumerate(faces):
        uv_height = 1.0 if face_number < 2 else .08
        uvs = [(0,uv_height),(1,uv_height),(1,0),(0,0)]
        tangent = tuple((b-a)/2 for a,b in zip(points[0],points[1]))
        for i in (0,1,2,0,2,3):
            vertices.extend((*points[i],*normal,*uvs[i],*tangent,-1))
    content = bytearray(struct.pack("<"+"f"*len(vertices), *vertices))
    views = [{"buffer":0,"byteOffset":0,"byteLength":len(content),"byteStride":48,"target":34962}]
    accessors = [
        {"bufferView":0,"byteOffset":0,"componentType":5126,"count":36,"type":"VEC3","min":[-1,0,-1],"max":[1,.16,1]},
        {"bufferView":0,"byteOffset":12,"componentType":5126,"count":36,"type":"VEC3"},
        {"bufferView":0,"byteOffset":24,"componentType":5126,"count":36,"type":"VEC2"},
        {"bufferView":0,"byteOffset":32,"componentType":5126,"count":36,"type":"VEC4"}
    ]
    images, textures, materials, meshes, nodes = [], [], [], [], []
    for index, row in enumerate(rows):
        key = row["id"]
        for suffix in ("normal","roughness"):
            data = (out/"maps"/f"{key}-{suffix}.png").read_bytes()
            views.append({"buffer":0,"byteOffset":len(content),"byteLength":len(data)})
            content.extend(data)
            content.extend(bytes((-len(content)) % 4))
            images.append({"bufferView":len(views)-1,"mimeType":"image/png","name":f"{key}-{suffix}"})
            textures.append({"sampler":0,"source":len(images)-1})
        color = swatch(row["palettes"][0])
        materials.append({
            "name":key,"normalTexture":{"index":2*index},
            "pbrMetallicRoughness":{"baseColorFactor":[*(linear(c) for c in color),1],
                "metallicFactor":row["parameters"]["metalness"], "roughnessFactor":1,
                "metallicRoughnessTexture":{"index":2*index+1}}
        })
        meshes.append({"primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2,"TANGENT":3},"material":index}]})
        nodes.append({"name":key,"mesh":index,"translation":[(index-1)*2.25,0,0]})
    gltf = {"asset":{"version":"2.0","generator":"Lowpoly Material Library"},
            "scene":0,"scenes":[{"nodes":list(range(len(rows)))}],"nodes":nodes,"meshes":meshes,
            "accessors":accessors,"bufferViews":views,"buffers":[{"byteLength":len(content)}],
            "samplers":[{"magFilter":9729,"minFilter":9987,"wrapS":10497,"wrapT":10497}],
            "images":images,"textures":textures,"materials":materials}
    header = json.dumps(gltf, separators=(",",":")).encode("utf8")
    header += b" "*((-len(header))%4)
    with (out/"outdoor-samples.glb").open("wb") as f:
        f.write(struct.pack("<4sII",b"glTF",2,28+len(header)+len(content)))
        f.write(struct.pack("<I4s",len(header),b"JSON")+header)
        f.write(struct.pack("<I4s",len(content),b"BIN\0")+content)


def illustrate(rows, out):
    scale = 2
    width, height = 864, 190
    board = Image.new("RGB",(width*scale,height*scale),"#edece6")
    draw = ImageDraw.Draw(board)
    def polygon(points, color):
        draw.polygon([(round(x*scale),round(y*scale)) for x,y in points], fill=color)
    for index,row in enumerate(rows):
        key = row["id"]
        light = swatch(row["palettes"][0])
        ox = 103 + index*288
        oy = 12
        a,b,c,d = (ox,oy), (ox+147,oy+31), (ox+62,oy+116), (ox-85,oy+85)
        polygon([d,c,(c[0],c[1]+12),(d[0],d[1]+12)],tuple(int(v*.67) for v in light))
        polygon([b,c,(c[0],c[1]+12),(b[0],b[1]+12)],tuple(int(v*.53) for v in light))
        with Image.open(out/"maps"/f"{key}-normal.png") as normals, Image.open(out/"maps"/f"{key}-height.png") as heights:
            npix, hpix, pixels = normals.load(), heights.load(), board.load()
            for y in range(oy*scale,(c[1]+1)*scale):
                for x in range(d[0]*scale,(b[0]+1)*scale):
                    xt, yt = (x+.5)/scale-ox, (y+.5)/scale-oy
                    u = (85*xt+85*yt)/15130
                    v = (-31*xt+147*yt)/15130
                    if 0 <= u < 1 and 0 <= v < 1:
                        texel = int(u*SIZE),int(v*SIZE)
                        nx,ny,nz = [channel/127.5-1 for channel in npix[texel]]
                        brightness = .84 + .23*(-.65*nx+.53*ny+.54*nz) + .15*(hpix[texel]/255-.5)
                        pixels[x,y]=tuple(min(255, round(channel*brightness)) for channel in light)
        for i,palette in enumerate(row["palettes"]):
            left = index*288+35+i*58
            polygon([(left,157),(left+51,157),(left+51,169),(left,169)],tuple(swatch(palette)))
    board.resize((width,height),Image.Resampling.LANCZOS).save(out/"swatches.png")


def build(out):
    catalog = json.loads((ROOT/"catalog/r03.json").read_text("utf8"))
    rows = {row["id"]:row for row in catalog["materials"]}
    selected = [rows[k] for k in SAMPLES]
    (out/"maps").mkdir(parents=True,exist_ok=True)
    for row in selected:
        make_maps(row,out/"maps")
    example_scene(selected,out)
    illustrate(selected,out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=ROOT/"examples")
    build(parser.parse_args().output)
