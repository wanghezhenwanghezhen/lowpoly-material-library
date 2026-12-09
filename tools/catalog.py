"""Find a material or list an outdoor group. Requires Python 3.10+."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="?", default="", help="Material ID or Chinese name fragment")
    parser.add_argument("--group", choices=["roof","facade","paving","terrain","vegetation","water","fixtures","hardscape"])
    parser.add_argument("--palette", choices=[1,2,3], type=int, help="Print one palette of an exact material ID")
    options = parser.parse_args()
    catalog = read("catalog/r03.json")["materials"]
    if options.palette is not None:
        matches = [r for r in catalog if r["id"] == options.query.upper()]
        if not matches:
            parser.error("--palette needs an exact material ID")
        row = matches[0]
        result = {"material":row["id"],"class":row["material_class"],"parameters":row["parameters"],
                  "palette":row["palettes"][options.palette - 1]}
        if options.group:
            parser.error("Use a material ID and palette, or list a group")
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return
    if options.group == "hardscape" or not options.group:
        baseline = read("assets/hardscape/baseline.json")
        if options.group == "hardscape":
            catalog = [r for r in catalog if r["id"] in baseline["recipe_ids"]]
        for directory in ("paving","hardscape"):
            for record in read(f"assets/{directory}/index.json")["materials"]:
                catalog.append({**record,"material_class":"PBR","metadata":f"assets/{directory}/"+record["metadata"]})
        for key in baseline["variant_ids"]:
            parent = key.removesuffix("-lp")
            original = next(r for r in catalog if r["id"]==parent)
            catalog.append({**original,"id":key,"name":original["name"]+" · 两色",
                            "material_class":"PBR base-color variant","basecolor":"assets/paving/motifs-lowpoly/"+parent+".png"})
    elif options.group:
        groups = read("materials/outdoor/index.json")["groups"]
        members = next(g["materials"] for g in groups if g["id"] == options.group)
        catalog = [r for r in catalog if r["id"] in members]
    matches = [r for r in catalog if options.query.casefold() in r["id"].casefold() or
               options.query in r["name"] or options.query in r.get("group","")]
    if not matches:
        parser.exit(1, "No matching material.\n")
    if len(matches) == 1:
        print(json.dumps(matches[0],ensure_ascii=False,indent=2))
    else:
        for row in matches:
            print(row["id"],row["name"],row["material_class"],sep="\t")


if __name__ == "__main__":
    main()
