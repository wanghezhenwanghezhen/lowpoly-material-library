"""Make original repeatable outdoor material maps and junction evidence, with NumPy, Pillow and SciPy."""
from pathlib import Path
import hashlib
import json
import math
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
EPS = 1e-7

def write_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False)+"\n", encoding="utf8")
    temporary.replace(path)

def sat(arr):
    return np.clip(arr, 0, 1)

def smooth(t):
    t=sat(t)
    return t*t*(3-2*t)

def mask_at(signed, edge=.0012):
    return smooth(.5+signed/edge)

def layer(base, mask, color):
    if base.ndim==1:
        base=base[None,None,:]
    return base+(np.array(color,dtype=np.float32)-base)*mask[...,None]

class Sample:
    def __init__(self,w,h,seed):
        self.width,self.height=w,h
        self.seed=seed
        self.rng=np.random.default_rng(seed)
        self.u=(np.arange(w,dtype=np.float32)[None,:]+.5)/w
        self.v=(np.arange(h,dtype=np.float32)[:,None]+.5)/h  # scanline, physical south
    def noise(self,nx,ny,offset=0):
        # A periodic cubic-interpolated noise lattice: opposite image edges are adjacent samples.
        r=self.rng if offset==0 else np.random.default_rng(self.seed+offset)
        grid=r.standard_normal((max(2,ny),max(2,nx)),dtype=np.float32)
        x=self.u*grid.shape[1];y=self.v*grid.shape[0]
        ix=x.astype(int);iy=y.astype(int); tx=smooth(x-ix);ty=smooth(y-iy)
        a=grid[iy%grid.shape[0],ix%grid.shape[1]]
        b=grid[iy%grid.shape[0],(ix+1)%grid.shape[1]]
        c=grid[(iy+1)%grid.shape[0],ix%grid.shape[1]]
        d=grid[(iy+1)%grid.shape[0],(ix+1)%grid.shape[1]]
        return ((a+(b-a)*tx)*(1-ty)+(c+(d-c)*tx)*ty).astype(np.float32)
    def white(self):
        return self.rng.standard_normal((self.height,self.width),dtype=np.float32)

def rgb(g, base, scale):
    return np.clip(np.asarray(base,dtype=np.float32)[None,None,:]+g[...,None]*np.asarray(scale),0,255)

def ringdist(x,y):
    return np.hypot(x,y)

def backdrop(h,w):
    return np.broadcast_to(np.array([220,207,176],dtype=np.float32),(h,w,3)).copy()

TEAL=[47,85,81]; PINE=[64,105,96]; RUST=[171,86,58]; HONEY=[195,149,83]; BONE=[231,217,184]
def line(d,c,w=.5/768):
    return mask_at(c-np.abs(d),2*w)
def ellipse(x,y,rx,ry,angle=0):
    co,si=np.cos(angle),np.sin(angle)
    xn=x*co+y*si;yn=-x*si+y*co
    return mask_at(1-np.sqrt((xn/rx)**2+(yn/ry)**2),.025)
