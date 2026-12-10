"""Compile metre-based grass domains, source colour anchors and repeatable tuft placements."""
import argparse
import colorsys
import hashlib
import json
import math
import os
from pathlib import Path
import random
import sys

from PIL import Image
from shapely.geometry import LineString, Point, Polygon, shape, mapping
from shapely.ops import unary_union


VERSION = "grass-domain/1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def seed(key):
    return int.from_bytes(hashlib.sha256(key.encode()).digest()[:8],"big")


def finite(value):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
        raise ValueError("expected a finite number")
    return value


def load_texture(spec, base):
    path = base/spec["file"]
    if digest(path.read_bytes()) != spec["sha256"]:
        raise ValueError(f"colour texture hash mismatch: {path.name}")
    with Image.open(path) as src:
        img=src.convert("RGBA")
    mask=None
    if spec.get("mask"):
        meta=spec["mask"]
        maskfile=base/meta["file"]
        if digest(maskfile.read_bytes())!=meta["sha256"]:
            raise ValueError("invalid colour sampling mask signature")
        with Image.open(maskfile) as incoming:
            mask=incoming.convert("L")
        if mask.size!=img.size:
            raise ValueError("colour mask must match texture dimensions")
    x0,y0,x1,y1=spec["roi_px"]
    if not (0<=x0<x1<=img.width and 0<=y0<y1<=img.height):
        raise ValueError("texture sampling ROI outside image")
    # Keep sampled pixels on a deterministic lattice. Authors select an albedo crop without lighting or edges.
    stride=max(1,math.ceil(math.sqrt((x1-x0)*(y1-y0)/16384)))
    samples=[]
    for y in range(y0,y1,stride):
        for x in range(x0,x1,stride):
            r,g,b,a=img.getpixel((x,y))
            if a==255 and max(r,g,b)>=spec.get("min_value_byte",12) and (mask is None or mask.getpixel((x,y))>0):
                samples.append(((r,g,b),[x,y]))
    if not samples:
        raise ValueError("no eligible texture samples")
    samples.sort(key=lambda row:(.2126*row[0][0]+.7152*row[0][1]+.0722*row[0][2],row[0],row[1]))
    return samples


def anchor(samples,quantile):
    if not 0<=finite(quantile)<=1:
        raise ValueError("invalid colour quantile")
    rgb,xy=samples[round(quantile*(len(samples)-1))]
    return {"srgb8":list(rgb),"source_xy_px":xy}


def triangle(row):
    a,b,c=row["xyz_m"]
    if any(len(v)!=3 for v in (a,b,c)):
        raise ValueError("support coordinates must be XYZ")
    a,b,c=([finite(v) for v in p] for p in (a,b,c))
    u,v=([q[i]-a[i] for i in range(3)] for q in (b,c))
    cross=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
    area=math.hypot(*cross)/2
    if cross[2]<=1e-12:
        raise ValueError("grass support needs an upward, non-degenerate triangle")
    plane=Polygon([a[:2],b[:2],c[:2]])
    return {"id":row["id"],"verts":[a,b,c],"geom":plane,"area":area,
            "normal":[n/(2*area) for n in cross],"ratio":area/plane.area}


def polygon(data):
    g=shape(data)
    if g.geom_type not in ("Polygon","MultiPolygon") or not g.is_valid or g.is_empty or g.area<=0:
        raise ValueError("expected a valid nonempty polygon or multipolygon")
    return g


