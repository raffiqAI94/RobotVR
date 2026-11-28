"""Blender background-only seed: a supported flanged pipe spool and elbow.
Creates editable .blend and FBX. Not a finished scene or production-ready asset.
Use --factory-startup and a new scratch output directory. Never run in an open scene.
"""
import argparse, math, sys, json
from pathlib import Path
import bpy
from mathutils import Vector

def material(name,color,metal,rough):
    mat=bpy.data.materials.new(name);mat.diffuse_color=(*color,1);mat.use_nodes=True
    shader=mat.node_tree.nodes.get('Principled BSDF');shader.inputs['Base Color'].default_value=(*color,1);shader.inputs['Metallic'].default_value=metal;shader.inputs['Roughness'].default_value=rough
    return mat

def finish(obj,name,mat,bevel=0):
    obj.name=name;obj.data.materials.append(mat)
    if bevel:
        mod=obj.modifiers.new('Manufactured edge','BEVEL');mod.width=bevel;mod.segments=3
        obj.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    return obj

def cyl(name,a,b,r,mat,vertices=48,bevel=.003):
    a,b=Vector(a),Vector(b);d=b-a
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=r,depth=d.length,location=(a+b)/2)
    obj=bpy.context.object;obj.rotation_euler=d.to_track_quat('Z','Y').to_euler()
    return finish(obj,name,mat,bevel)

def box(name,center,dims,mat,bevel=.006):
    bpy.ops.mesh.primitive_cube_add(size=1,location=center);o=bpy.context.object;o.dimensions=dims
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return finish(o,name,mat,bevel)

def ring(name,center,axis,outer,inner,thickness,mat,n=64):
    axis=Vector(axis).normalized();u=axis.cross(Vector((0,0,1)))
    if u.length<.01:u=axis.cross(Vector((1,0,0)))
    u.normalize();v=axis.cross(u);c=Vector(center);verts=[]
    for z,r in [(-thickness/2,outer),(-thickness/2,inner),(thickness/2,outer),(thickness/2,inner)]:
        verts += [tuple(c+axis*z+r*(u*math.cos(2*math.pi*i/n)+v*math.sin(2*math.pi*i/n))) for i in range(n)]
    faces=[]
    for i in range(n):
        j=(i+1)%n
        faces += [(i,j,2*n+j,2*n+i),(n+i,3*n+i,3*n+j,n+j),(i,n+i,n+j,j),(2*n+i,2*n+j,3*n+j,3*n+i)]
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update();o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o)
    return finish(o,name,mat,.003)

def flange(name,center,axis,steel,bolt):
    a=Vector(axis).normalized();c=Vector(center);u=a.cross(Vector((0,0,1)))
    if u.length<.01:u=a.cross(Vector((1,0,0)))
    u.normalize();v=a.cross(u)
    ring(name,c,a,.22,.116,.045,steel)
    for i in range(8):
        ang=2*math.pi*i/8; p=c+.18*(u*math.cos(ang)+v*math.sin(ang))
        cyl(f'{name}_stud_{i}',p-a*.037,p+a*.037,.012,bolt,12,.001)
        cyl(f'{name}_nut_{i}',p+a*.027,p+a*.044,.019,bolt,6,.001)

def main():
    if not bpy.app.background:raise RuntimeError('Run only in a fresh background Blender process')
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    out=args.out.resolve()
    if out.exists() and (not out.is_dir() or any(out.iterdir())):raise ValueError('Output must be new or empty')
    out.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system='METRIC'
    steel=material('seed_galvanized',(.43,.45,.46),1,.43);bolt=material('seed_dark_bolt',(.17,.19,.2),1,.52);paint=material('seed_muted_coating',(.17,.26,.28),0,.48);concrete=material('seed_concrete',(.42,.39,.34),0,.83)
    # One straight pipe joined to a swept 90-degree elbow; illustrative geometry only.
    cyl('straight_pipe',(0,0,1),(1.5,0,1),.12,paint)
    flange('left_flange',(0,0,1),(1,0,0),steel,bolt);flange('spool_joint',(1.47,0,1),(1,0,0),steel,bolt)
    curve=bpy.data.curves.new('Swept elbow','CURVE');curve.dimensions='3D';curve.bevel_depth=.12;curve.bevel_resolution=8;curve.resolution_u=24
    spline=curve.splines.new('POLY');spline.points.add(32)
    for i,point in enumerate(spline.points):
        theta=-math.pi/2+i*math.pi/2/32;point.co=(1.5+.45*math.cos(theta),.45+.45*math.sin(theta),1,1)
    curve.use_fill_caps=True;elbow=bpy.data.objects.new('swept_elbow',curve);bpy.context.collection.objects.link(elbow);curve.materials.append(paint)
    bpy.ops.object.select_all(action='DESELECT');elbow.select_set(True);bpy.context.view_layer.objects.active=elbow;bpy.ops.object.convert(target='MESH')
    flange('elbow_outlet',(1.95,.45,1),(0,1,0),steel,bolt)
    for x in [.35,1.15]:
        box(f'foundation_{x}',(x,0,.12),(.42,.65,.24),concrete)
        box(f'baseplate_{x}',(x,0,.26),(.32,.48,.04),steel)
        box(f'pedestal_{x}',(x,0,.57),(.15,.20,.60),steel)
        box(f'saddle_{x}',(x,0,.87),(.22,.3,.06),steel)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/'flanged_pipe_seed.blend'))
    bpy.ops.export_scene.fbx(filepath=str(out/'flanged_pipe_seed.fbx'),apply_unit_scale=True,axis_forward='-Z',axis_up='Y',object_types={'MESH'})
    (out/'manifest.json').write_text(json.dumps({'id':'flanged_pipe_seed','units':'metres','source':'procedural original seed','files':['flanged_pipe_seed.blend','flanged_pipe_seed.fbx'],'limitations':'Illustrative assembly; material constants only. Add PBR textures, UV and lightmap verification, LODs, collider, hollow pipe end details, engineering review and runtime validation.'},indent=2))
if __name__=='__main__': main()
