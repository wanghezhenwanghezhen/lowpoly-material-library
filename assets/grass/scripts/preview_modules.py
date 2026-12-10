"""Render five synthetic grass modules from their compiled triangle buffers (Pillow 10.1+)."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct

from PIL import Image, ImageDraw, ImageFont


def read_array(data, spec):
    char = "I" if spec["componentType"]=="uint32" else "f"
    count, size = spec["count"], spec["itemSize"]
    raw = struct.unpack_from(f"<{count*size}{char}", data, spec["byteOffset"])
    return raw if size==1 else list(zip(*[iter(raw)]*size))


def srgb(value):
    value=max(0,min(1,value))
    return round(255*(12.92*value if value<=.0031308 else 1.055*value**(1/2.4)-.055))


def render(manifest, target):
    site=json.loads(manifest.read_bytes())
    data=(manifest.parent/site["binary"]["file"]).read_bytes()
    if hashlib.sha256(data).hexdigest()!=site["binary"]["sha256"]:
        raise ValueError("Geometry hash mismatch")
    pos=read_array(data,site["attributes"]["position"])
    color=read_array(data,site["attributes"]["color"])
    indices=read_array(data,site["index"])
    kinds=["wet-bank","margin-transition","low-cut","dry-fine","open-patch"]
    titles=["Wet bank","Margin transition","Low cut","Dry fine","Open patch"]
    canvas=Image.new("RGB",(1210,369),"#faf8f1")
    draw=ImageDraw.Draw(canvas)
    title=ImageFont.load_default(size=27)
    label=ImageFont.load_default(size=18)
    small=ImageFont.load_default(size=13)
    draw.text((24,13),"Grass modules",font=title,fill="#213c32")
    draw.text((25,50),"Triangle geometry from the synthetic site  |  same view and scale",font=small,fill="#41594f")
    for i,(kind,name) in enumerate(zip(kinds,titles)):
        macro=next((m for m in site["macros"] if m["module"]==kind),None)
        if macro is None:
            raise ValueError(f"Missing module in input: {kind}")
        leaves=[l for l in site["leaves"] if l["macro"]==macro["id"]]
        x0=24+i*237
        cx,cy=x0+110,280
        draw.rectangle((x0,75,x0+219,cy),fill="#eeeee3")
        draw.line((x0,cy,x0+219,cy),fill="#bcc6ac")
        root=macro["rootXYZM"]
        triangles=[]
        for leaf in leaves:
            for j in range(leaf["firstIndex"],leaf["firstIndex"]+leaf["indexCount"],3):
                ids=indices[j:j+3]
                vs=[tuple(p-r for p,r in zip(pos[ix],root)) for ix in ids]
                xy=[(cx+810*(.82*x+.57*y),cy-810*(z+.24*y-.16*x)) for x,y,z in vs]
                a,b,c=vs
                u=[s-t for s,t in zip(b,a)]
                v=[s-t for s,t in zip(c,a)]
                n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
                norm=math.hypot(*n)
                shade=.57+.43*abs((-.4*n[0]-.35*n[1]+.84*n[2])/max(1e-20,norm))
                rgb=tuple(srgb(sum(color[ix][ch] for ix in ids)/3*shade) for ch in range(3))
                depth=sum(.53*x-.77*y+.26*z for x,y,z in vs)
                triangles.append((depth,xy,rgb))
        for _,xy,rgb in sorted(triangles,key=lambda t:t[0]):
            draw.polygon(xy,fill=rgb)
        draw.text((x0,295),name,font=label,fill="#1f352e")
        draw.text((x0,322),f"{len(leaves)} leaves  /  {len(triangles):,} triangles",font=small,fill="#53645a")
    draw.line((24,351,105,351),fill="#1f352e",width=2)
    draw.text((114,344),"10 cm in the image plane",font=small,fill="#53645a")
    canvas.save(target)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    render(args.manifest,args.output)
