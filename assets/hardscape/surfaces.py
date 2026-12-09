"""Periodic surface fields: sRGB albedo, signed relief in millimetres, roughness and metalness."""
import numpy as np

TAU = 2*np.pi

def clamp(a):
    return np.clip(a,0,1)

def ramp(lo,hi,x):
    t=clamp((x-lo)/(hi-lo))
    return t*t*(3-2*t)

def mix(a,b,t):
    return np.asarray(a)+(np.asarray(b)-np.asarray(a))*t[...,None]

def seam(x):
    return np.abs((x+.5)%1-.5)

def cellhash(x,y,seed):
    """Integer arithmetic, with an explicit tile period provided by the caller."""
    a=np.asarray(x,dtype=np.int64)*73856093 ^ np.asarray(y,dtype=np.int64)*19349663 ^ int(seed)*83492791
    a=(a ^ (a>>13))*1274126177
    return np.bitwise_and(a^(a>>16),65535)/65535.

def noise(u,v,n,m,seed):
    x,y=u*n,v*m
    i,j=np.floor(x).astype(int),np.floor(y).astype(int)
    tx,ty=ramp(0,1,x-i),ramp(0,1,y-j)
    def at(dx,dy):return cellhash((i+dx)%n,(j+dy)%m,seed)
    a=at(0,0)*(1-tx)+at(1,0)*tx
    b=at(0,1)*(1-tx)+at(1,1)*tx
    return (a*(1-ty)+b*ty)*2-1

def cells(u,v,n,seed,jitter=.65,m=0,hexagonal=False):
    m=m or n
    x,y=u*n,v*m
    ix,iy=np.floor(x).astype(int),np.floor(y).astype(int)
    first=np.full(u.shape,np.inf); second=first.copy()
    dx0=np.zeros_like(u);dy0=np.zeros_like(u); col=np.zeros_like(u)
    for j in (-1,0,1):
        for i in (-1,0,1):
            a,b=ix+i,iy+j
            pr=cellhash(a%n,b%m,seed)
            offset=.40 if hexagonal else .5
            dx=x-a-offset-(b%2)*.5*hexagonal-(pr-.5)*jitter
            dy=y-b-.5-(cellhash(a%n,b%m,seed+3)-.5)*jitter
            dist=dx*dx+(dy*(.866 if hexagonal else 1))**2
            closer=dist<first
            second=np.where(closer,first,np.minimum(second,dist))
            first=np.minimum(first,dist)
            dx0=np.where(closer,dx,dx0);dy0=np.where(closer,dy,dy0);col=np.where(closer,pr,col)
    return (np.sqrt(second)-np.sqrt(first))*.5,dx0,dy0,col

def rectangle(u,v,n,m,offset=0):
    y=v*m; j=np.floor(y).astype(int)
    x=u*n+offset*(j%m)
    edge=np.minimum(seam(x)/n,seam(y)/m)
    return edge,cellhash(np.floor(x).astype(int)%n,j%m,42)

