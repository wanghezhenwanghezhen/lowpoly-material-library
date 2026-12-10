"""Build one continuous, independently switchable band of turf leaves beneath existing grass crowns."""
import argparse
from array import array
from collections import defaultdict
import json
import math
from pathlib import Path
import sys

from shapely.geometry import LineString, Point, box, shape, mapping
from shapely.ops import unary_union

from grass_modules import DEFAULT_ASSETS, atom, choose_module, mesh_leaf, read, seeded, sha, support


def core_radius(crown, rules):
    return max(rules["macroCoreMinM"],min(rules["macroCoreMaxM"],crown["staticRadiusLimitM"]*rules["macroCoreRadiusFraction"]))


def open_patches(domain, macro_rules):
    """Use the established dry-module classification along the site's long axis."""
    geom=shape(domain["eligible_geometry_m"])
    if "patch" not in macro_rules["domains"][domain["environment"]["moisture"]]:
        return []
    x0,y0,x1,y1=geom.bounds
    horizontal=x1-x0>=y1-y0
    # Boundaries are sampled with the same macro classifier, so drift is detected by the caller.
    pieces=[]
    for a,b in ((.18,.46),(.85,1.0)):
        slab=box(x0+a*(x1-x0),y0,x0+b*(x1-x0),y1) if horizontal else box(x0,y0+a*(y1-y0),x1,y0+b*(y1-y0))
        pieces.append(geom.intersection(slab))
    return pieces


def sites_for_domain(domain, crowns, rules, macro_rules):
    eligible=shape(domain["eligible_geometry_m"])
    bounds=eligible.bounds
    cores=[(Point(row["rootXYZM"][:2]),core_radius(row,rules)) for row in crowns]
    exclusion=[p.buffer(r,quad_segs=24) for p,r in cores]
    sparse=open_patches(domain,macro_rules)
    available=eligible.difference(unary_union(exclusion+sparse))
    shore=[LineString(e["line_m"]) for e in domain["edges"] if e["mode"]=="inward_fade"]
    params=rules["moduleSettings"]
    default=macro_rules["domains"][domain["environment"]["moisture"]]["default"]
    pitch=params[default]["pitchM"]
    sites=[]
    for gx in range(math.floor(bounds[0]/pitch),math.ceil(bounds[2]/pitch)):
        for gy in range(math.floor(bounds[1]/pitch),math.ceil(bounds[3]/pitch)):
            tag=f'{domain["seed64"]}/sward-v1/{gx}/{gy}'
            rng=seeded(tag)
            x=(gx+.5+rng.uniform(-.38,.38))*pitch
            y=(gy+.5+rng.uniform(-.38,.38))*pitch
            pt=Point(x,y)
            if not available.covers(pt):
                continue
            kind=choose_module(domain,{"root_xyz_m":[x,y]},macro_rules,shore,bounds)
            conf=params[kind]
            if conf.get("preserveBareBands"):
                continue
            if abs(conf["pitchM"]-pitch)>1e-12:
                raise ValueError("Use one cell pitch within each contiguous moisture domain")
            # The exact circular distance also protects the small chord error of polygonized core holes.
            clearance=min(pt.distance(available.boundary),min((pt.distance(p)-r for p,r in cores),default=math.inf))
            free=clearance-rules["windMarginM"]-rules["edgeSlackM"]
            if free<rules["minimumLeafReachM"]:
                continue
            face,root,normal,w=support(x,y,domain)
            n=rng.randint(*conf["leaves"])
            sites.append({"id":f'{domain["id"]}/s{gx}.{gy}',"domain":domain["id"],"module":kind,
                          "rootXYZM":root,"supportFace":face,"barycentric":w,"normal":normal,
                          "staticRadiusLimitM":min(.077,free),"leafCount":n,"seedKey":tag})
    return sites,{"id":domain["id"],"seed64":domain["seed64"],"pitchM":pitch,"eligibleXYM2":eligible.area,
                  "coreExclusions":[{"macro":c["id"],"xyM":c["rootXYZM"][:2],"radiusM":core_radius(c,rules)} for c in crowns],
                  "preservedSparsePatches":[mapping(p) for p in sparse],"availableBeforeEdgeSetbackM2":available.area}


