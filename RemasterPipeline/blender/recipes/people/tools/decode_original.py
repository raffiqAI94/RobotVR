"""Decode an original ShowcaseV8 Unity mesh (.asset, text YAML) and print its local bounds per submesh, in the Blender
frame used by the upgrade-in-place recipes (Blender +X = local +x, Blender +Y = local +z, Blender +Z = local +y).

    python3 -I decode_original.py Assets/TatweerXR/ShowcaseV8/Meshes/ProcessTechnician.asset [--obj out.obj]

Reads m_VertexData (_typelessdata hex, stream 0, stride from m_Channels, float3 position at the channel-0 offset) and
m_IndexBuffer (16- or 32-bit by m_IndexFormat). Pure Python, no Unity needed. Development tool only (2026-11-28).
"""
import re, sys, struct, json, argparse


def parse(path):
    txt = open(path, encoding="utf-8").read()
    name = re.search(r"m_Name: (\S+)", txt).group(1)
    nverts = int(re.search(r"m_VertexCount: (\d+)", txt).group(1))
    ifmt = int(re.search(r"m_IndexFormat: (\d+)", txt).group(1))
    ch = re.search(r"m_Channels:\n((?:\s+- stream: \d+\n\s+offset: \d+\n\s+format: \d+\n\s+dimension: \d+\n)+)", txt).group(1)
    chans = [tuple(int(x) for x in m) for m in re.findall(r"stream: (\d+)\n\s+offset: (\d+)\n\s+format: (\d+)\n\s+dimension: (\d+)", ch)]
    # stride of stream 0: max(offset + 4 * dimension) over float channels (format 0 = float32)
    stride = max(o + 4 * (d & 15) for s, o, f, d in chans if s == 0 and (d & 15))
    data = bytes.fromhex(re.search(r"_typelessdata: ([0-9a-f]+)", txt).group(1))
    ib = bytes.fromhex(re.search(r"m_IndexBuffer: ([0-9a-f]+)", txt).group(1))
    pos = [struct.unpack_from("<3f", data, i * stride + chans[0][1]) for i in range(nverts)]
    isz = 2 if ifmt == 0 else 4
    idx = list(struct.unpack("<%d%s" % (len(ib) // isz, "H" if isz == 2 else "I"), ib))
    subs = [(int(a), int(b), int(c), int(d)) for a, b, c, d in
            re.findall(r"firstByte: (\d+)\n\s+indexCount: (\d+)\n\s+topology: \d+\n\s+baseVertex: \d+\n\s+firstVertex: (\d+)\n\s+vertexCount: (\d+)", txt)]
    return name, pos, idx, subs, stride, isz


def blender(p):
    return (p[0], p[2], p[1])


def bounds(points):
    lo = [min(p[k] for p in points) for k in range(3)]
    hi = [max(p[k] for p in points) for k in range(3)]
    return lo, hi


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("asset")
    ap.add_argument("--obj")
    a = ap.parse_args()
    name, pos, idx, subs, stride, isz = parse(a.asset)
    bp = [blender(p) for p in pos]
    lo, hi = bounds(bp)
    out = {"name": name, "vertices": len(pos), "triangles": len(idx) // 3, "stride": stride,
           "bounds_blender": [[round(x, 4) for x in lo], [round(x, 4) for x in hi]], "submeshes": []}
    for k, (fb, ic, fv, vc) in enumerate(subs):
        tri_idx = idx[fb // isz: fb // isz + ic]
        pts = [bp[i] for i in tri_idx] or bp[fv:fv + vc]
        l, h = bounds(pts)
        out["submeshes"].append({"k": k, "tris": ic // 3, "min": [round(x, 3) for x in l], "max": [round(x, 3) for x in h]})
    # footprint in the robot band 0.3..1.8 m
    band = [p for p in bp if .3 <= p[2] <= 1.8]
    l, h = bounds(band)
    out["band_0.3_1.8_xy"] = [round(l[0], 4), round(l[1], 4), round(h[0], 4), round(h[1], 4)]
    print(json.dumps(out, indent=1))
    if a.obj:
        with open(a.obj, "w") as f:
            for p in bp:
                f.write("v %.5f %.5f %.5f\n" % p)
            for k, (fb, ic, fv, vc) in enumerate(subs):
                f.write("g sub%d\n" % k)
                t = idx[fb // isz: fb // isz + ic]
                for i in range(0, len(t), 3):
                    f.write("f %d %d %d\n" % (t[i] + 1, t[i + 1] + 1, t[i + 2] + 1))


if __name__ == "__main__":
    main()
