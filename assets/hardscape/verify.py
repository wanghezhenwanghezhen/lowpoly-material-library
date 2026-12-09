"""Check shipped data bytes, physical normals, tactile profiles and flower border ports."""
import hashlib
import json
from collections import Counter
from pathlib import Path
import numpy as np
from PIL import Image
from designs import FAMILIES, designs
from generate import ROOT, grid, normals, save_json
from surfaces import evaluate

def read(p): return json.loads(p.read_bytes())

def ports(left,right):
    # 3 mm inside the cement edge. 90-degree corners meet E/S tangents.
    left=np.array(Image.open(left).convert("RGB")).astype(float)
    right=np.array(Image.open(right).convert("RGB")).astype(float)
    delta=4
    return [float(np.abs(left[:,-delta]-right[:,delta-1]).mean()),
            float(np.abs(left[-delta,:]-right[:,delta-1]).mean())]

def run():
    idx=read(ROOT/"index.json")["materials"]
    keys=[s["id"] for s in designs()]
    assert keys==[r["id"] for r in idx] and len(set(keys))==140
    base_hashes=set(); max_angle=0; max_phase=0; gaps=[];tactile=[]
    for s,r in zip(designs(),idx,strict=True):
        directory=ROOT/s["id"]; m=read(directory/"material.json");images={}
        for name,signature in m["maps_sha256"].items():
            file=directory/name
            assert hashlib.sha256(file.read_bytes()).hexdigest()==signature
            with Image.open(file) as img:
                assert list(img.size)==m["resolution_px"]
                assert (img.mode=="I;16") if name=="height.png" else img.mode=="RGB"
                images[name]=np.array(img)
        assert set(images)=={"basecolor.png","normal.png","orm.png","height.png"}
        base_hashes.add(m["maps_sha256"]["basecolor.png"])
        h=images["height.png"].astype(float)/65535;lo,hi=m["height_range_mm"];h=lo+h*(hi-lo)
        n=images["normal.png"].astype(float)/127.5-1
        n=n/np.linalg.norm(n,axis=-1,keepdims=True)
        derived=normals(h,s["period_mm"]/len(h))
        angle=float(np.rad2deg(np.arccos(np.clip(np.sum(n*derived,axis=-1),-1,1))).max())
        assert angle<.50,(s["id"],angle)
        max_angle=max(angle,max_angle)
        assert np.ptp(h)>.3 and np.std(images["basecolor.png"].astype(float),axis=(0,1)).max()>1
        # Re-evaluate at fractional texel centres straddling the UV tile boundary.
        u,v=grid(64); offset=5
        a=evaluate(s,u,v); b=evaluate(s,u+offset/64,v-offset/64)
        for channel in (0,1,2):
            delta=float(np.max(np.abs(np.roll(a[channel],(offset,-offset),(0,1))-b[channel])))
            max_phase=max(max_phase,delta);assert delta<.00001,(s["id"],delta)
        if s["family"]=="tactile":
            count=[3,4,5,4,6][s["pattern"]]
            scan=h[int(len(h)*(.25 if s["pattern"]<3 else .5/count))]
            peaks=scan>2
            runs=int(np.count_nonzero(peaks & ~np.roll(peaks,1)))
            assert runs==count,(s["id"],runs,count)
            tactile.append({"id":s["id"],"features_across_U":runs})
        if s["family"]=="motif" and s["finish"]==3:
            neighbor=keys[keys.index(s["id"])-1]
            result=ports(directory/"basecolor.png",ROOT/neighbor/"basecolor.png")
            assert max(result)<9,(s["id"],result)
            gaps.append({"corner":s["id"],"straight":neighbor,"rgb_mean_E_S":result})
    assert len(base_hashes)==140
    baseline=read(ROOT/"baseline.json")
    prior=baseline["recipe_ids"]+baseline["pbr_ids"]+baseline["variant_ids"]
    assert len(set(prior))==35 and (len(prior)+len(keys))==len(prior)*5
    repo=ROOT.parents[1]
    r03={x["id"] for x in read(repo/"catalog/r03.json")["materials"]}
    old={x["id"] for x in read(repo/"assets/paving/index.json")["materials"]}
    assert set(baseline["recipe_ids"])<=r03 and set(baseline["pbr_ids"])==old
    assert all((repo/"assets/paving/motifs-lowpoly"/(k.removesuffix("-lp")+".png")).is_file() for k in baseline["variant_ids"])
    return {"original_entries":len(prior),"expanded_entries":len(prior)+len(keys),"new_sets":len(keys),"map_files":4*len(keys),
            "unique_albedos":len(base_hashes),"family_counts":dict(Counter(r["group"] for r in idx)),
            "normal_max_error_deg":max_angle,"uv_translation_max_arithmetic_error":max_phase,
            "patterned_corner_pairs":gaps,"tactile_profiles":tactile,"units":"mm","application":"game art candidate"}

if __name__=="__main__":
    result=run();save_json(ROOT/"verification.json",result)
    print(result["expanded_entries"],"entries;",result["map_files"],"maps; max normal error",round(result["normal_max_error_deg"],3))
