#!/usr/bin/env python3
"""Download the CC0 sources named in recipes.json (Poly Haven / ambientCG only).

Usage:  python3 -I fetch_sources.py [id ...] [--hdri] [--licence]
  ids      material ids from recipes.json (default: all with provider polyhaven/ambientcg)
  --hdri   also fetch the HDRIs listed in recipes.json
  --licence  snapshot the site licence statements into sources/_licence/

Rules (approved 2026-11-28): plain GET requests, generic User-Agent, nothing sent about the
project or user. Downloads are untrusted data: each goes into sources/<id>/ (zip archives into
sources/<id>/archive/), nothing from them is executed, zip members are checked before extraction
with the zipfile module and only image files are extracted. A source.json next to the files
records URL, asset, licence, date and SHA-256 per file.
"""
import hashlib, json, os, re, sys, time, urllib.request, zipfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "sources"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}
LICENCE = "CC0 1.0 Universal (public domain dedication)"
LICENCE_URL = {"polyhaven": "https://polyhaven.com/license", "ambientcg": "https://docs.ambientcg.com/license/"}
IMG_EXT = (".png", ".jpg", ".jpeg")
TODAY = datetime.now(timezone.utc).strftime("%Y-%m-%d")


def get(url, timeout=300):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read(), r.geturl()
        except Exception as e:  # network hiccup: retry with backoff
            if attempt == 3:
                raise
            print("  retry", url, e)
            time.sleep(3 * (attempt + 1))


def get_json(url):
    data, _ = get(url, 120)
    return json.loads(data)


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_bytes(data)
    tmp.replace(path)


