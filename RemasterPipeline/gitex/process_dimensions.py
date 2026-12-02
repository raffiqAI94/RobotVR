"""Measure the generated Unity geometry in local metres. Inputs are native, interleaved Mesh assets."""
import json
import re
from pathlib import Path

import numpy as np

ROOT=Path(__file__).resolve().parents[2]
ART=ROOT/"Assets/TatweerXR/Gitex/ProcessArt"
def vertices(name):
    data=(ART/f"{name}.asset").read_text()
    n=int(re.search(r"m_VertexCount: (\d+)",data)[1])
    array=np.frombuffer(bytes.fromhex(re.search(r"_typelessdata: ([a-fA-F\d]+)",data)[1]),dtype="<f4")
    return array.reshape(n,-1)[:,:3]

def measure_case(name):
    v=vertices(name)
    # Restrict to the flush front plane of the drawn case before the artwork/bezel.
    front=v[np.isclose(v[:,2],-.012,atol=.000001)]
    return float(np.ptp(front[:,0]))

def measure_mast():
    v=vertices("IDEAL_prime_mast")
    # A six-faced member uses 24 vertices. Its first face crosses from shoe to crown.
    # Pick the four unique full-height diagonally splayed chords, excluding the guide rails and braces.
    found={}
    for i in np.flatnonzero((v[:-24,1]<5.55)&(v[:-24,1]>5.15)):
        block=v[i:i+24]
        if not (48.5<float(block[:,1].max())<48.8): continue
        rounded=np.unique(np.round(block,4),axis=0)
        if len(rounded)!=8: continue
        foot=rounded[rounded[:,1]<5.65];tip=rounded[rounded[:,1]>48.4]
        if len(foot)!=4 or len(tip)!=4:continue
        a,b=foot.mean(axis=0),tip.mean(axis=0)
        if abs(abs(a[0])-3.9)>.005 or abs(abs(a[2])-3.18)>.005 or abs(abs(b[0])-1.27)>.005:continue
        found[(int(np.sign(a[0])),int(np.sign(a[2])))]=float(b[1]-a[1])
    if len(found)!=4: raise ValueError(f"Found {len(found)} full-height structural chords")
    return found

def main():
    chords=measure_mast()
    rows=[{"feature":"Mast vertical separation at four structural chords","sourceM":43.3,
           "actualM":dict((f"{x},{z}",h) for (x,z),h in chords.items()),"maxDeviationM":max(abs(h-43.3) for h in chords.values())}]
    for n in ("WP07_local_101mm_gauge","GT02_differential_101mm_gauge"):
        d=measure_case(n);rows.append({"feature":n+" case diameter","sourceM":.101,"actualM":d,"maxDeviationM":abs(.101-d)})
    for row in rows:row["withinTolerance"]=row["maxDeviationM"]<=max(.002,.01*row["sourceM"])
    if not all(r["withinTolerance"] for r in rows):raise ValueError(rows)
    print(json.dumps(rows,indent=2))

if __name__=="__main__":main()
