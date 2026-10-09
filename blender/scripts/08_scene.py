# Muffin - step 8: preview lighting / render settings (not exported).
import bpy, math
from mathutils import Vector

scene = bpy.context.scene
for nm in ("Cube", "Light", "Camera"):
    ob = bpy.data.objects.get(nm)
    if ob:
        bpy.data.objects.remove(ob, do_unlink=True)

eevee = None
for ident in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try:
        scene.render.engine = ident
        eevee = ident
        break
    except TypeError:
        continue
print("engine", scene.render.engine)

def light(name, kind, loc, energy, size, color=(1, 1, 1), at=(0, 0, 0.2)):
    ob = bpy.data.objects.get(name)
    if ob is None:
        ob = bpy.data.objects.new(name, bpy.data.lights.new(name, kind))
        scene.collection.objects.link(ob)
    ob.data.energy = energy
    ob.data.color = color
    if kind == 'AREA':
        ob.data.size = size
    ob.location = loc
    ob.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return ob

light("Key", 'AREA', (-0.9, -1.0, 1.1), 120, 0.8, (1.0, 0.95, 0.88))
light("Fill", 'AREA', (1.2, -0.6, 0.5), 35, 1.2, (0.88, 0.93, 1.0))
light("Rim", 'AREA', (0.4, 1.1, 0.9), 90, 0.6, (1.0, 0.97, 0.92))

world = scene.world or bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.32, 0.31, 0.30, 1)
bg.inputs["Strength"].default_value = 0.6

# floor
if "Floor" not in bpy.data.objects:
    bpy.ops.mesh.primitive_plane_add(size=4, location=(0, 0, 0))
    fl = bpy.context.active_object
    fl.name = "Floor"
    m = bpy.data.materials.new("FloorMat")
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (0.42, 0.40, 0.38, 1)
    b.inputs["Roughness"].default_value = 0.9
    fl.data.materials.append(m)

scene.render.resolution_x = 900
scene.render.resolution_y = 900
scene.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties['view_transform'].enum_items] else scene.view_settings.view_transform
try:
    scene.eevee.taa_render_samples = 64
    scene.eevee.use_shadows = True
except AttributeError:
    pass