def flower(s,kind,clean=False,coverage_only=False):
    u,v=np.broadcast_arrays(s.u,s.v); x=u-.5;y=v-.5; a=np.arctan2(y,x); r=np.hypot(x,y)
    base=np.zeros((s.height,s.width,3),np.float32) if coverage_only else backdrop(s.height,s.width)
    def paint(m,c):
        nonlocal base
        if coverage_only:
            c = [1, 1, 1] if c in (TEAL, PINE, RUST) else [0, 0, 0]
        base=layer(base,m,c)
    def edge_lambda(edge_axis, reach): # straight stem with warm core
        paint(line(edge_axis,.022)*reach,TEAL)
        paint(line(edge_axis,.007)*reach,HONEY)
    if kind=="flower_field":
        # Continuous four-way stem, a stepped lozenge, eight individual petals and a raised centre.
        edge_lambda(x,(np.abs(y)>.20));edge_lambda(y,(np.abs(x)>.20))
        diamond=np.abs(x)+np.abs(y)
        paint(line(diamond-.395,.011),TEAL)
        paint(line(diamond-.355,.005),HONEY)
        for i in range(4):
            ang=i*np.pi/2
            cx,cy=np.cos(ang),np.sin(ang)
            xx=x*cx+y*cy; yy=-x*cy+y*cx
            for sign in (-1,1):
                m=ellipse(xx-.328,yy-sign*.046,.058,.017,sign*.54)
                paint(m,PINE)
            paint(ellipse(xx-.170,yy,.154,.066),TEAL)
            paint(ellipse(xx-.174,yy,.126,.046),RUST)
            paint(line(yy,.0045)*mask_at(.085-np.abs(xx-.164)),HONEY)
            # Small leaf on each diagonal, independent of continuous edge ports.
            paint(ellipse(xx-.17,yy-.17,.074,.033,.7854),PINE)
            paint(ellipse(xx-.17,yy-.17,.047,.012,.7854),BONE)
            paint(ellipse(xx-.318,yy-.318,.028,.013,-.7854),RUST)
        paint(mask_at(.074-r),TEAL);paint(mask_at(.053-r),HONEY);paint(mask_at(.029-r),RUST)
    elif kind=="flower_border":
        # North is exterior. Full-length bands are identical to the tangent sections of the corner.
        edge_lambda(x,mask_at(v-.62))
        for d,w,c in [(.100,.014,TEAL),(.155,.006,RUST),(.235,.055,TEAL),(.235,.028,HONEY),(.235,.010,RUST),(.335,.012,PINE)]:
            paint(line(v-d,w),c)
        # Rhythmic paired leaves hang inward from the band.
        for cx in (.25,.75):
            xx=u-cx
            paint(ellipse(xx,v-.454,.083,.035, -.43 if cx<.5 else .43),PINE)
            paint(ellipse(xx,v-.454,.053,.010, -.43 if cx<.5 else .43),BONE)
        # Finial on a continuous vertical stalk that meets the field tile.
        paint(ellipse(x,v-.624,.076,.117),TEAL)
        paint(ellipse(x,v-.625,.045,.085),RUST)
        paint(ellipse(x,v-.626,.016,.052),HONEY)
        for sign in (-1,1):
            paint(ellipse(x-.075*sign,v-.72,.060,.020,sign*.68),PINE)
    elif kind=="flower_corner":
        # NW corner. As d=1-radius, the E/S edge signatures coincide with the straight's W/E.
        d=1-np.hypot(u-1,v-1)
        for center,w,c in [(.100,.014,TEAL),(.155,.006,RUST),(.235,.055,TEAL),(.235,.028,HONEY),(.235,.010,RUST),(.335,.012,PINE)]:
            paint(line(d-center,w),c)
        for cx,cy,ax,ay,rot in [(.32,.32,.064,.022,.7854),(.58,.61,.085,.032,.7854),(.61,.58,.085,.032,.7854)]:
            paint(ellipse(u-cx,v-cy,ax,ay,rot),PINE)
        paint(ellipse(u-.705,v-.705,.109,.064,.7854),TEAL)
        paint(ellipse(u-.710,v-.710,.082,.041,.7854),RUST)
        paint(ellipse(u-.710,v-.710,.047,.013,.7854),HONEY)
    if clean or coverage_only:return base
    # Integrally pigmented cement: the printed colour has negligible relief.
    micro=s.noise(270,270); dust=s.noise(92,92); mottling=s.noise(7,7)
    pale=sat((micro-.85)*.9); dark=sat((-micro-1.05)*1.1)
    base=base+(mottling*2.4+dust*2.2+micro*1.5)[...,None]
    base=layer(base,.14*pale,[238,228,199]);base=layer(base,.18*dark,[91,82,67])
    return base, .12*dust+.057*micro+.024*s.white(), sat(.68+.04*dust+.045*dark), 0

