"""Build the public catalog from the two exact R04 handoff ZIPs. Python 3.10+."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
ARCHIVES = {
    "indoor": ("IN", "6dc978adf1449541aefb5c2ecc441bd662a72bc197b498a1c27f0fff686a5eb4"),
    "objects": ("PR", "aff10b6577aa22ca7c14c89a4ec48f465a6b3f5807dfc8e48caf37b65c5d878b"),
}


def emit(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\r\n")


def unpack(scope, path):
    prefix, digest = ARCHIVES[scope]
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Wrong {scope} R04 archive digest")
    with ZipFile(path) as archive:
        manifest = json.loads(archive.read("manifest.json"))["sha256"]

        def verified(member):
            content = archive.read(member)
            if hashlib.sha256(content).hexdigest() != manifest[member]:
                raise ValueError(f"Unexpected digest for {member}")
            return json.loads(content)

        cores = verified("core.json")
        colors = {entry["id"]: entry for entry in verified("palettes.json")}
        if [row["id"] for row in cores] != [f"{prefix}-{i:03d}" for i in range(1,121)] or len(colors) != 360:
            raise ValueError(f"Incomplete {scope} core or palette set")
        groups, rows = {}, []
        for core in cores:
            key = core["id"]
            choices = [colors[pid] for pid in core["palette_ids"]]
            pack = verified(f"packs/{key}.json")
            if core != pack["core"] or choices != pack["palettes"]:
                raise ValueError(f"Independent pack disagrees for {key}")
            subject = core["subject"]
            group = groups.setdefault(subject, {
                "id": subject, "name": core["material_name"].split(" · ")[0], "materials": [],
            })
            group["materials"].append(key)
            rows.append({
                "id": key, "name": core["material_name"], "scope": scope, "subject": subject,
                "material_class": core["materialClass"], "parameters": core["parameters"],
                "roughness_sweep": core["roughness_trial_range"], "mechanism": core["mechanism"],
                "uv_and_channel": core["UV_and_channel"], "data_map_candidates": core["data_map_candidates"],
                "codex_prompt": core["codex_prompt"], "variant_support": core["variant_support"],
                "palettes": [{
                    "id": p["id"], "name": f"试配{'一二三'[p['option']-1]}", "rank": p["option"],
                    "application": "baseColor", "semantic_slots": p["slots"],
                } for p in choices],
            })
    index = {"scope": scope, "revision": "R04", "status": "design_candidate",
             "catalog": "../../catalog/r04.json", "groups": list(groups.values())}
    return rows, index


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for scope in ARCHIVES:
        parser.add_argument(f"--{scope}", type=Path, required=True, metavar="ZIP")
    parser.add_argument("--out", type=Path, default=ROOT)
    args = parser.parse_args()
    rows, indexes = [], {}
    for scope in ARCHIVES:
        scoped_rows, indexes[scope] = unpack(scope, getattr(args, scope))
        rows.extend(scoped_rows)
    for scope, index in indexes.items():
        emit(args.out / "materials" / scope / "index.json", index)
    emit(args.out / "catalog/r04.json", {
        "revision": "R04", "status": "design_candidate", "color_space": "sRGB",
        "palette_rank": "suggested_trial_order", "parameter_scope": "art_directed_start_not_physical_inference",
        "source_archive_sha256": {s: meta[1] for s, meta in ARCHIVES.items()}, "materials": rows,
    })


if __name__ == "__main__":
    main()
