"""Turn supported grass crowns into grouped folded leaf meshes in a Z-up metric frame."""
import argparse
import colorsys
from collections import defaultdict
import hashlib
import json
import math
import os
from pathlib import Path
import random
import struct
import sys
from tempfile import NamedTemporaryFile

from shapely.geometry import Point, LineString, shape


DEFAULT_ASSETS = Path(__file__).resolve().parents[1] / "assets/grass-modules-r2"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def seeded(key):
    return random.Random(int(sha(key.encode())[:16],16))


def read(path):
    return json.loads(path.read_bytes())


def atom(path, data):
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
        tmp = f.name
    os.replace(tmp, path)


def support(x, y, domain):
    """Return face ID, XYZ, unit normal and source barycentrics at the actual offset root."""
    for tri in domain["support"]:
        a,b,c = tri["xyz_m"]
        ux,uy,uz = (b[i]-a[i] for i in range(3))
        vx,vy,vz = (c[i]-a[i] for i in range(3))
        nz = ux*vy-uy*vx
        if nz<=1e-12:
            raise ValueError("Invalid or downward support triangle: "+tri["id"])
        u = ((x-a[0])*vy-(y-a[1])*vx)/nz
        v = (ux*(y-a[1])-uy*(x-a[0]))/nz
        if min(1-u-v,u,v)>=-1e-9:
            normal = [uy*vz-uz*vy,uz*vx-ux*vz,nz]
            mag = math.hypot(*normal)
            return tri["id"], [x,y,a[2]+u*uz+v*vz], [n/mag for n in normal], [1-u-v,u,v]
    raise ValueError(f"No support under leaf root ({x:g}, {y:g})")


def choose_module(domain, crown, rules, shore, bounds):
    env = domain["environment"]["moisture"]
    profile = rules["domains"][env]
    x,y = crown["root_xyz_m"][:2]
    distance = min((p.distance(Point(x,y)) for p in shore), default=math.inf)
    if "edge" in profile:
        if distance<=rules["shoreBandM"]:
            return profile["edge"]
        if distance<=rules["transitionBandM"]:
            return profile["transition"]
    if "patch" in profile:
        axis = int(bounds[3]-bounds[1] > bounds[2]-bounds[0])
        coord = ((x,y)[axis]-bounds[axis])/(bounds[axis+2]-bounds[axis])
        # Coherent gaps along the long axis, independent of record order.
        if .18<=coord<.46 or coord>.85:
            return profile["patch"]
    return profile["default"]


def plan(ledger, rules):
    plans=[]
    all_crowns=[(d["id"],r) for d in ledger["domains"] for r in d["tufts"]]
    if len(set(r["id"] for _,r in all_crowns)) != len(all_crowns):
        raise ValueError("Duplicate macro anchor IDs")
    for d in ledger["domains"]:
        eligible=shape(d["eligible_geometry_m"])
        if not eligible.is_valid or eligible.area<=0 or d["status"]!="complete":
            raise ValueError("Unusable domain: "+d["id"])
        shore=[LineString(e["line_m"]) for e in d["edges"] if e["mode"]=="inward_fade"]
        for crown in d["tufts"]:
            xy=crown["root_xyz_m"][:2]
            p=Point(xy)
            if not eligible.covers(p):
                raise ValueError("Macro anchor outside grass: "+crown["id"])
            face,r,n,w=support(*xy,d)
            if math.dist(r,crown["root_xyz_m"])>1e-6 or math.dist(n,crown["normal"])>1e-5:
                raise ValueError("Macro anchor no longer matches support: "+crown["id"])
            module=choose_module(d,crown,rules,shore,eligible.bounds)
            nearest=min((math.dist(xy,other["root_xyz_m"][:2]) for _,other in all_crowns
                         if other["id"]!=crown["id"]), default=math.inf)
            wind=rules["windMarginM"]
            radius=min(rules["modules"][module]["desiredRadiusM"],p.distance(eligible.boundary)-wind-rules["minimumBoundarySlackM"],
                       (nearest-rules["minimumCrownClearanceM"])/2-wind)
            if radius<.012:
                raise ValueError("Unsafe crown footprint, no replacement seed permitted: "+crown["id"])
            plans.append((d,crown,module,radius))
    return sorted(plans,key=lambda row:(row[0]["id"],row[2],row[1]["id"]))