def stone(s,edge=False):
    # Coarse aggregate, cloudy matrix, mica flakes and calibrated micro-pits.
    w,h=(s.width,s.height); macro=s.noise(7,4); meso=s.noise(48,24); mineral=s.noise(168,84)
    grain=s.noise(330,165); speck=s.noise(520,260)
    light=mask_at(mineral+.47*grain-.70,.67); dark=mask_at(-grain-.61,.46)
    mica=mask_at(-speck-grain*.32-1.06,.39)
    b=rgb(3.3*macro+3.8*meso+2.4*mineral,[110,112,108] if edge else [148,148,140],[1,.95,.89])
    b=layer(b,.52*light,[153,152,139] if edge else [191,186,168])
    b=layer(b,.55*dark,[67,70,68] if edge else [92,94,91])
    b=layer(b,.63*mica,[52,55,54] if edge else [68,71,70])
    hmap=.14*meso+.09*mineral+.13*grain-.24*mica+.035*speck
    if edge:
        # Broken subparallel chisel tracks. Broad low-frequency shifts do not show a false mortar joint.
        offset=.41*s.noise(7,4)+.18*s.noise(18,12)
        wave=np.cos(2*np.pi*(s.v*49+s.u*7)+offset)
        track=smooth((wave-.43)/.57)*sat(.62+.41*s.noise(38,13))
        hmap-=.58*track; b-=track[...,None]*7
    return b,hmap,sat((.79 if edge else .77)+.035*meso+.047*mica-.044*light),0

def timber(s,end=False):
    u,v=s.u,s.v
    if end:
        # Repeating end face cut through offset annual rings and radial medullary rays.
        dx=np.sin(np.pi*(u-.10)); dy=.68*np.sin(np.pi*(v-.54))
        r=np.hypot(dx,dy)
        p=r*22+.30*s.noise(6,6)+.08*s.noise(18,18)
        late=np.exp(-((np.sin(np.pi*p))/.31)**2)
        grain=s.noise(80,80)
        rays=np.cos(np.arctan2(dy,dx+1e-5)*24+4*np.sin(r*3))**28
        b=rgb(6*s.noise(5,5)+3*grain-15*late-7*rays,[150,110,76],[1,.87,.69])
        return b,.04*grain-.22*late-.06*rays+.09*s.noise(23,23),sat(.69+.04*grain+.045*late),0
    # Sawn lengthwise. Local knots bend the fibre field; latewood, pores and earlywood carry their own scales.
    warp=s.noise(4,4)*.010+s.noise(9,5)*.0037
    knot=np.zeros((s.height,s.width),np.float32); heart=knot.copy()
    for cx,cy,rx,ry in [(.28,.69,.085,.155),(.793,.28,.054,.091)]:
        dx=np.sin(np.pi*(u-cx))/(np.pi*rx)
        dy=np.sin(np.pi*(v-cy))/(np.pi*ry)
        rr=dx*dx+dy*dy
        warp+=.043*dy*np.exp(-rr*.50)
        ring=np.exp(-rr*1.95)*(.52+.48*np.cos(12*np.sqrt(rr+.02)))
        knot+=ring;heart+=np.exp(-rr*12)
    phase=(v+warp)*17+ .18*s.noise(2,10)
    late=np.exp(-((np.sin(np.pi*phase)/.34)**2))
    rays=s.noise(20,162); micro=s.noise(130,220)
    fine=np.sin(2*np.pi*(v*104+warp*48)+.85*s.noise(9,62))
    fade=sat(.57+.20*s.noise(8,53))
    b=rgb(6*s.noise(3,6)+3*s.noise(15,37)+4*rays+2.3*micro+
          fine*3.7*fade-18*late-19*knot-28*heart,[164,122,82],[1,.84,.65])
    ht=.095*rays+.055*micro+.065*fine*fade-.24*late-.19*knot
    return b,ht,sat(.59+.055*rays+.037*late+.045*heart),0

