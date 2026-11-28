"""people.technician_adnoc - process technician (ADNOC site), upgrade-in-place visual for the two ProcessTechnician objects.

Original mesh ShowcaseV8/Meshes/ProcessTechnician.asset (decoded with tools/decode_original.py), local bounds in the
Blender frame of the upgrade-in-place convention (+X = local x, +Y = local z, +Z = up, pivot = original pivot):
x -0.320..0.341, y -0.271..0.141, z 0.005..1.820; the figure faces -Y (eyes at y -0.11), holds a tablet in its left
hand (+X) in front of the body (x .16..34, y -.26, z 1.18..1.31). Instances (docs/uae-remaster/design/inventory/
adnoc-objects.csv): (-3.10, 0.035, -29.26) yaw -42 and (15.00, 0.20, -46.60) yaw 34 - far apart, one variant.
Integrator: offset [0, 0, 0], yaw = the object's own yaw (in-place upgrade keeps the object transform).

Built from CC0 MakeHuman data (see _peoplelib.py): male body (about 32 years, medium build), garment
male_casualsuit03 re-coloured as a two-piece blue work uniform (fictional colour, no logos) with reflective bands on
both lower legs and both arms, knitted grey work gloves, black ankle boots with rubber soles, procedural PPE:
white cap-style hard hat, wraparound safety spectacles, hi-vis vest (fluorescent yellow-green with reflective bands
and shoulder braces) and a rugged tablet held palm-up in the left hand. Relaxed standing pose, head slightly lowered.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _peoplelib as L
from _peoplelib import P, rlib
import bpy
from mathutils import Vector, Matrix, Quaternion

ASSET = "people.technician_adnoc"
ORIG = ((-.3201, -.2709, .005), (.3410, .1410, 1.82))
PAD = .05
ENV = ((ORIG[0][0] - PAD, ORIG[0][1] - PAD, 0.0), (ORIG[1][0] + PAD, ORIG[1][1] + PAD, 1.82))
FOOT = (ENV[0][0], ENV[0][1], ENV[1][0], ENV[1][1])
TOP = 1.745            # top of the head (skin); the hard hat adds ~6 cm
CENTRE = (0.0, -.035)

rlib.reset()


def pose(p, rig):
    # legs: natural stance, toes slightly out, weight a little more on the right leg
    L.stance(rig, "L", spread=3.2, toe_out=9, knee=3.5, rest_foot=p.rest_foot["L"])
    L.stance(rig, "R", spread=2.4, toe_out=7, knee=1.0, rest_foot=p.rest_foot["R"])
    # right arm relaxed at the side, palm towards the thigh
    L.relaxed_arm(rig, "R", abd=8, fwd=4, elbow=16, inward=2)
    L.palm_towards(rig, "R", (1, .25, 0), bone="lowerarm02.R")
    L.curl_fingers(rig, "R", base=.35, mid=.5, tip=.35, thumb=.2)
    # left arm: forearm forward and across the body, palm up, tablet on the palm
    L.aim(rig, "upperarm01.L", Vector((math.sin(math.radians(13)), math.sin(math.radians(7)), -1)), measure="upperarm02.L")
    L.aim(rig, "lowerarm01.L", Vector((-.68, -.6, .36)))
    L.palm_towards(rig, "L", (0, .55, .85), bone="lowerarm02.L")
    L.curl_fingers(rig, "L", base=.12, mid=.18, tip=.12, thumb=.1)
    # head and neck: looking slightly down towards the tablet, a little to the left
    L.bend(rig, "neck01", (1, 0, 0), math.radians(3))
    L.bend(rig, "head", (1, 0, 0), math.radians(6))
    L.rotate(rig, "head", Quaternion(L.pb_dir(rig, "head"), math.radians(7)))


def edits(p, suit):
    """Rest-pose garment edits: hi-vis vest over the shirt, then reflective bands (two per lower leg, one per upper arm
    and forearm) on the uniform."""
    L.add_vest(p, suit)
    L.limb_bands(p, suit, ["fabric_coverall_blue"], legs=(.30, .41), arms=((.5, .55),))


person = L.Person(ASSET, morph=dict(age=.55, muscle=.56, weight=.56), skin_mat="skin_medium_a", garment="male_casualsuit03",
                  upper_mat="fabric_coverall_blue", lower_mat="fabric_coverall_blue", gloves="fabric_glove_grey",
                  edits=edits, pose=pose, top_z=TOP, centre=CENTRE)
obj = person.build()
rig = person.rig

# ---------------------------------------------------------------- accessories
b = L.to_builder(obj, ASSET)
F, dims = person.head_frame()
L.hard_hat(b, F, dims)
Fi = F.inverted()
eyes = []
for s in "LR":
    pb = rig.pose.bones["eye." + s]
    eyes.append(Fi @ (rig.matrix_world @ pb.head))
b.bm.verts.ensure_lookup_table(); _n0 = len(b.bm.verts)
L.safety_glasses(b, F, eyes)
b.bm.verts.ensure_lookup_table()
_g = [v.co for v in b.bm.verts[_n0:]]
print("GLASSES", [round(min(c[k] for c in _g), 3) for k in range(3)], [round(max(c[k] for c in _g), 3) for k in range(3)], "eyes local", [tuple(round(x, 3) for x in e) for e in eyes], "F", [round(x, 3) for x in F.translation], dims)
w, fdir, n, across = L.hand_frame_world(rig, "L")
z_ax = n                                                     # screen faces where the palm faces: up and towards the face
y_ax = (Vector((0, -1, 0)) - z_ax * -z_ax.y).normalized()     # top edge away from the holder
x_ax = y_ax.cross(z_ax).normalized()                         # long side across the body
Mt = Matrix((x_ax, y_ax, z_ax)).transposed().to_4x4()
Mt.translation = w + fdir * .06 + n * (.0095 + .013)
L.tablet(b, Mt)
print("TABLET centre", [round(x, 3) for x in Mt.translation], "normal", [round(x, 2) for x in z_ax])

L.kit_materials(b.slots)
views = L.standard_views(TOP + .06, centre=CENTRE)
meta = {
    "semantic": "person", "name": "Process technician (ADNOC site)", "scenario": "adnoc", "catalogue_object": "ProcessTechnician (2 instances)",
    "placement": {"upgrade_in_place": "ProcessTechnician", "offset": [0, 0, 0], "yaw_deg": "object's own yaw (-42 and 34)",
                  "frame": "original ProcessTechnician mesh frame: Blender +X = local x, +Y = local z, pivot = original pivot; faces -Y"},
    "original_bounds_m": [list(ORIG[0]), list(ORIG[1])],
    "envelope_rule": "original footprint + 0.05 m, feet on z 0, height <= original 1.82 m",
    "sources": {"body/garment/boots/eyes": "MakeHuman CC0 (hm08 base mesh, male_casualsuit03, shoes03, low-poly eyes), "
                "RemasterPipeline/people/src; licence record docs/uae-remaster/licences.md",
                "ppe": "procedural (this recipe / _peoplelib.py)"},
    "character": person.info, "notes": __doc__.strip().split("\n\n")[-1].replace("\n", " ")}
L.cleanup(keep=set())
man = P.finish(ASSET, b, meta, box=(ENV[1][0] - ENV[0][0], ENV[1][1] - ENV[0][1], 1.82), diag=(0, 4.5), tris=(15000, 40000),
               envelope=ENV, footprint=FOOT, views=views)
print("TEXPREVIEWS", L.textured_previews(rlib.args().out / ASSET, ASSET, list(bpy.data.objects), views))