def sprouts(plans, rules):
    leaves=[]
    crowns=[]
    for domain,anchor,module,radius in plans:
        rule=rules["modules"][module]
        key=f'{domain["seed64"]}/{anchor["id"]}/module-v2'
        rng=seeded(key)
        count=rng.randint(*rule["microClusters"])
        origin=anchor["root_xyz_m"]
        micro=[]
        for i in range(count):
            angle=anchor["yaw_radians"]+i*2.3999632297+rng.uniform(-.25,.25)
            spread=0 if i==0 else radius*(.18+.35*math.sqrt(i/max(1,count-1)))*rng.uniform(.86,1.10)
            center=[origin[0]+math.cos(angle)*spread,origin[1]+math.sin(angle)*spread]
            face,xyz,n,w=support(*center,domain)
            number=rng.randint(*rule["leavesPerMicro"])
            micro_id=anchor["id"]+f"/c{i:02}"
            micro.append({"id":micro_id,"rootXYZM":xyz,"supportFace":face,"barycentric":w,"leafCount":number})
            for j in range(number):
                az=angle+j*2.3999632297+rng.uniform(-.22,.22)
                basal_spread=0 if j==0 else min(.007,radius*.13)*math.sqrt(j/max(1,number-1))
                xy=[center[0]+math.cos(az)*basal_spread,center[1]+math.sin(az)*basal_spread]
                face,xyz,n,w=support(*xy,domain)
                leaves.append({"id":micro_id+f"/l{j:02}","domain":domain["id"],"macro":anchor["id"],"micro":micro_id,
                    "module":module,"prefab":rng.choice(rule["prefabs"]),"supportFace":face,"rootXYZM":xyz,
                    "barycentric":w,"normal":n,"heightM":rng.uniform(*rule["heightM"]),
                    "widthM":rng.uniform(*rule["widthM"]),"reachM":rng.uniform(*rule["reachM"]),
                    "yawRadians":az,"hueDelta":rng.uniform(-.022,.022)})
        crowns.append({"id":anchor["id"],"domain":domain["id"],"module":module,"rootXYZM":origin,
                       "sourceFace":anchor["source_face"],"barycentric":anchor["barycentric"],
                       "normal":anchor["normal"],"yawRadians":anchor["yaw_radians"],"staticRadiusLimitM":radius,
                       "microClusters":micro,"seedKey":key})
    return leaves,crowns


def color_groups(leaves, domains):
    for d in domains:
        rows=[r for r in leaves if r["domain"]==d["id"]]
        rng=seeded(d["seed64"]+"/R2/domain-leaf-colour")
        rng.shuffle(rows)
        for i,r in enumerate(rows):
            group="base" if i<(len(rows)+1)//2 else "neighbor"
            r["colorGroup"]=group
            r["anchorSRGB8"]=d["palette"][group]["srgb8"]


def linear(value):
    return value/12.92 if value<=.04045 else ((value+.055)/1.055)**2.4


def mesh_leaf(leaf, model, crown, rule):
    root=leaf["rootXYZM"]
    nx,ny,nz=leaf["normal"]
    a=leaf["yawRadians"]
    # Horizontal tangent at the requested azimuth, projected onto the real support plane.
    dx,dy=math.cos(a),math.sin(a)
    dz=-(dx*nx+dy*ny)/nz
    m=math.hypot(dx,dy,dz)
    forward=[dx/m,dy/m,dz/m]
    side=[ny*forward[2]-nz*forward[1],nz*forward[0]-nx*forward[2],nx*forward[1]-ny*forward[0]]
    xyz=[]
    for x,y,z,cx,cy in model["vertices"]:
        lx=cx*leaf["reachM"]+(x-cx)*leaf["widthM"]
        ly=cy*leaf["reachM"]+(y-cy)*leaf["widthM"]
        lz=z*leaf["heightM"]
        xyz.append([root[i]+forward[i]*lx+side[i]*ly+leaf["normal"][i]*lz for i in range(3)])
    # Uniform PLAN reach constraint for the entire leaf, including folded sides and slope offset.
    crown_xy=crown["rootXYZM"][:2]
    max_offset=max(math.dist(root[:2],p[:2]) for p in xyz)
    free=crown["staticRadiusLimitM"]-math.dist(root[:2],crown_xy)
    fit=min(1,free/max_offset) if max_offset else 1
    if fit<=0:
        raise ValueError("Leaf root outside crown envelope: "+leaf["id"])
    for p in xyz:
        p[:2]=[root[i]+fit*(p[i]-root[i]) for i in range(2)]
    leaf["planScale"]=fit
    h,s,v=colorsys.rgb_to_hsv(*(q/255 for q in leaf["anchorSRGB8"]))
    h=(h+leaf["hueDelta"])%1
    stops=[[h,min(1,s+rule["rootSaturation"]),max(0,v+rule["rootValue"])],[h,s,v],
           [h,max(0,s-.035),min(1,v+rule["tipValue"])]]
    leaf["rootMidTipHSV"]=stops
    cols=[]
    for _,t in model["uv"]:
        start=0 if t<=.5 else 1
        f=2*t-start
        _,s1,v1=stops[start]
        _,s2,v2=stops[start+1]
        cols.append(tuple(linear(k) for k in colorsys.hsv_to_rgb(h,(1-f)*s1+f*s2,(1-f)*v1+f*v2)))
    return xyz,cols