def safe_extract(zpath, dest):
    """Extract only image members after validating names; returns list of extracted names."""
    out = []
    with zipfile.ZipFile(zpath) as z:
        infos = z.infolist()
        total = sum(i.file_size for i in infos)
        if total > 2_000_000_000:
            raise RuntimeError(f"{zpath}: uncompressed size {total} too large")
        for i in infos:
            n = i.filename
            if n.startswith(("/", "\\")) or ".." in Path(n).parts or ":" in n or "\\" in n:
                raise RuntimeError(f"{zpath}: unsafe member name {n!r}")
            mode = (i.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                raise RuntimeError(f"{zpath}: symlink member {n!r}")
        dest.mkdir(parents=True, exist_ok=True)
        for i in infos:
            n = i.filename
            if i.is_dir() or not n.lower().endswith(IMG_EXT) or "/" in n:
                continue  # skip non-images (usd/mtlx/tres) and nested paths
            data = z.read(i)
            save(dest / Path(n).name, data)
            out.append(Path(n).name)
    return out


def ph_texture(m):
    asset, res = m["asset"], m["dl"]
    files = get_json(f"https://api.polyhaven.com/files/{asset}")
    info = get_json(f"https://api.polyhaven.com/info/{asset}")
    d = SRC / m["id"]
    recs = []
    for key in ("Diffuse", "nor_gl", "Rough", "AO", "Displacement", "Metal", "arm"):
        if key not in files or res not in files[key]:
            continue
        ent = files[key][res].get("png") or files[key][res].get("jpg")
        url = ent["url"]
        data, final = get(url)
        if hashlib.md5(data).hexdigest() != ent["md5"]:
            raise RuntimeError(f"md5 mismatch for {url}")
        fn = url.rsplit("/", 1)[1]
        save(d / fn, data)
        recs.append({"map": key, "file": fn, "url": url, "bytes": len(data), "sha256": sha256(data),
                     "md5_verified_against_api": ent["md5"]})
        print(f"  {fn} {len(data)/1e6:.1f} MB")
    return {"provider": "Poly Haven", "asset": asset, "asset_name": info.get("name"),
            "page_url": f"https://polyhaven.com/a/{asset}",
            "api_urls": [f"https://api.polyhaven.com/files/{asset}", f"https://api.polyhaven.com/info/{asset}"],
            "authors": info.get("authors"), "dimensions_mm": info.get("dimensions"), "scale": info.get("scale"),
            "files_hash_api": info.get("files_hash"), "resolution": res, "files": recs}


_ACG = None


def acg_catalog():
    global _ACG
    if _ACG is None:
        _ACG = {}
        for t in ("Material", "Decal", "Atlas"):
            off = 0
            while True:
                j = get_json(f"https://ambientcg.com/api/v2/full_json?type={t}&limit=500&offset={off}"
                             "&include=downloadData,tagData,dimensionsData,displayData")
                for a in j["foundAssets"]:
                    _ACG[a["assetId"]] = a
                off += 500
                if off >= j["numberOfResults"]:
                    break
    return _ACG


def acg_material(m):
    asset, attr = m["asset"], m["dl"]
    a = acg_catalog()[asset]
    dl = None
    for folder in a["downloadFolders"].values():
        for cat in folder["downloadFiletypeCategories"].values():
            for e in cat["downloads"]:
                if e["attribute"] == attr:
                    dl = e
    if dl is None:
        raise RuntimeError(f"{asset}: no {attr} download")
    d = SRC / m["id"]
    data, final = get(dl["fullDownloadPath"])
    if dl.get("size") and len(data) != dl["size"]:
        raise RuntimeError(f"{asset}: size {len(data)} != api {dl['size']}")
    zp = d / "archive" / dl["fileName"]
    save(zp, data)
    names = safe_extract(zp, d / "extracted")
    print(f"  {dl['fileName']} {len(data)/1e6:.1f} MB -> {len(names)} images")
    ext = [{"file": "extracted/" + n, "bytes": (d / "extracted" / n).stat().st_size,
            "sha256": sha256((d / "extracted" / n).read_bytes())} for n in sorted(names)]
    return {"provider": "ambientCG", "asset": asset, "asset_name": a.get("displayName"),
            "page_url": f"https://ambientcg.com/view?id={asset}",
            "api_url": "https://ambientcg.com/api/v2/full_json",
            "category": a.get("displayCategory"), "dimensions_cm": [a.get("dimensionX"), a.get("dimensionY")],
            "release_date": a.get("releaseDate"), "maps": a.get("maps"), "resolution": attr,
            "files": [{"map": "archive", "file": "archive/" + dl["fileName"], "url": dl["fullDownloadPath"],
                       "final_url": final, "bytes": len(data), "sha256": sha256(data),
                       "size_verified_against_api": dl.get("size")}],
            "extracted": ext}


def ph_hdri(h):
    name, res = h["name"], h["res"]
    files = get_json(f"https://api.polyhaven.com/files/{name}")
    info = get_json(f"https://api.polyhaven.com/info/{name}")
    ent = files["hdri"][res]["hdr"]
    data, final = get(ent["url"])
    if hashlib.md5(data).hexdigest() != ent["md5"]:
        raise RuntimeError(f"md5 mismatch {ent['url']}")
    d = SRC / "hdri" / name
    fn = ent["url"].rsplit("/", 1)[1]
    save(d / fn, data)
    print(f"  {fn} {len(data)/1e6:.1f} MB")
    rec = {"provider": "Poly Haven", "asset": name, "asset_name": info.get("name"), "kind": "hdri",
           "page_url": f"https://polyhaven.com/a/{name}",
           "api_urls": [f"https://api.polyhaven.com/files/{name}", f"https://api.polyhaven.com/info/{name}"],
           "authors": info.get("authors"), "date_taken_unix": info.get("date_taken"), "coords": info.get("coords"),
           "evs_cap": info.get("evs_cap"), "whitebalance": info.get("whitebalance"),
           "categories": info.get("categories"), "description": info.get("description"),
           "files_hash_api": info.get("files_hash"), "resolution": res,
           "files": [{"map": "hdr", "file": fn, "url": ent["url"], "bytes": len(data), "sha256": sha256(data),
                      "md5_verified_against_api": ent["md5"]}]}
    return d, rec


def licence_snapshot():
    out = {}
    pat = {"polyhaven": r"[^.]*licensed as CC0[^.]*\.", "ambientcg": r"All ambientCG assets[^.]*CC0 1\.0 Universal[^.]*\."}
    for k, url in LICENCE_URL.items():
        data, final = get(url, 60)
        text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", data.decode("utf-8", "replace"), flags=re.S)
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))
        m = re.search(pat[k], text)
        out[k] = {"url": url, "final_url": final, "fetched": TODAY, "page_sha256": sha256(data),
                  "statement": m.group(0).strip() if m else None,
                  "note": "API exposes no per-asset licence field; site-wide CC0 statement recorded instead"}
    p = SRC / "_licence" / "licence_statements.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


def write_source(d, rec, m):
    rec.update({"material_id": m.get("id") or m.get("name"), "licence": LICENCE,
                "licence_evidence": LICENCE_URL["polyhaven" if rec["provider"] == "Poly Haven" else "ambientcg"],
                "licence_snapshot": "../_licence/licence_statements.json" if "id" in m else "../../_licence/licence_statements.json",
                "downloaded": TODAY, "why_selected": m.get("why")})
    (d / "source.json").write_text(json.dumps(rec, indent=1))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    recipes = json.loads((HERE / "recipes.json").read_text())
    if "--licence" in sys.argv:
        licence_snapshot()
    for m in recipes["materials"]:
        if m["provider"] not in ("polyhaven", "ambientcg") or (args and m["id"] not in args):
            continue
        d = SRC / m["id"]
        if (d / "source.json").exists():
            print("skip (already fetched)", m["id"])
            continue
        print("fetch", m["id"], m["provider"], m["asset"], m["dl"])
        rec = ph_texture(m) if m["provider"] == "polyhaven" else acg_material(m)
        write_source(d, rec, m)
    if "--hdri" in sys.argv:
        for h in recipes["hdris"]:
            if args and h["name"] not in args:
                continue
            if (SRC / "hdri" / h["name"] / "source.json").exists():
                print("skip (already fetched)", h["name"])
                continue
            print("fetch hdri", h["name"])
            d, rec = ph_hdri(h)
            write_source(d, rec, h)


if __name__ == "__main__":
    main()