def joints(u,v,pattern):
    if pattern==0:return rectangle(u,v,4,4)
    if pattern==1:return rectangle(u,v,3,6,.5)
    if pattern==2:return rectangle(u,v,3,6,1/3)
    if pattern in (3,4):
        n=8
        x,y=u*n,v*n;i,j=np.floor(x).astype(int),np.floor(y).astype(int)
        if pattern==3:
            hor=(i//2+j//2)%2==0
            start_x=hor&(i%2==0);end_x=hor&~start_x
            start_y=~hor&(j%2==0);end_y=~hor&~start_y
        else:
            phase=(i-j)%4;start_x=phase==0;end_x=phase==1;start_y=phase==3;end_y=phase==2
        x=x-i;y=y-j
        gap=np.minimum.reduce([np.where(end_x,2,x),np.where(start_x,2,1-x),
                               np.where(end_y,2,y),np.where(start_y,2,1-y)])
        return gap/n,cellhash((i-end_x)%n,(j-end_y)%n,73)
    if pattern==5:
        e,c=rectangle(u+v,u-v,3,3)
        return e/np.sqrt(2),c
    if pattern==6:
        e,_,_,c=cells(u,v,4,13,jitter=0,m=4,hexagonal=True)
        return e/4,c
    y=(v*3)%1; wide=y<.67; row=np.floor(v*3).astype(int)%3
    n=np.where(wide,3,6)
    x=u*n+row/3+np.where(wide,0,.5)
    return np.minimum(seam(x)/n,np.minimum(seam(y),seam(y-.67))/3),cellhash(np.floor(x).astype(int)%n,row*2+wide,21)

def rock_surface(u,v,s,f,seed):
    broad=noise(u,v,7,7,seed);grain=noise(u,v,119,113,seed+1)
    small=noise(u,v,52,45,seed+2)
    if f==0: return 4*broad+6*grain, .12*small+.20*grain, .83+.04*grain
    if f==1: return 3*broad+12*np.maximum(grain-.20,0)-13*np.maximum(-grain-.30,0),.22*small+.32*grain,.75+.08*small
    if f==2:
        stria=np.sin(TAU*(37*v+2*u)+.65*broad)
        return 6*broad+3*stria+3*grain,.29*stria+.13*grain,.70+.05*grain
    pit=ramp(.12,.70,small)
    return 5*broad+7*grain-9*pit,.44*grain-.67*pit,.88+.05*small

def set_stones(s,p,f,u,v):
    if s["family"]=="paver":
        e,tag=joints(u,v,p)
        palette=[[169,96,68],[166,160,141],[192,167,129],[86,96,99]]
    else:
        if p==0:
            e,_,_,tag=cells(u,v,4,37,.91); e=e/4
        elif p==1:
            row=np.floor(v*6).astype(int)%6
            count=np.where(row%2==0,3,5);x=u*count+row/3
            e=np.minimum(seam(x)/count,seam(v*6)/6)
            tag=cellhash(np.floor(x).astype(int)%count,row,39)
        elif p==2:
            x,y=(u*4)%1-.5,(v*4)%1-.5
            outside=np.abs(x)+np.abs(y)>.77
            cut=np.abs(np.abs(x)+np.abs(y)-.77)/np.sqrt(2)
            e=np.where(outside,cut,np.minimum(cut,np.minimum(.5-np.abs(x),.5-np.abs(y))))/4
            tag=np.where(outside,.02,.67+noise(u,v,4,4,36)*.16)
        else:
            e,tag=rectangle(u,v,8,8,.5)
        palette=[[157,147,134],[97,110,113],[181,170,142],[157,131,114]]
    coarse=s["family"]=="stone" and p==3
    width=11 if coarse else [4.5,5,4,6][f]
    gap=e*s["period_mm"];cover=ramp(width/2-.6,width/2+.95,gap)
    bevel=ramp(width/2-.4,width/2+3.2,gap)
    grain,rel,rough=rock_surface(u,v,s,f,351+p)
    variation=(tag-.5)*(52 if s["family"]=="stone" and p==2 else 27)
    face=np.asarray(palette[f])+(grain+variation)[...,None]
    sand=noise(u,v,161,151,61)
    base=np.array([106,100,85])+(sand*(24 if coarse else 8))[...,None]
    h=-3.5*(1-bevel)+cover*rel+(1-cover)*(.45 if coarse else .12)*sand
    return mix(base,face,cover),h,rough*cover+.93*(1-cover),0

FLOWERS=[([231,213,176],[49,100,91],[188,108,70]),([226,216,193],[65,92,121],[186,145,79]),
         ([218,206,175],[80,117,95],[143,89,68]),([237,218,184],[144,78,61],[61,103,114]),
         ([222,206,172],[125,77,101],[98,129,100]),([229,211,190],[74,102,120],[192,121,80]),
         ([224,215,183],[55,109,119],[157,133,76])]
def motif(p,x,y):
    r=np.hypot(x,y); a=np.arctan2(y,x)
    if p==0: d=r-(.30+.13*np.cos(6*a));core=r-(.17+.07*np.cos(6*a))
    elif p==1:
        q=np.maximum(np.abs(x),np.abs(y)); t=np.maximum(np.abs(x+y),np.abs(x-y))*.7071
        d=np.minimum(q,t)-.27;core=np.maximum(q,t)-.22
    elif p==2:
        d=np.minimum(abs(np.hypot(x-.18,y)-.21),abs(np.hypot(x+.18,y)-.21))-.038
        core=np.minimum(abs(np.hypot(x,y-.18)-.21),abs(np.hypot(x,y+.18)-.21))-.035
    elif p==3:
        d=r-(.25+.14*np.sin(4*a+6*r));core=r-(.14+.08*np.sin(4*a+6*r))
    elif p==4:
        d=r-(.30+.105*np.cos(4*a));core=abs(r-(.225+.09*np.cos(4*a)))-.024
    elif p==5:
        d=abs(abs(x)+abs(y)-.34)-.055;core=abs(abs(x)-abs(y))-.034;core=np.maximum(core,r-.20)
    else:
        d=np.minimum(abs(np.hypot(x,y+.29)-.37),abs(np.hypot(.5-abs(x),y+.12)-.29))-.035
        core=np.maximum(abs(np.sin(a*6))*.11-.022,abs(r-.21)-.12)
    return 1-ramp(-.007,.007,d),1-ramp(-.007,.007,core)

def flower(s,p,f,u,v):
    bg,ink,accent=FLOWERS[p]; x=u-.5;y=v-.5
    if f<2:
        if f==1:
            x=((u+v)%1)-.5;y=((v-u)%1)-.5
        primary,secondary=motif(p,x,y)
        square=np.maximum(abs(x),abs(y))
        inner=1-ramp(.420,.434,square)
        rim=1-ramp(.009,.018,abs(square-.45))
        primary=np.maximum(primary*inner,rim);secondary=secondary*inner
    else:
        if f==2: d=v; along=u
        else: d=1-np.hypot(1-u,1-v);along=np.arctan2(1-v,1-u)/(np.pi/2)
        a,b=motif(p,(along*4)%1-.5,(d-.35)*3.4)
        primary=np.maximum(a,1-ramp(.012,.020,np.minimum(abs(d-.13),abs(d-.56))))
        secondary=np.maximum(b,1-ramp(.010,.017,abs(d-.085)))
    col=mix(mix(bg,ink,primary),accent,secondary)
    edge=np.minimum(seam(u),seam(v))*s["period_mm"]
    face=ramp(.9,2.1,edge); fine=noise(u,v,109,109,530+p)
    col=mix(np.array([133,126,110]),col,face)+(fine*3.4)[...,None]
    return col,face*(1.45+.15*fine),.73+.045*fine,0

def tactile(s,p,f,u,v):
    if p<3:
        count=[3,4,5][p]
        x=seam(u*count-.5)*300/count
        if p==1:
            y=np.maximum(0,seam(v*2-.5)*150-57)
            x=np.hypot(x,y)
        distance=[11,9.5,7.8][p]-x
    else:
        n=4 if p==3 else 6
        row=np.floor(v*n).astype(int)
        x=seam(u*n-.5-(row%2)*.5*(p==4))*300/n
        y=seam(v*n-.5)*300/n
        distance=(12 if p==3 else 9)-np.hypot(x,y)
    top=ramp(-1.4,2.2,distance);bend=ramp(-1.8,4.0,distance)
    relief=[4.4,4.0,4.8,4.2][f];joint=ramp(.6,2.1,np.minimum(seam(u),seam(v))*300)
    if p in (0,2):bend=bend*joint;top=top*joint
    earth=[[204,160,79],[136,143,131],[149,142,128],[165,99,69]][f]
    caps=[[218,177,93],[153,158,145],[172,174,168],[181,112,82]][f]
    fine=noise(u,v,109,117,820+f); low=noise(u,v,16,19,826)
    ribs=mix(earth,caps,top)
    grain=4*fine+3*low
    if f==2:grain=(1-top)*grain+top*1.9*np.sin(TAU*(v*97+u*2))
    col=mix([107,103,92],ribs,joint)+grain[...,None]
    return col,relief*bend-1.5*(1-joint)+(.14+.08*(f==1))*fine,.83-top*(.52 if f==2 else .08)+.035*fine,top*.9 if f==2 else 0

def gravel(s,p,f,u,v):
    sizes=[115,20,33,25,30]; n=sizes[p]+[8,-5,0,1][f]
    layer=noise(u,v,6,7,210+p);fine=noise(u,v,121,131,220+p)
    edge,x,y,tag=cells(u,v,n,230+p,.85)
    radial=np.hypot(x,y) if p in (0,3) else (abs(x)*.78+abs(y)*1.10)
    grain=clamp(.65+edge*1.3-radial*.50)
    if f==0: patch=np.full_like(u,.36)
    elif f==1:patch=(noise(u,v,12,9,241)+1)/2
    elif f==2:patch=ramp(-.25,.42,layer)
    else:patch=.5+.5*np.cos(TAU*(u*2+.20*np.sin(TAU*v)))
    e2,_,_,t2=cells(u,v,max(5,n//3),250+p,.82)
    large=ramp(.025,.22,e2)*patch*[.12,.79,.91,.90][f]
    if p==0:
        grain=grain*.45+.1*np.sin(TAU*(16*v+.15*np.sin(TAU*2*u)))
    face=ramp(.015,.145,edge) if p!=4 else ramp(.08,.25,edge)
    colors=[[194,169,128],[151,143,125],[146,130,109],[157,152,138],[168,156,131]]
    tone=(tag-.5)*[16,44,30,52,58][p]+7*fine+7*layer
    col=np.array(colors[p])+tone[...,None]
    col=mix(col,np.array(colors[p])+((t2-.5)*64+6*fine)[...,None],large)
    col=mix(np.array(colors[p])-(7 if p==0 else 20)+(4*fine)[...,None],col,face*.80+.2)
    h=([.8,3.8,2.0,3.4,1.8][p])*(grain+.26*face+large*(.35+.5*t2))+.22*fine
    return col,h,.92-.19*face*(p in (3,4))+.03*fine,0

def pebble_course(p,u,v):
    x=u-.5;y=v-.5;a=np.arctan2(y,x);radius=np.hypot(x,y)
    if p==0:angle=np.full_like(u,.19);band=np.cos(TAU*4*u)
    elif p==1:angle=.85*np.cos(TAU*(v+.18*np.sin(TAU*u)));band=np.cos(TAU*(3*u+.7*np.sin(TAU*v)))
    elif p==2:angle=np.where((np.floor(u*4).astype(int)%2)==0,.74,-.74);band=np.cos(TAU*(3*v+2*np.abs((u*4)%1-.5)))
    elif p==3:angle=a+.4*np.sin(6*a);band=np.cos(TAU*(3*radius-.23*np.cos(6*a)))
    elif p==4:
        dx=(u*2+.5*(np.floor(v*2).astype(int)%2))%1-.5;dy=(v*2)%1+.12
        angle=np.arctan2(dy,dx)+np.pi/2;band=np.cos(TAU*2*np.hypot(dx,dy))
    else:angle=a+np.pi/2;band=np.cos(TAU*6*radius)
    return angle,band

def pebbles(s,p,f,u,v):
    n=[15,13,17,23][f]
    # Each ellipse is evaluated from its own centre. Adjacent UV tiles reuse the stone IDs.
    ix=np.floor(u*n).astype(int); iy=np.floor(v*n).astype(int)
    col0=np.full(u.shape,.5);radius0=np.full(u.shape,4.0);stripe0=np.zeros_like(u)
    for j in (-1,0,1):
        for i in (-1,0,1):
            sx=(ix+i)%n;sy=(iy+j)%n
            tone=cellhash(sx,sy,670+p);v2=cellhash(sx,sy,681+p)
            dx=u*n-(ix+i+.50+.33*(tone-.5));dy=v*n-(iy+j+.50+.33*(v2-.5))
            # Direction and band are sampled at the centre, constant for an entire stone.
            angle,band=pebble_course(p,(sx+.5)/n,(sy+.5)/n)
            ang=angle+(v2-.5)*.24;co=np.cos(ang);si=np.sin(ang)
            lx=(dx*co+dy*si)/([.60,.53,.56,.56][f]*(.90+tone*.16))
            ly=(-dx*si+dy*co)/([.32,.34,.37,.37][f]*(.91+v2*.17))
            d=np.hypot(lx,ly); hit=d<radius0
            col0=np.where(hit,tone,col0);stripe0=np.where(hit,band,stripe0);radius0=np.minimum(radius0,d)
    face=1-ramp(.88,1.06,radius0); cap=np.sqrt(clamp(1-np.minimum(radius0,1)**2))
    fine=noise(u,v,123,119,690);bed=np.array([142,134,113])+(fine*6)[...,None]
    warm=np.array([[147,133,111],[164,153,135],[183,175,149],[146,140,126]][f])
    shade=(col0-.5)*50+np.where(stripe0>.05,17,-16)*(1.95 if f==2 else 1)
    stones=warm+shade[...,None]+(fine*3)[...,None]
    if f==2:
        stones=mix([63,68,67],[205,201,181],ramp(-.04,.04,stripe0))+((col0-.5)*31+fine*3)[...,None]
    return mix(bed,stones,face),cap*[5.2,4.0,4.6,3.3][f]+.13*fine,.91-.29*face+.03*fine,0

def evaluate(s,u,v):
    p,f=s["pattern"],s["finish"]
    u,v=u%1,v%1
    return {"motif":flower,"paver":set_stones,"stone":set_stones,"tactile":tactile,
            "gravel":gravel,"pebble":pebbles}[s["family"]](s,p,f,u,v)
