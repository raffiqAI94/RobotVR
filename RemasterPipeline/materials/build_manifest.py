#!/usr/bin/env python3
"""Write RemasterPipeline/out/materials/manifest.json from the per-material and per-HDRI JSON files."""
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "out" / "materials"


def main():
    rec = json.loads((HERE / "recipes.json").read_text())
    order = [m["id"] for m in rec["materials"]]
    mats, total = [], 0
    for mid in order:
        p = OUT / mid / f"{mid}.json"
        if mid == "glass":
            g = json.loads((OUT / "glass" / "glass.json").read_text())
            mats.append({"id": "glass", "spec_material": True, "files": {"recommendations": "glass/glass.json"},
                         "tile_size_m": None, "resolution": None, "source": "none (URP values only)",
                         "variants": list(g["variants"].keys())})
            continue
        if not p.exists():
            continue
        j = json.loads(p.read_text())
        files = {k: f"{mid}/{v['file']}" for k, v in j["files"].items()}
        size = sum(v["bytes"] for v in j["files"].values())
        total += size
        src = j["source"]
        mats.append({
            "id": mid, "spec_material": j["spec_material"], "decal": bool(next((m.get("decal") for m in rec["materials"] if m["id"] == mid), False)),
            "source": {"provider": src.get("provider"), "asset": src.get("asset") or src.get("recipe"), "page_url": src.get("page_url"),
                       "licence": src.get("licence")},
            "tile_size_m": j["tile_size_m"], "tile_size_basis": j["tile_size_basis"], "resolution": j["resolution"],
            "texel_mm": (round(j["tile_size_m"][0] * 1000 / j["resolution"][0], 3) if isinstance(j["tile_size_m"], list)
                         else round(j["tile_size_m"] * 1000 / j["resolution"][0], 3)),
            "files": files, "colour_spaces": j["colour_spaces"], "bytes": size,
            "roughness_out_p5_p95": [j["roughness"]["output_stats"]["p5"], j["roughness"]["output_stats"]["p95"]],
            "roughness_spec_range": j["roughness"]["spec_range"], "roughness_fits": j["roughness"]["output_fits_range"],
            "metallic_mean": j["metallic"]["stats"]["mean"],
            "albedo_luma_mean_srgb": j["albedo"]["output"]["luma_srgb"]["mean"],
            "metadata": f"{mid}/{mid}.json",
        })
    hdris = []
    for h in rec["hdris"]:
        p = OUT / "hdri" / f"{h['name']}.json"
        if not p.exists():
            continue
        j = json.loads(p.read_text())
        size = sum(v["bytes"] for v in j["files"].values())
        total += size + p.stat().st_size
        hdris.append({"name": h["name"], "role": h["role"], "files": {k: f"hdri/{v['file']}" for k, v in j["files"].items()},
                      "metadata": f"hdri/{h['name']}.json", "resolution": j["resolution"],
                      "sun_elevation_deg": j["sun"]["elevation_deg"], "sun_direction_unity_rotation0": j["sun"]["direction_unity_world_rotation0"],
                      "directional_light_euler_rotation0": j["sun"]["directional_light_euler_rotation0"],
                      "horizon_elevation_deg": j["horizon"]["elevation_deg"], "licence": j["source"]["licence"],
                      "page_url": j["source"]["page_url"], "bytes": size})
    for p in OUT.glob("*/*.json"):
        total += p.stat().st_size
    man = {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generator": "RemasterPipeline/materials/{fetch_sources,pack_urp,process_hdri,contact_sheet,build_manifest}.py",
        "target": "Unity 6000.3 URP 17.3 Lit, Linear colour space",
        "conventions": {
            "BaseColor": "sRGB, 8-bit RGB (RGBA where alpha = cut-out or decal coverage)",
            "Normal": "linear, tangent space, OpenGL / Y+ (Unity), import as Normal map, no green flip",
            "MetallicSmoothness": "linear RGBA: R metallic, G restrained AO, B metallic copy, A smoothness (1 - roughness); URP Lit Smoothness Source = Metallic Alpha. URP Lit samples occlusion from .g, so this texture can also be the Occlusion Map (do not assume G = metallic)",
            "Occlusion": "linear, restrained AO (1 - 0.5 * (1 - ao)) in RGB",
            "Height": "linear 16-bit grey, optional",
            "tiling": "tile_size_m = real-world width of one repeat; with UVs in metres set material tiling = 1 / tile_size_m",
            "verified": "channel use checked in Library/PackageCache/com.unity.render-pipelines.universal@bfa640259dae/Shaders/LitInput.hlsl (SampleOcclusion .g, SAMPLE_METALLICSPECULAR r/a)",
        },
        "materials": mats,
        "hdris": hdris,
        "skipped": [{"id": m["id"], "reason": m["why"]} for m in rec["materials"] if m["provider"] == "skipped"],
        "contact_sheet": "contact_sheet.jpg",
        "total_bytes_out": total,
        "licence_ledger": "docs/uae-remaster/licences.md",
    }
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1))
    print(f"{len(mats)} materials, {len(hdris)} hdris, {total/1e6:.1f} MB")


if __name__ == "__main__":
    main()
