"""Build the offline navigation index from the public catalogs. Run after catalog changes."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
def read(name):
    return json.loads((ROOT / name).read_bytes())

# The order here also sets the button order.
TREE = {
    "outdoor": ["室外材质", {"hard":"硬质铺地", "soft":"软质铺地", "water":"水体与岸线", "plant":"植物", "terrain":"地形与山石", "building":"建筑表面", "fixture":"构筑、设施与器物"}],
    "indoor": ["室内材质", {"hard":"硬质铺地", "soft":"软质铺地", "wall":"墙面与顶棚", "joinery":"木作与家具", "textile":"织物与纸饰面", "fittings":"五金与照明"}],
    "objects": ["物件材质", {"hard":"硬质材料", "soft":"软质材料", "fluid":"流体材料"}],
    "prefab": ["预制单元", {"pbr":"PBR", "pattern":"图案", "grass":"草", "water":"水"}],
}
INDOOR = {
    "hard":"stone.tile wood.plank wood.parquet",
    "soft":"textile.tatami textile.rug",
    "wall":"paint.wall plaster.relief plaster.smooth drywall.tile stone.masonry ceramic.walltile",
    "joinery":"wood.panel wood.trim wood.louver wood.veneer wood.furniture paint.panel laminate.panel",
    "textile":"linen.cover textile.quilt textile.drape textile.upholstery paper.translucent paper.coated paper.carton",
    "fittings":"metal.frame metal.panel metal.satin light.diffuser light.strip",
}
INDOOR_BY_SUBJECT = {s:k for k,subjects in INDOOR.items() for s in subjects.split()}
OBJECT_SOFT = set("plastic.wrap rubber.tire textile.furniture textile.fabric paper.label paper.print food.bread".split())
HARD_RECIPES = {
    "花砖":[10,93], "盲道":[11], "沙砾":[24,50], "鹅卵石路":[85],
    "地砖":[9,53,104,114], "石板与透水铺面":[8,27,41],
    "木铺面":[15], "道路及配套":[31,32,36,82,94,98],
}
R03_HARD = {f"M-{i:03}":family for family,ids in HARD_RECIPES.items() for i in ids}
SOFT_SURFACES = {
    "草皮与草垫":[57,91], "泥土与种植床":[34,64,71,118],
    "地被与落叶":[70,86], "积雪覆层":[77],
}
R03_SOFT = {f"M-{i:03}":family for family,ids in SOFT_SURFACES.items() for i in ids}
LEGACY_PBR = {"bed":"沙砾","flower_border":"花砖","flower_corner":"花砖","flower_field":"花砖",
              "metal":"道路及配套","pebble":"鹅卵石路","pebble_alt":"鹅卵石路","pebble_light":"鹅卵石路",
              "stone":"石板与透水铺面","stone_edge":"石板与透水铺面","wood":"木铺面","wood_end":"木铺面"}
entries = {}
def add(key,name,kind,source,*paths):
    assert key not in entries and all(b in TREE[a][1] and c for a,b,c in paths), (key,paths)
    entries[key] = {"name":name,"kind":kind,"source":source,"paths":paths}

legacy = read("materials/outdoor/index.json")["groups"]
groups = {key:g["name"] for g in legacy for key in g["materials"]}
for row in read("catalog/r03.json")["materials"]:
    key = row["id"]
    group = groups.get(key)
    extra = []
    if key in R03_HARD: branch,leaf="hard",R03_HARD[key]
    elif key in R03_SOFT: branch,leaf="soft",R03_SOFT[key]
    elif group=="水体与岸线": branch,leaf="water",("岸线泡沫" if key=="M-108" else "流动水" if key=="M-109" else "浅水与静水")
    elif group=="树冠与叶片": branch,leaf="plant",group
    elif group in ("屋面与遮棚","外墙与门窗"): branch,leaf="building",group
    elif group=="地形与地被": branch,leaf="terrain","岩体与地形"
    elif key=="M-089":
        branch,leaf="water","容器水层"
        extra.append(("objects","fluid","容器内液体"))
    else:
        branch,leaf="fixture",group or "通用部件表面"
    add(key,row["name"],"R03 配方","catalog/r03.json",("outdoor",branch,leaf),*extra)
    entries[key]["recipe"] = {field:row[field] for field in ("material_class","mechanism","parameters")}

for folder in ("paving","hardscape"):
    for r in read(f"assets/{folder}/index.json")["materials"]:
        key=r["id"]
        family=r.get("group") or LEGACY_PBR[key]
        paths=[("outdoor","hard",family),("prefab","pbr",family)]
        if family=="花砖":
            paths.append(("prefab","pattern","花砖 · 四通道"))
        add(key,r["name"],"PBR",f"assets/{folder}/"+r["metadata"],*paths)
for key in read("assets/hardscape/baseline.json")["variant_ids"]:
    parent=key.removesuffix("-lp")
    add(key,entries[parent]["name"]+" · 两色","双色花砖","assets/paving/motifs-lowpoly/"+parent+".png",
        ("outdoor","hard","花砖"),("prefab","pattern","花砖 · 双色"))
for row in read("catalog/r04.json")["materials"]:
    scope=row["scope"];subject=row["subject"]
    if scope=="indoor":
        branch=INDOOR_BY_SUBJECT[subject]
    else:
        branch="soft" if subject in OBJECT_SOFT else "hard"
        if row["id"]=="PR-011": branch="soft"  # flexible button face
        if row["id"] in {"PR-116","PR-118","PR-120"}: branch="hard"  # rigid cover, crust or sugar shell
    add(row["id"],row["name"],"R04 配方","assets/r04/index.html#id="+row["id"],
        (scope,branch,row["name"].split(" · ")[0]))
for key,name,branch,leaf,unit,variant,url in [
    ("B-WATER","浅水 · 池底折射与水面细波","water","浅水与静水","water","浅水池","assets/water/motion.webp"),
    ("B-GRASS-WET","湿岸草皮 · 贴地短叶与湿岸高草","soft","草皮与草垫","grass","湿岸草皮","assets/grass/demo.html"),
    ("B-GRASS-DRY","南侧干草皮 · 枯草底纹与疏斑","soft","草皮与草垫","grass","干草皮","assets/grass/demo.html"),
]:
    add(key,name,"场地实帧",url,("outdoor",branch,leaf),("prefab",unit,variant))
assert len(entries)==518
assert set(R03_HARD)==set(read("assets/hardscape/baseline.json")["recipe_ids"])
assert all((ROOT/r["source"].split("#")[0]).is_file() for r in entries.values())
directory={"tree":TREE,"entries":entries}
out=ROOT/"catalog/directory.js"
out.write_bytes(("window.materialDirectory = "+json.dumps(directory,ensure_ascii=False,separators=(",",":"))+";\n").encode())
print(len(entries),"distinct materials indexed")
