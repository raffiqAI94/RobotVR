"""people.traffic_officer - traffic officer (Police site), upgrade-in-place visual for the two TrafficOfficer objects.

Original mesh ShowcaseV8/Meshes/TrafficOfficer.asset (tools/decode_original.py), local bounds in the upgrade-in-place
Blender frame (+X = local x, +Y = local z, +Z = up, pivot = original pivot): x -0.320..0.341, y -0.271..0.141,
z 0.005..1.820; faces -Y (eyes at y -0.11). Instances (docs/uae-remaster/design/inventory/police-objects.csv):
(-5.53, 0.10, -2.90) yaw -135 and (2.72, 0.10, 8.26) yaw -37 - far apart, one variant.
Integrator: offset [0, 0, 0], yaw = the object's own yaw.

Built from CC0 MakeHuman data (see _peoplelib.py): male body (about 40 years, solid build), garment male_casualsuit03
re-coloured as a fictional generic traffic uniform (light khaki shirt, dark navy trousers; no insignia, badges, emblems
or text), bare hands, black boots with rubber soles; procedural kit: white-topped peaked cap with black band and visor
(no badge), hi-vis traffic vest (fluorescent yellow-green, two reflective bands), radio on the left chest.
Relaxed standing pose, weight on the right leg, head turned slightly.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _peoplelib as L
from _peoplelib import P, rlib
import bpy
from mathutils import Vector, Matrix, Quaternion

ASSET = "people.traffic_officer"
ORIG = ((-.3201, -.2709, .005), (.3410, .1410, 1.82))
PAD = .05
ENV = ((ORIG[0][0] - PAD, ORIG[0][1] - PAD, 0.0), (ORIG[1][0] + PAD, ORIG[1][1] + PAD, 1.82))
FOOT = (ENV[0][0], ENV[0][1], ENV[1][0], ENV[1][1])
TOP = 1.735            # top of the head (skin); the cap adds ~7 cm at the front
CENTRE = (0.0, -.04)

rlib.reset()


def edits(p, suit):
    """Hi-vis traffic vest over the shirt: two horizontal reflective bands, no shoulder braces."""
    L.add_vest(p, suit, hem=.03, bands=(-.05, .09), brace_x=0)


def pose(p, rig):
    L.stance(rig, "L", spread=3.8, toe_out=10, knee=3.5, rest_foot=p.rest_foot["L"])
    L.stance(rig, "R", spread=2.0, toe_out=7, knee=.5, rest_foot=p.rest_foot["R"])
    for s, abd, el, fw in (("L", 7, 20, 6), ("R", 7.5, 12, 3)):
        L.relaxed_arm(rig, s, abd=abd, fwd=fw, elbow=el, inward=2)
        L.palm_towards(rig, s, (-1 if s == "L" else 1, .2, 0), bone="lowerarm02." + s)
        L.curl_fingers(rig, s, base=.45, mid=.6, tip=.45, thumb=.3)
    L.rotate(rig, "neck01", Quaternion(L.pb_dir(rig, "neck01"), math.radians(4)))
    L.rotate(rig, "head", Quaternion(L.pb_dir(rig, "head"), math.radians(5)))
    L.bend(rig, "head", (1, 0, 0), math.radians(-2))


person = L.Person(ASSET, morph=dict(age=.68, muscle=.52, weight=.64), skin_mat="skin_tan_a", garment="male_casualsuit03",
                  upper_mat="fabric_police_khaki", lower_mat="fabric_police_navy", gloves=None, edits=edits, pose=pose,
                  top_z=TOP, centre=CENTRE)
obj = person.build()
rig = person.rig

# ---------------------------------------------------------------- accessories
b = L.to_builder(obj, ASSET)
F, dims = person.head_frame()
L.peaked_cap(b, F, dims)
J = {k: person.M @ v for k, v in person.J.items()}
Mr, hit = L.mount_frame(person, (.09, -.8, J["spine02____tail"].z - .02), (0, 1, 0))
if Mr is not None:
    L.radio(b, Mr)

L.kit_materials(b.slots)
views = L.standard_views(TOP + .07, centre=CENTRE)
meta = {
    "semantic": "person", "name": "Traffic officer (Police site, fictional generic uniform)", "scenario": "police",
    "catalogue_object": "TrafficOfficer (2 instances)",
    "placement": {"upgrade_in_place": "TrafficOfficer", "offset": [0, 0, 0], "yaw_deg": "object's own yaw (-135 and -37)",
                  "frame": "original TrafficOfficer mesh frame: Blender +X = local x, +Y = local z, pivot = original pivot; faces -Y"},
    "original_bounds_m": [list(ORIG[0]), list(ORIG[1])],
    "envelope_rule": "original footprint + 0.05 m, feet on z 0, height <= original 1.82 m",
    "sources": {"body/garment/boots/eyes": "MakeHuman CC0 (hm08 base mesh, male_casualsuit03, shoes03, low-poly eyes), "
                "RemasterPipeline/people/src; licence record docs/uae-remaster/licences.md",
                "kit": "procedural (this recipe / _peoplelib.py)"},
    "character": person.info, "notes": __doc__.strip().split("\n\n")[-1].replace("\n", " ")}
L.cleanup(keep=set())
man = P.finish(ASSET, b, meta, box=(ENV[1][0] - ENV[0][0], ENV[1][1] - ENV[0][1], 1.82), diag=(0, 4.5), tris=(15000, 40000),
               envelope=ENV, footprint=FOOT, views=views)
print("TEXPREVIEWS", L.textured_previews(rlib.args().out / ASSET, ASSET, list(bpy.data.objects), views))