def encode_mesh(leaves, crowns, models, rules):
    attrs={k:[] for k in ("position","color","uv","heightT","index")}
    groups=[]
    crown_by_id={c["id"]:c for c in crowns}
    for leaf in leaves:
        key=(leaf["domain"],leaf["module"])
        rule=rules["modules"][leaf["module"]]
        if not groups or key!=(groups[-1]["domain"],groups[-1]["module"]):
            groups.append({"domain":key[0],"module":key[1],"layer":rule["layer"],"label":rule["label"],
                           "firstIndex":len(attrs["index"]),"indexCount":0,"leafCount":0})
        model=models[leaf["prefab"]]
        xyz,cols=mesh_leaf(leaf,model,crown_by_id[leaf["macro"]],rule)
        first_v=len(attrs["position"])//3
        first_i=len(attrs["index"])
        for nm,rows in [("position",xyz),("color",cols),("uv",model["uv"])]:
            attrs[nm].extend(v for row in rows for v in row)
        attrs["heightT"].extend(uv[1] for uv in model["uv"])
        attrs["index"].extend(first_v+i for tri in model["triangles"] for i in tri)
        leaf.update(firstVertex=first_v,vertexCount=len(xyz),firstIndex=first_i,indexCount=3*len(model["triangles"]))
        groups[-1]["indexCount"]+=leaf["indexCount"]
        groups[-1]["leafCount"]+=1
    offsets={}
    data=bytearray()
    for name,size in [("position",3),("color",3),("uv",2),("heightT",1),("index",1)]:
        values=attrs[name]
        code="I" if name=="index" else "f"
        offsets[name]={"byteOffset":len(data),"count":len(values)//size,"itemSize":size,"componentType":"uint32" if code=="I" else "float32"}
        data.extend(struct.pack(f"<{len(values)}{code}",*values))
    return bytes(data),offsets,groups


def compile_modules(source, assets):
    ledger=read(source)
    if ledger["schema"]!="grass-domain/1" or ledger["units"]!="metres" or ledger["up"]!="+Z":
        raise ValueError("Expected grass-domain/1 in metres, +Z")
    prefabs=assets/"leaf-prefabs.json"
    recipe=assets/"module-rules.json"
    models=read(prefabs)["models"]
    rules=read(recipe)
    plans=plan(ledger,rules)
    leaves,crowns=sprouts(plans,rules)
    color_groups(leaves,ledger["domains"])
    binary,attributes,groups=encode_mesh(leaves,crowns,models,rules)
    domains=[]
    for d in ledger["domains"]:
        env=d["environment"]["moisture"]
        profile=rules["domains"][env]
        domains.append({"id":d["id"],"moisture":env,"seed64":d["seed64"],"eligibleGeometryM":d["eligible_geometry_m"],
                        "appearance":d["environment"],"texture":d["texture"],"sourceTextureSHA256":ledger["textures"][d["texture"]]["sha256"],
                        "palette":d["palette"],"edges":d["edges"],"section":{"direction":"down from supported grass top",
                        "rootMatDepthM":profile["rootMatDepthM"],"rootedTopsoilDepthM":profile["rootedTopsoilDepthM"],
                        "exposure":"Only expose sides where site evidence permits. Otherwise use a labelled diagnostic cut."}})
    manifest={"schema":"grass-module-mesh/2","units":"metres","up":"+Z","colorSpace":"linear-sRGB","doubleSided":True,
              "provenance":{"leafMesh":"original assisted procedural templates, frozen before scattering; not vegetation scans",
              "ledgerSHA256":sha(source.read_bytes()),"compilerSHA256":sha(Path(__file__).read_bytes()),
              "prefabsSHA256":sha(prefabs.read_bytes()),"rulesSHA256":sha(recipe.read_bytes())},
              "binary":{"file":"grass-modules.bin","sha256":sha(binary),"byteLength":len(binary),"endianness":"little"},
              "windMarginM":rules["windMarginM"],"attributes":{k:v for k,v in attributes.items() if k!="index"},
              "index":attributes["index"],"groups":groups,"domains":domains,"macros":crowns,"leaves":leaves}
    return binary,(json.dumps(manifest,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n").encode()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("ledger",type=Path)
    p.add_argument("--assets",type=Path,default=DEFAULT_ASSETS)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument("--out",type=Path)
    group.add_argument("--check",type=Path)
    args=p.parse_args()
    try:
        binary,manifest=compile_modules(args.ledger,args.assets)
        dest=args.out or args.check
        paths=[(dest/"grass-modules.bin",binary),(dest/"grass-modules.json",manifest)]
        if args.check:
            if any(path.read_bytes()!=data for path,data in paths):
                p.exit(1,"Mesh replay mismatch.\n")
        else:
            dest.mkdir(parents=True,exist_ok=True)
            for path,data in paths:
                atom(path,data)
        print(json.dumps({"meshSHA256":sha(binary),"manifestSHA256":sha(manifest)}))
    except (KeyError,OSError,ValueError,TypeError,ZeroDivisionError) as error:
        p.exit(2,f"Invalid input or geometry: {error}\n")


if __name__=="__main__":
    main()
