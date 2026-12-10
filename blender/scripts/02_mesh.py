# Muffin - step 2: metaballs -> unified skin mesh (voxel remesh) + separately modelled ears.
# Ears are cupped British Longhair shells (broad base, softly rounded tip), seated wide on the
# broad skull and rigidly bound to the ear bones.
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

scene = bpy.context.scene
meta = bpy.data.objects["MuffinMeta"]
dg = bpy.context.evaluated_depsgraph_get()
me = bpy.data.meshes.new_from_object(meta.evaluated_get(dg))
body = bpy.data.objects.new("MuffinBody", me)
scene.collection.objects.link(body)
meta.hide_set(True)
meta.hide_render = True

bpy.ops.object.select_all(action='DESELECT')
body.select_set(True)
bpy.context.view_layer.objects.active = body
body.data.remesh_voxel_size = 0.0025
body.data.remesh_voxel_adaptivity = 0.0
bpy.ops.object.voxel_remesh()
mod = body.modifiers.new("Smooth", 'CORRECTIVE_SMOOTH')
mod.iterations = 7
mod.smooth_type = 'LENGTH_WEIGHTED'
mod.use_only_smooth = True
bpy.ops.object.modifier_apply(modifier=mod.name)
bpy.ops.object.shade_smooth()
print("body verts:", len(body.data.vertices))

# ------------------------------------------------------------------ ears
H = Vector((0, -0.205, 0.328))
EAR_W, EAR_H, CUP = 0.064, 0.066, 0.015
NU, NT = 20, 24

def smooth(e0, e1, x):
    t = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3 - 2 * t)

def ear_mesh(name):
    """Local frame: base centre at origin, +Z up the ear, opening faces -Y, width along X."""
    bm = bmesh.new()
    col = bm.verts.layers.float_color.new("Coat")
    fur = bm.verts.layers.float.new("fur_len")
    # softer warm pale pink inner ear, calibrated linear warm peach-cream back & rim
    PINK_DEEP  = (0.72, 0.44, 0.40)
    PINK_LIGHT = (0.84, 0.62, 0.56)
    CREAM_BACK = (0.64, 0.38, 0.18)
    RIM        = (0.82, 0.62, 0.42)

    def half_w(t):
        # broad British Longhair base tapering cleanly to a soft rounded tip
        return EAR_W / 2 * (1 - t ** 2.2) ** 0.56 * (1 - 0.36 * t) + 0.0018 * (1 - t) + 1e-4

    def surf(u, t, side):
        x = u * half_w(t)
        prof = (1 - u * u)
        cup = CUP * prof * (1 - t) ** 0.55
        if side == "front":
            y = cup
        else:
            # substantial plush ear thickness
            y = cup + 0.0034 + 0.0072 * prof * (1 - t) ** 1.15
        y -= 0.0055 * t * t           # gentle forward cup at the tip
        return Vector((x, y, EAR_H * t))

    grids = {}
    for side in ("front", "back"):
        rows = []
        for j in range(NT + 1):
            t = j / NT
            row = []
            for i in range(NU + 1):
                u = -1 + 2 * i / NU
                v = bm.verts.new(surf(u, t, side))
                if side == "front":
                    rim = max(smooth(0.55, 0.96, abs(u)), smooth(0.76, 0.98, t))
                    inner_grad = smooth(0.0, 0.65, t)
                    pink = tuple(PINK_DEEP[k] * (1 - inner_grad) + PINK_LIGHT[k] * inner_grad for k in range(3))
                    c = tuple(pink[k] * (1 - rim) + RIM[k] * rim for k in range(3))
                    v[fur] = 0.0065 * rim
                else:
                    tip_fade = smooth(0.6, 1.0, t)
                    c = tuple(CREAM_BACK[k] * (1 - 0.25 * tip_fade) + RIM[k] * (0.25 * tip_fade) for k in range(3))
                    v[fur] = 0.0125 * (1 - 0.32 * t)
                v[col] = (*c, 1.0)
                row.append(v)
            rows.append(row)
        grids[side] = rows
    for side, flip in (("front", True), ("back", False)):
        g = grids[side]
        for j in range(NT):
            for i in range(NU):
                quad = [g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]]
                bm.faces.new(quad[::-1] if flip else quad)
    f, b = grids["front"], grids["back"]
    for j in range(NT):
        for i in (0, NU):
            q = [f[j][i], f[j + 1][i], b[j + 1][i], b[j][i]]
            bm.faces.new(q if i == 0 else q[::-1])
    for i in range(NU):
        bm.faces.new([f[NT][i], f[NT][i + 1], b[NT][i + 1], b[NT][i]][::-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    em = bpy.data.meshes.new(name)
    bm.to_mesh(em)
    bm.free()
    for p in em.polygons:
        p.use_smooth = True
    return em

bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
for side, sx in (("L", 1), ("R", -1)):
    old = bpy.data.objects.get(f"Ear_{side}")
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    ear = bpy.data.objects.new(f"Ear_{side}", ear_mesh(f"Ear_{side}"))
    scene.collection.objects.link(ear)
    # prominent feline ears rising clearly above the compact crown, splayed gracefully outward
    probe = Vector((sx * 0.72, 0.04, 0.69)).normalized()
    hit, normal, _, _ = bvh.ray_cast(H + probe * 0.3, -probe)
    z_axis = Vector((sx * math.sin(math.radians(36)), 0.06, math.cos(math.radians(36)))).normalized()
    front = Vector((sx * 0.30, -1.0, -0.03))
    y_axis = -(front - z_axis * front.dot(z_axis)).normalized()
    x_axis = y_axis.cross(z_axis).normalized()
    rot = Matrix((x_axis, y_axis, z_axis)).transposed().to_4x4()
    ear.matrix_world = Matrix.Translation(hit - z_axis * 0.011 + Vector((0, 0.005, -0.002))) @ rot
print("ears ok")
