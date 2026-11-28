"""people.rescue_specialist - rescue specialist (Civil Defence site), upgrade-in-place visual for the two RescueSpecialist
objects.

Original mesh ShowcaseV8/Meshes/RescueSpecialist.asset (tools/decode_original.py), local bounds in the upgrade-in-place
Blender frame (+X = local x, +Y = local z, +Z = up, pivot = original pivot): x -0.320..0.320, y -0.271..0.252,
z 0.005..1.820; faces -Y (eyes at y -0.11) and carries a pack on its back (x -.09..11, y .08..25, z 1.0..1.46).
Instances (docs/uae-remaster/design/inventory/civildefence-objects.csv): (-11.72, 0.23, -1.91) yaw 22 (garage) and
(12.84, 0.23, 15.88) yaw -116 (services) - far apart, one variant. Integrator: offset [0, 0, 0], yaw = the object's yaw.

Built from CC0 MakeHuman data (see _peoplelib.py): male body (about 35 years, athletic), garment male_casualsuit05
re-coloured as a dark navy rescue uniform (zip jacket + trousers, fictional, no insignia) with reflective bands on the
chest, waist, arms and lower legs, black gloves, black boots with rubber soles; procedural kit: red rescue helmet with a
reflective band and chin strap, radio on the left chest, breathing apparatus on the back (backplate, yellow cylinder
valve-down, reducer, hose, shoulder straps). Relaxed standing pose, weight on the left leg.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _peoplelib as L
from _peoplelib import P, rlib
import bpy
from mathutils import Vector, Matrix, Quaternion

ASSET = "people.rescue_specialist"
ORIG = ((-.3201, -.2709, .005), (.3201, .2520, 1.82))
PAD = .05
ENV = ((ORIG[0][0] - PAD, ORIG[0][1] - PAD, 0.0), (ORIG[1][0] + PAD, ORIG[1][1] + PAD, 1.82))
FOOT = (ENV[0][0], ENV[0][1], ENV[1][0], ENV[1][1])
TOP = 1.75             # top of the head (skin); the helmet adds ~5 cm
CENTRE = (0.0, -.045)
NAVY = "fabric_navy_rescue"

rlib.reset()


def edits(p, suit):
    """Reflective bands on the jacket (chest, waist, upper arms, forearms) and on both lower legs."""
    L.limb_bands(p, suit, [NAVY], legs=(.29, .40), arms=((.55, .55),), torso=(-.06, .10), hw=.023)


def pose(p, rig):
    L.stance(rig, "L", spread=2.2, toe_out=8, knee=1.0, rest_foot=p.rest_foot["L"])
    L.stance(rig, "R", spread=3.6, toe_out=11, knee=4.0, rest_foot=p.rest_foot["R"])
    for s, abd, el in (("L", 8, 14), ("R", 7.5, 22)):
        L.relaxed_arm(rig, s, abd=abd, fwd=4, elbow=el, inward=2)
        L.palm_towards(rig, s, (-1 if s == "L" else 1, .3, 0), bone="lowerarm02." + s)
        L.curl_fingers(rig, s, base=.4, mid=.55, tip=.4, thumb=.25)
    L.bend(rig, "neck01", (1, 0, 0), math.radians(2))
    L.rotate(rig, "head", Quaternion(L.pb_dir(rig, "head"), math.radians(-6)))


person = L.Person(ASSET, morph=dict(age=.6, muscle=.68, weight=.5), skin_mat="skin_brown_a", garment="male_casualsuit05",
                  upper_mat=NAVY, lower_mat=NAVY, gloves="black_plastic", edits=edits, pose=pose, top_z=TOP, centre=CENTRE)
obj = person.build()
rig = person.rig

# ---------------------------------------------------------------- accessories
b = L.to_builder(obj, ASSET)
F, dims = person.head_frame()
Fi = F.inverted()
L.rescue_helmet(b, F, dims, chin=dims["chin"], person=person)
J = {k: person.M @ v for k, v in person.J.items()}
Mr, hit = L.mount_frame(person, (.085, -.8, J["spine02____tail"].z - .03), (0, 1, 0))
if Mr is not None:
    L.radio(b, Mr)
L.scba(b, person)

L.kit_materials(b.slots)
views = L.standard_views(TOP + .05, centre=CENTRE)
meta = {
    "semantic": "person", "name": "Rescue specialist (Civil Defence site)", "scenario": "civildefence", "catalogue_object": "RescueSpecialist (2 instances)",
    "placement": {"upgrade_in_place": "RescueSpecialist", "offset": [0, 0, 0], "yaw_deg": "object's own yaw (22 and -116)",
                  "frame": "original RescueSpecialist mesh frame: Blender +X = local x, +Y = local z, pivot = original pivot; faces -Y"},
    "original_bounds_m": [list(ORIG[0]), list(ORIG[1])],
    "envelope_rule": "original footprint + 0.05 m, feet on z 0, height <= original 1.82 m",
    "sources": {"body/garment/boots/eyes": "MakeHuman CC0 (hm08 base mesh, male_casualsuit05, shoes03, low-poly eyes), "
                "RemasterPipeline/people/src; licence record docs/uae-remaster/licences.md",
                "kit": "procedural (this recipe / _peoplelib.py)"},
    "character": person.info, "notes": __doc__.strip().split("\n\n")[-1].replace("\n", " ")}
L.cleanup(keep=set())
man = P.finish(ASSET, b, meta, box=(ENV[1][0] - ENV[0][0], ENV[1][1] - ENV[0][1], 1.82), diag=(0, 4.5), tris=(15000, 40000),
               envelope=ENV, footprint=FOOT, views=views)
print("TEXPREVIEWS", L.textured_previews(rlib.args().out / ASSET, ASSET, list(bpy.data.objects), views))
