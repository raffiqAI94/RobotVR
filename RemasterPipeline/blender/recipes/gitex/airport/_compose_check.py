"""Dev check only: assemble gitex-09 airport placements (Unity world) in Blender and render the reference camera + a plan."""
import bpy, json, math, sys
from mathutils import Vector, Euler
ROOT = "/data/Raffiq/TatweerXR_Remaster/"
OUT = sys.argv[sys.argv.index("--") + 1]   # usage: blender --background --factory-startup --python _compose_check.py -- <out dir>
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
pl = json.load(open(ROOT + "docs/gitex/photoreal/placements/gitex-09.airport.json"))
cache = {}


def lod0(asset):
    if asset not in cache:
        path = ROOT + "RemasterPipeline/out/gitex-blender/%s/%s.blend" % (asset, asset)
        with bpy.data.libraries.load(path) as (src, dst):
            dst.objects = [n for n in src.objects if n.endswith("_LOD0")]
        cache[asset] = dst.objects[0].data
    return cache[asset]


for i, it in enumerate(pl["items"]):
    me = lod0(it["asset"])
    o = bpy.data.objects.new("%s_%d" % (it["asset"], i), me)
    sc.collection.objects.link(o)
    x, y, z = it["position"]
    o.location = (x, z, y)
    o.rotation_euler = (0, 0, -math.radians(it["yaw"]))


def box(name, c, s, col):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    o = bpy.context.object; o.name = name; o.scale = s
    m = bpy.data.materials.new(name); m.diffuse_color = (*col, 1); o.data.materials.append(m)


# Codex terminal proxy (stepped glass bays, cladding band, roof) and apron/distant ground
has_bays = any(it["asset"] == "gx.airport.terminal_bay" for it in pl["items"])
for j in ([] if has_bays else range(15)):
    zc = 43.244 + 4.3 * j; xg = 35.874 - .67 * j; h = 13.4 - .24 * j
    box("glass%d" % j, (xg + 4, zc, h / 2), (8.0, 4.3, h), (.3, .5, .56))
    box("roof%d" % j, (xg + .65 + 13.874 - 13.874, zc, h + .23), (6.45, 4.49, .31), (.66, .68, .66))
box("apron", (0, 19, -.03), (135, 116, .06), (.62, .6, .56))
box("far", (0, 45, -.12), (480, 480, .02), (.25, .25, .25))
sc.render.engine = "BLENDER_WORKBENCH"
sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"
sc.display.shading.show_shadows = True; sc.display.shading.show_cavity = True
sc.world = bpy.data.worlds.new("w"); sc.world.color = (.55, .68, .85)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.clip_end = 1000
# reference camera (Unity pos (-0.367, 1.458, -0.765), yaw 13.874, pitch up 2.469, vfov 27.882, 1024x510)
sc.render.resolution_x, sc.render.resolution_y = 1024, 510
cam.data.sensor_fit = "VERTICAL"; cam.data.angle_y = math.radians(27.882)
cam.location = (-.367, -.765, 1.458)
yaw, pitch = math.radians(13.874), math.radians(2.469)
d = Vector((math.sin(yaw) * math.cos(pitch), math.cos(yaw) * math.cos(pitch), math.sin(pitch)))
cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
sc.render.filepath = OUT + "/compose_refcam.png"; bpy.ops.render.render(write_still=True)
# plan of the stand
sc.render.resolution_x, sc.render.resolution_y = 1400, 1000
cam.data.sensor_fit = "AUTO"; cam.data.lens = 35
cam.location = (16, 68, 90); cam.rotation_euler = (0, 0, 0)
sc.render.filepath = OUT + "/compose_plan.png"; bpy.ops.render.render(write_still=True)
# oblique view of the docking (from behind the port side, above)
cam.location = (8, 88, 14); cam.rotation_euler = (Vector((20, 70, 3.5)) - Vector((8, 88, 14))).to_track_quat("-Z", "Y").to_euler()
cam.data.lens = 30
sc.render.filepath = OUT + "/compose_dock.png"; bpy.ops.render.render(write_still=True)
