"""Generate the expansion. Requires Python, NumPy and Pillow."""
import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from designs import designs
from surfaces import evaluate, clamp

ROOT=Path(__file__).resolve().parent
SIZE=384
NAMES=("basecolor.png","normal.png","orm.png","height.png")

def save_json(path,value):
    content=(json.dumps(value,ensure_ascii=False,indent=2)+"\n").encode()
    tmp=path.with_suffix(".tmp")
    tmp.write_bytes(content)
    tmp.replace(path)

def grid(size):
    a=(np.arange(size,dtype=np.float64)+.5)/size
    return np.meshgrid(a,a)

def to_u8(value):
    return np.rint(255*clamp(value)).astype("uint8")

def normals(height,mm):
    gx=(np.roll(height,-1,1)-np.roll(height,1,1))/(2*mm)
    gy=(np.roll(height,-1,0)-np.roll(height,1,0))/(2*mm)
    normal=np.stack((-gx,gy,np.ones_like(gx)),axis=-1)
    return normal/np.linalg.norm(normal,axis=-1,keepdims=True)

def light_preview(base,normal,orm):
    """Fixed north-west light for browsing; colour files always retain unlit albedo."""
    light=np.array([-.48,.55,.69]);light/=np.linalg.norm(light)
    half=light+np.array([0,0,1]);half/=np.linalg.norm(half)
    diffuse=np.maximum(0,np.sum(normal*light,axis=-1))
    gloss=np.maximum(0,np.sum(normal*half,axis=-1))**(7+53*(1-orm[:,:,1]))
    b=clamp(base/255.)
    linear=np.where(b<=.04045,b/12.92,((b+.055)/1.055)**2.4)
    linear=linear*(.38+.85*diffuse[...,None])*orm[:,:,0,None]+gloss[...,None]*(.03+.32*orm[:,:,2,None])
    return to_u8(np.where(linear<=.0031308,linear*12.92,1.055*linear**(1/2.4)-.055))

def make(s):
    u,v=grid(SIZE)
    base,h,r,m=evaluate(s,u,v)
    assert base.shape==(SIZE,SIZE,3) and np.all(np.isfinite(base))
    normal=normals(h,s["period_mm"]/SIZE)
    lo=float(np.floor(np.min(h)*1000)/1000);hi=float(np.ceil(np.max(h)*1000)/1000)
    height=np.rint(65535*(h-lo)/(hi-lo)).astype("uint16")
    cavity=np.maximum(0,(np.roll(h,2,0)+np.roll(h,-2,0)+np.roll(h,2,1)+np.roll(h,-2,1))*.25-h)
    orm=np.stack((np.clip(1-cavity*.12,.58,1),np.clip(r,.08,1),np.broadcast_to(m,h.shape)),axis=-1)
    target=ROOT/s["id"];target.mkdir(exist_ok=True)
    for name,array in zip(NAMES,(np.rint(np.clip(base,0,255)).astype("uint8"),to_u8(normal*.5+.5),to_u8(orm),height),strict=True):
        Image.fromarray(array).save(target/name,compress_level=5)
    Image.fromarray(light_preview(base,normal,orm)).save(target/"preview.webp",quality=86)
    axes="U 向右、V 向上；连续导向肋沿 V" if s["family"]=="tactile" and s["pattern"]<3 else "U 向右，V 向上；图像上方为北"
    if s["family"]=="motif" and s["finish"]==2: axes+="；北侧为外缘，沿 U 续接"
    if s["family"]=="motif" and s["finish"]==3: axes+="；西北阳角，东、南端可接同纹直边"
    meta={"id":s["id"],"name_zh":s["name"],"family":s["group"],"pattern":s["pattern_name"],"finish":s["finish_name"],
        "description":s["note"],"physical_repeat_mm":[s["period_mm"]]*2,"resolution_px":[SIZE]*2,
        "uv":axes,"height_range_mm":[lo,hi],"height_decode_mm":"low + uint16 / 65535 * (high - low)",
        "normal":"tangent-space OpenGL +Y, linear","basecolor":"sRGB","orm":"linear: R AO, G roughness, B metalness",
        "relief_type":"heightfield","preview":"fixed NW light, CPU shading","status":"art_review_candidate",
        "maps_sha256":{n:hashlib.sha256((target/n).read_bytes()).hexdigest() for n in NAMES}}
    save_json(target/"material.json",meta)
    return {"id":s["id"],"name":s["name"],"group":s["group"],"metadata":s["id"]+"/material.json","preview":s["id"]+"/preview.webp"}

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument("--jobs",type=int,default=3)
    args=cli.parse_args()
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        rows=list(pool.map(make,designs()))
    save_json(ROOT/"index.json",{"revision":"hardscape-1","materials":rows})
    print(len(rows),"independent PBR sets generated.")