def domain_colors(total,seed64):
    groups=["base"]*((total+1)//2)+["neighbor"]*(total//2)
    seeded(seed64+"/sward-v1/colors").shuffle(groups)
    return iter(groups)


def build(ledger_file, macro_file, assets):
    ledger=read(ledger_file)
    macro=read(macro_file)
    if ledger["schema"]!="grass-domain/1" or macro["schema"]!="grass-module-mesh/2" or macro["provenance"]["ledgerSHA256"]!=sha(ledger_file.read_bytes()):
        raise ValueError("Expected matching domain ledger and frozen macro-layer manifest")
    if macro["binary"]["sha256"]!=sha((macro_file.parent/macro["binary"]["file"]).read_bytes()):
        raise ValueError("Macro mesh binary has changed")
    shape_file=assets/"leaf-prefabs.json"
    macro_rule_file=assets/"module-rules.json"
    for path,key in [(shape_file,"prefabsSHA256"),(macro_rule_file,"rulesSHA256")]:
        if sha(path.read_bytes())!=macro["provenance"][key]:
            raise ValueError("Macro template or rules version mismatch")
    rules_file=assets/"sward-rules.json"
    choices=read(rules_file);macro_rules=read(macro_rule_file)
    prefabs=read(shape_file)["models"]
    pref_names=list(sorted(prefabs))
    sites=[];records=[];groups=[];domain_data=[]
    position=array("f");color=array("f");uv=array("f");height=array("f");indices=array("I")
    for domain in sorted(ledger["domains"],key=lambda r:r["id"]):
        crowns=[c for c in macro["macros"] if c["domain"]==domain["id"]]
        grid,info=sites_for_domain(domain,crowns,choices,macro_rules)
        grid.sort(key=lambda r:(r["module"],r["id"]))
        total=sum(s["leafCount"] for s in grid)
        palette=domain_colors(total,domain["seed64"])
        for cell in grid:
            module=cell["module"];conf=choices["moduleSettings"][module]
            layer="sward-"+module
            if not groups or (groups[-1]["domain"],groups[-1]["module"])!=(domain["id"],module):
                groups.append({"domain":domain["id"],"module":module,"layer":layer,"firstIndex":len(indices),"indexCount":0,"leafCount":0})
            cell["firstLeaf"]=len(records)
            cid=len(sites)
            rng=seeded(cell["seedKey"]+"/blades")
            x,y,_=cell["rootXYZM"]
            # Broad-scale directional trend and local variation coexist in the basal tillers.
            axis=.8*math.sin(x*2.8+y*.9)+.62*math.cos(y*2.2-x*.5)+rng.uniform(-1.05,1.05)
            for j in range(cell["leafCount"]):
                prefab=rng.choice(conf["prefabs"])
                grp=next(palette)
                blade={"id":cell["id"]+f"/{j}","normal":cell["normal"],"rootXYZM":cell["rootXYZM"],
                    "heightM":rng.uniform(*conf["heightM"]),"widthM":rng.uniform(*conf["widthM"]),"reachM":rng.uniform(*conf["reachM"]),
                    "yawRadians":axis+j*2.3999632297+rng.uniform(-.35,.35),"hueDelta":rng.uniform(-.016,.016),
                    "anchorSRGB8":domain["palette"][grp]["srgb8"]}
                model=prefabs[prefab]
                p,c=mesh_leaf(blade,model,cell,macro_rules["modules"][module])
                fv=len(position)//3;fi=len(indices)
                position.extend(k for row in p for k in row)
                color.extend(k for row in c for k in row)
                uv.extend(k for row in model["uv"] for k in row)
                height.extend(row[1] for row in model["uv"])
                indices.extend(fv+k for tri in model["triangles"] for k in tri)
                ni=len(indices)-fi
                records.append([cid,j,pref_names.index(prefab),int(grp=="neighbor"),fv,len(p),fi,ni,round(blade["hueDelta"],8)])
                groups[-1]["leafCount"]+=1; groups[-1]["indexCount"]+=ni
            sites.append(cell)
        domain_data.append(dict(info,actualLeaves=total,sites=len(grid),palette=domain["palette"]))
    data=bytearray(); attrs={}
    for name,arr,size,typ in [("position",position,3,"float32"),("color",color,3,"float32"),("uv",uv,2,"float32"),("heightT",height,1,"float32"),("index",indices,1,"uint32")]:
        if arr.itemsize!=4:
            raise ValueError("Encoder requires 32-bit float and uint arrays")
        attrs[name]={"byteOffset":len(data),"itemSize":size,"count":len(arr)//size,"componentType":typ}
        if sys.byteorder!="little":arr.byteswap()
        data.extend(arr.tobytes())
    manifest={"schema":"grass-sward-mesh/1","units":"metres","up":"+Z","colorSpace":"linear-sRGB","doubleSided":True,
        "purpose":"Centimetre-scale grass surface. Draw once alongside the frozen tall macro layer, using the same mesh in all material styles.",
        "binary":{"file":"grass-sward.bin","sha256":sha(data),"byteLength":len(data),"endianness":"little"},
        "provenance":{"ledgerSHA256":sha(ledger_file.read_bytes()),"macroManifestSHA256":sha(macro_file.read_bytes()),"macroBinarySHA256":macro["binary"]["sha256"],
                      "swardCompilerSHA256":sha(Path(__file__).read_bytes()),"macroCompilerSHA256":sha(Path(__file__).with_name("grass_modules.py").read_bytes()),
                      "rulesSHA256":sha(rules_file.read_bytes()),"prefabsSHA256":sha(shape_file.read_bytes())},
        "windMarginM":choices["windMarginM"],"attributes":{k:v for k,v in attrs.items() if k!="index"},"index":attrs["index"],"groups":groups,
        "domains":domain_data,"sites":sites,"prefabs":pref_names,"leafColumns":["site","ordinal","prefab","anchorGroup0Base1Neighbor","firstVertex","vertexCount","firstIndex","indexCount","hueDelta"],
        "leaves":records}
    return bytes(data),(json.dumps(manifest,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n").encode()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger",type=Path);parser.add_argument("macro",type=Path);parser.add_argument("--assets",type=Path,default=DEFAULT_ASSETS)
    mode=parser.add_mutually_exclusive_group(required=True);mode.add_argument("--out",type=Path);mode.add_argument("--check",type=Path)
    args=parser.parse_args()
    try:
        data,manifest=build(args.ledger,args.macro,args.assets)
        target=args.out or args.check
        files=[(target/"grass-sward.bin",data),(target/"grass-sward.json",manifest)]
        if args.check:
            if any(p.read_bytes()!=b for p,b in files):parser.exit(1,"Sward replay mismatch.\n")
        else:
            target.mkdir(exist_ok=True,parents=True)
            for p,b in files:atom(p,b)
        print(json.dumps({"meshSHA256":sha(data),"manifestSHA256":sha(manifest)}))
    except (ValueError,OSError,TypeError,KeyError) as error:
        parser.exit(2,f"Invalid sward inputs: {error}\n")


if __name__=="__main__":
    main()