def pebble(s,style):
    # Microstructure on one stone; stone silhouettes and dark joint shadows belong to the model.
    palette={"pebble":[126,127,116],"pebble_alt":[145,127,107],"pebble_light":[177,172,153]}
    macro=s.noise(4,4); meso=s.noise(15,15); micro=s.noise(95,95); quartz=s.noise(160,160)
    # A warped vein family crossing the repeat; varied visibility, worn surface, fine quartz pockets.
    phase=2*np.pi*(2*s.u-s.v)+.62*s.noise(5,5)
    vein=np.exp(-(np.sin(phase)/.105)**2)*sat(.20+meso*.27)
    incl=sat((quartz+micro*.4-1.03)*1.25)
    b=rgb(4.5*macro+3.3*meso+2.1*micro+1.8*quartz+12*vein,palette[style],[1,.91,.80])
    b=layer(b,incl*.26,[203,196,177])
    return b,.07*meso+.045*micro+.023*quartz-.043*vein,sat(.62+.035*meso+.04*micro-.04*incl),0

def bed(s):
    medium=s.noise(48,48); grains=s.noise(160,160); dot=s.noise(245,245); macro=s.noise(7,7)
    hi=sat((grains-.47)*1.1); low=sat((-dot-.74)*1.1)
    b=rgb(4.7*macro+6*medium+5*grains,[135,129,114],[1,.96,.85])
    b=layer(b,.36*hi,[174,162,136]); b=layer(b,.55*low,[92,89,78])
    return b,.17*medium+.26*grains+.13*dot-.14*low,sat(.86+.027*medium+.024*dot),0

def metal(s):
    # Fine directional abrasive passes and broad variation in oxide, isolated hairlines.
    fine=s.noise(9,225); cross=s.noise(33,420); fine2=s.noise(68,300); low=s.noise(5,5)
    streak=np.cos(2*np.pi*(s.v*127+ .013*np.sin(2*np.pi*s.u*2)))
    scratched=sat((cross-1.4)*1.15)*sat(.6+.3*s.noise(11,26))
    b=rgb(2.4*low+fine*3.2+cross*1.8+streak*1.15+scratched*9,[112,117,117],[.92,1,1])
    return b,.009*fine+.007*fine2-.026*scratched+.004*streak,sat(.42+.040*fine+.032*low-.045*scratched),.93

# Physical periods for material samples; module/pitch and net top face are distinct.
SPECS={
 "stone":(1024,512,600,300,2.0,101,"细粒火烧花岗岩","顶面与长边同向，U沿长边"),
 "stone_edge":(1024,512,600,300,2.6,102,"深灰凿纹花岗岩","U沿边带长度，细凿纹横向分层"),
 "wood":(2048,256,1200,150,1.8,112,"纵切户外木板","U沿板长，V沿板宽；截面另用wood_end"),
 "wood_end":(512,256,150,75,1.3,113,"横切木端面","U横过板宽，V跨过板厚；按实际端面取样"),
 "flower_field":(768,768,300,300,.95,154,"水泥花砖·四叶场心","顶视北上，四边中心均接FG"),
 "flower_border":(768,768,300,300,.95,155,"水泥花砖·直边","顶视外边北，南接FG，东西接BR"),
 "flower_corner":(768,768,300,300,.95,156,"水泥花砖·西北阳角","顶视外边北、西，东和南接BR"),
 "pebble":(512,512,100,100,.72,161,"水洗石·苔灰","按单枚网格表面连续取样"),
 "pebble_alt":(512,512,100,100,.72,162,"水洗石·暖褐","按单枚网格表面连续取样"),
 "pebble_light":(512,512,100,100,.72,163,"水洗石·浅砂","按单枚网格表面连续取样"),
 "bed":(512,512,160,160,2.4,171,"外露灰砂铺床","无主方向，按世界尺度采样"),
 "metal":(1024,512,400,200,.23,181,"深色细拉丝折板","U沿折板长度、拉丝方向；折边分别展开")
}
FUN={"stone":lambda s:stone(s),"stone_edge":lambda s:stone(s,True),"wood":lambda s:timber(s),"wood_end":lambda s:timber(s,True),"metal":metal,"bed":bed}

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def png(path,arr):
    Image.fromarray(arr).save(path,compress_level=7)