def leaf_palette(roots, leaf_count, palette, stable_seed):
    leaves=[(root,i) for root in roots for i in range(leaf_count)]
    family=list(range(len(leaves)))
    random.Random(seed(str(stable_seed)+"/colour-groups")).shuffle(family)
    center=set(family[:(len(family)+1)//2])
    for k,(root,i) in enumerate(leaves):
        group="base" if k in center else "neighbor"
        rgb=palette[group]["srgb8"]
        h,s,v=colorsys.rgb_to_hsv(*(c/255 for c in rgb))
        offset=random.Random(seed(f"{stable_seed}/{root['id']}/{i}")).uniform(-.025,.025)
        h=(h+offset)%1
        # The renderer can interpolate S/V at height_t while keeping the leaf hue fixed.
        values=[[h,min(1,s+.02),max(0,v-.08)],[h,s,v],[h,max(0,s-.03),min(1,v+.05)]]
        root["leaves"].append({"index":i,"anchor":group,"hue_delta_turns":offset,"root_mid_tip_HSV":values})
    return {"leaf_count":len(leaves),"center":len(center),"neighbor":len(leaves)-len(center)}


def compile_domain(d, profile, samples, binding, spec, exclusions):
    key=d["id"]
    footprint=polygon(d["geometry_m"])
    tris=[triangle(t) for t in d["support"]]
    if not tris or len({t["id"] for t in tris})!=len(tris):
        raise ValueError(f"{key}: missing or duplicate support IDs")
    union=unary_union([t["geom"] for t in tris])
    if footprint.difference(union).area>1e-8 or sum(t["geom"].area for t in tris)-union.area>1e-8:
        raise ValueError(f"{key}: incomplete or overlapping support triangles")
    env=d["environment"]
    if not env["basis"] or [env["moisture"],env["exposure"]]!=[profile["moisture"],profile["exposure"]]:
        raise ValueError(f"{key}: environment and selected profile differ")
    slots=d["slots"]
    if not all(slots.get(k) for k in ("top","soil_wall","bank_edge","leaf")):
        raise ValueError("expected top, soil_wall, bank_edge and leaf slots (use explicit absent status for absent faces)")
    base_radius=finite(binding["envelope_radius_m"])
    slope=max(math.hypot(*t["normal"][:2]) for t in tris)
    height=finite(binding.get("height_m",0))
    if height<0 or (slope>1e-6 and height<=0):
        raise ValueError("a sloped support needs the measured positive prefab height")
    radius=base_radius+height*slope
    gap=finite(profile["min_gap_m"])
    density=finite(profile["tufts_per_m2"])
    if min(base_radius,gap,density)<0 or base_radius==0 or not isinstance(binding["leaf_count"],int) or binding["leaf_count"]<=0:
        raise ValueError("invalid prefab, density or spacing")
    if finite(d["UV"]["period_m"])<=0 or not d["UV"]["frame"]:
        raise ValueError("UV must reference the registered metric frame and positive period")
    uv=[]
    for axis in ["u_affine","v_affine"]:
        if len(d["UV"][axis])!=3:
            raise ValueError("expected two affine UV rows of three numbers")
        uv.append([finite(v) for v in d["UV"][axis]])
    if abs(uv[0][0]*uv[1][1]-uv[1][0]*uv[0][1])<1e-15:
        raise ValueError("UV axes collapse")
    edge_info=[]
    for e in d["edges"]:
        line=LineString(e["line_m"])
        width=finite(e["transition_m"])
        if width<0 or line.length<=0 or not footprint.boundary.buffer(1e-6).covers(line):
            raise ValueError(f"{key}: edge must lie along its registered boundary")
        if e["mode"] not in ("hard_stop","inward_fade","grass_blend"):
            raise ValueError(f"{key}: unknown transition")
        if e["mode"]!="hard_stop" and width<=0:
            raise ValueError(f"{key}: missing edge transition width")
        if e["mode"]=="inward_fade" and not 0<=finite(e["density_at_edge"])<=1:
            raise ValueError("edge density ratio must be within [0,1]")
        edge_info.append((e,line))
    if not edge_info:
        raise ValueError(f"{key}: classify at least one interface")
    eligible=footprint
    if exclusions:
        eligible=eligible.difference(unary_union([x[1] for x in exclusions]))
    # Reserving half the shared gap on either side also protects abutting grass polygons.
    legal=eligible.buffer(-(radius+gap/2))
    area=sum(t["geom"].intersection(eligible).area*t["ratio"] for t in tris)
    target=math.floor(area*density+.5)
    if target>100000:
        raise ValueError("split large domains into delivery tiles before sampling")
    palette={"base":anchor(samples,profile["base_quantile"]),"neighbor":anchor(samples,profile["neighbor_quantile"])}
    stable_seed=seed(f"{spec['seed']}/{key}")
    rng=random.Random(stable_seed)
    indices=list(range(len(tris)))
    weights=[t["area"] for t in tris]
    roots=[]
    grid={}
    spacing=2*radius+gap
    count=0
    while not legal.is_empty and len(roots)<target and count<max(200,target*100):
        count+=1
        tr=tris[rng.choices(indices,weights=weights)[0]]
        u,v=rng.random(),rng.random()
        if u+v>1:
            u,v=1-u,1-v
        w=[1-u-v,u,v]
        p=[sum(w[i]*tr["verts"][i][j] for i in range(3)) for j in range(3)]
        point=Point(p[:2])
        if not legal.covers(point) or point.distance(eligible.boundary)<radius+gap/2:
            continue
        gx,gy=(math.floor(q/spacing) for q in p[:2])
        if any(math.dist(p[:2],q)<spacing for x in range(gx-1,gx+2) for y in range(gy-1,gy+2)
               for q in grid.get((x,y),[])):
            continue
        edge_weights={}
        for e,line in edge_info:
            if e["mode"]!="hard_stop":
                distance=point.distance(line)
                if distance<e["transition_m"]:
                    edge_weights[e["id"]]=1-distance/e["transition_m"]
        # Optional deterministic density taper for a soft edge, using the same recorded profile.
        keep=1.
        for e,_ in edge_info:
            if e["mode"]=="inward_fade":
                floor=e["density_at_edge"]
                keep=min(keep,1-edge_weights.get(e["id"],0)*(1-floor))
        if keep<1 and rng.random()>keep:
            continue
        grid.setdefault((gx,gy),[]).append(p[:2])
        roots.append({"id":f"{key}/t{len(roots):05d}","root_xyz_m":p,"source_face":tr["id"],"barycentric":w,
                      "normal":tr["normal"],"yaw_radians":rng.random()*2*math.pi,"edge_weights":edge_weights,"leaves":[]})
    tally=leaf_palette(roots,binding["leaf_count"],palette,stable_seed)
    return {"id":key,"profile":d["profile"],"environment":env,"source":d["source"],
            "existing_layers":d.get("existing_layers",[]),"geometry_m":d["geometry_m"],
            "support":d["support"],"eligible_geometry_m":mapping(eligible),"eligible_surface_m2":area,
            "template":binding,"horizontal_envelope_m":radius,"target_tufts":target,"tufts_per_m2":density,"min_gap_m":gap,
            "status":"complete" if len(roots)==target else "capacity_shortfall","actual_tufts":len(roots),
            "seed64":str(stable_seed),"edges":d["edges"],"slots":slots,"palette":palette,
            "texture":profile["texture"],"UV":d["UV"],"leaf_tally":tally,"tufts":roots}


def compile_record(path):
    payload=path.read_bytes()
    spec=json.loads(payload)
    if spec["schema"]!="grass-domain-input/1" or spec["units"]!="metres" or spec["up"]!="+Z":
        raise ValueError("expected grass-domain-input/1, metres, +Z")
    domains=sorted(spec["domains"],key=lambda d:d["id"])
    unique={d["id"] for d in domains}
    if not domains or len(unique)!=len(domains):
        raise ValueError("expected nonempty unique domain IDs")
    textures={k:load_texture(v,path.parent) for k,v in spec["textures"].items()}
    exclusions=[(e["id"],polygon(e["geometry_m"])) for e in spec["exclusions"]]
    results=[]
    for d in domains:
        poly=polygon(d["geometry_m"])
        if any(poly.intersection(polygon(other["geometry_m"])).area>1e-8 for other in results):
            raise ValueError(f"{d['id']}: domain interiors overlap")
        prof=spec["profiles"][d["profile"]]
        results.append(compile_domain(d,prof,textures[prof["texture"]],spec["templates"][d["template"]],spec,exclusions))
    by_id={d["id"]:d for d in results}
    for d in results:
        for e in d["edges"]:
            if e["mode"]=="grass_blend":
                other=by_id.get(e["neighbor"])
                line=LineString(e["line_m"])
                if not other or other["id"]==d["id"] or not polygon(other["geometry_m"]).boundary.buffer(1e-6).covers(line):
                    raise ValueError("grass blend requires a real common edge")
                # Each side blends towards the same midpoint in linear RGB at distance zero.
                e["neighbor_base_srgb8"]=other["palette"]["base"]["srgb8"]
    return {"schema":VERSION,"units":"metres","up":"+Z","frame":spec["frame"],"source_pins":spec.get("source_pins",{}),
            "input_sha256":digest(payload),"art_approval":"pending","textures":spec["textures"],"exclusions":spec["exclusions"],
            "domains":results}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path)
    target=p.add_mutually_exclusive_group(required=True)
    target.add_argument("--out",type=Path)
    target.add_argument("--check",type=Path,help="Rebuild and compare every output byte to an existing ledger")
    args=p.parse_args()
    try:
        if args.out and args.out.resolve()==args.input.resolve():
            raise ValueError("input and output must differ")
        result=compile_record(args.input)
        data=(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()
        if args.check:
            if args.check.read_bytes()!=data:
                p.exit(1,"Replay mismatch: compiled output does not equal the supplied ledger.\n")
        else:
            from tempfile import NamedTemporaryFile
            with NamedTemporaryFile(dir=args.out.parent,delete=False) as f:
                f.write(data)
                temp=f.name
            os.replace(temp,args.out)
        print(json.dumps({"schema":VERSION,"sha256":digest(data),"domains":len(result["domains"]),
                          "tufts":sum(d["actual_tufts"] for d in result["domains"])}))
        return int(any(d["status"]!="complete" for d in result["domains"]))
    except (ValueError, KeyError, TypeError, OSError) as error:
        p.exit(2,f"Invalid grass input or asset: {error}\n")


if __name__=="__main__":
    sys.exit(main())