def img8(a):
    return np.rint(np.clip(a,0,1)*255).astype(np.uint8)
def make(key):
    from scipy.ndimage import gaussian_filter
    w,h,xmm,ymm,span,seed,name,orient=SPECS[key]
    s=Sample(w,h,seed)
    if key.startswith("flower_"): base,height,rough,metallic=flower(s,key)
    elif key.startswith("pebble"): base,height,rough,metallic=pebble(s,key)
    else:base,height,rough,metallic=FUN[key](s)
    out=OUT/key;out.mkdir(exist_ok=True)
    height=np.clip(height,-span/2,span/2); dx=xmm/w;dy=ymm/h
    dhdx=(np.roll(height,-1,axis=1)-np.roll(height,1,axis=1))/(2*dx)
    dhdy=(np.roll(height,-1,axis=0)-np.roll(height,1,axis=0))/(2*dy)
    n=np.stack([-dhdx,dhdy,np.ones_like(height)],axis=-1)
    n/=np.linalg.norm(n,axis=-1,keepdims=True)
    ao=sat(1-np.maximum(gaussian_filter(height,2,mode="wrap")-height,0)/span*.44)
    orm=np.stack([ao,np.broadcast_to(rough,height.shape),np.broadcast_to(metallic,height.shape)],axis=-1)
    png(out/"basecolor.png",np.rint(np.clip(base,0,255)).astype('uint8'))
    png(out/"normal.png",img8(n*.5+.5));png(out/"orm.png",img8(orm))
    png(out/"height.png",np.rint((height/span+.5)*65535).astype('uint16'))
    maps={p.name:sha(p) for p in sorted(out.glob("*.png"))}
    meta={"id":key,"name_zh":name,"resolution_px":[w,h],"physical_repeat_mm":[xmm,ymm],"texel_density_px_m":[round(w*1000/xmm,2),round(h*1000/ymm,2)],"uv":orient,"height_range_mm":[-span/2,span/2],"height_decode_mm":"(uint16/65535 - 0.5) * "+str(span),"height_usage":"optional scalar in millimetres; if displaced near camera avoid adding full normal a second time","basecolor":"sRGB","normal":"linear tangent-space OpenGL +Y; PNG top=N","orm":"linear; R=micro AO G=roughness B=metalness","generation":"原创程序生成，固定随机种子，基色不烘焙定向光；无图片采样。","seed":seed,"maps_sha256":maps}
    write_json(out/"material.json",meta)
    return meta

def flower_preview():
    # The four corners are NW rotated clockwise in 90-degree increments.
    names,corners,borders="flower_field","flower_corner","flower_border"
    tiles={}
    for k in (names,corners,borders):
        tiles[k]=Image.open(OUT/k/"basecolor.png").convert("RGB")
    layout=[[(corners,0),(borders,0),(borders,0),(borders,0),(corners,1)],
            [(borders,3),(names,0),(names,0),(names,0),(borders,1)],
            [(borders,3),(names,0),(names,0),(names,0),(borders,1)],
            [(borders,3),(names,0),(names,0),(names,0),(borders,1)],
            [(corners,3),(borders,2),(borders,2),(borders,2),(corners,2)]]
    size,gap=297,3
    panel=Image.new("RGB",(size*5+gap*4,size*5+gap*4),(131,122,105))
    for y,row in enumerate(layout):
        for x,(k,rot) in enumerate(row):
            tile=tiles[k].resize((size,size),Image.Resampling.LANCZOS).rotate(-90*rot)
            panel.paste(tile,((gap+size)*x,(gap+size)*y))
    panel.save(OUT/"flower-5x5.jpg",quality=95)
    return layout

def generate(keys):
    for k in keys:
        print(k,flush=True);make(k)
    if all((OUT/k/"basecolor.png").exists() for k in SPECS if k.startswith("flower_")):
        flower_preview()
if __name__=="__main__":
    generate(sys.argv[1:] or list(SPECS))

