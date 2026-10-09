# Muffin - step 2: metaballs -> unified skin mesh (voxel remesh) + separately modelled ears.
# Ears are thin cupped shells (too thin to survive a voxel remesh), seated on the skull and
# later rigidly bound to the ear bones.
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
body.data.remesh_voxel_size = 0.0026
body.data.remesh_voxel_adaptivity = 0.0
bpy.ops.object.voxel_remesh()
mod = body.modifiers.new("Smooth", 'CORRECTIVE_SMOOTH')
mod.iterations = 6
mod.smooth_type = 'LENGTH_WEIGHTED'
mod.use_only_smooth = True
bpy.ops.object.modifier_apply(modifier=mod.name)
bpy.ops.object.shade_smooth()
print("body verts:", len(body.data.vertices))

# ------------------------------------------------------------------ ears
H = Vector((0, -0.205, 0.335))
EAR_W, EAR_H, CUP = 0.050, 0.056, 0.011
NU, NT = 18, 22

def smooth(e0, e1, x):
    t = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3 - 2 * t)

def ear_mesh(name):
    """Local frame: base centre at origin, +Z up the ear, opening faces -Y, width along X."""
    bm = bmesh.new()
    col = bm.verts.layers.float_color.new("Coat")
    fur = bm.verts.layers.float.new("fur_len")
    PINK = (0.80, 0.50, 0.46)
    CREAM_BACK = (0.62, 0.36, 0.17)
    RIM = (0.80, 0.62, 0.42)

    def half_w(t):
        # straight-ish sides with a rounded tip (Muffin's ears are not pointed)
        return EAR_W / 2 * (1 - t ** 2.0) ** 0.55 * (1 - 0.55 * t) + 1e-4

    def surf(u, t, side):
        x = u * half_w(t)
        prof = (1 - u * u)
        cup = CUP * prof * (1 - t) ** 0.6
        if side == "front":
            y = cup
        else:
            y = cup + 0.0022 + 0.0055 * prof * (1 - t) ** 1.2
        y -= 0.006 * t * t            # gentle forward curl of the tip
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
                    rim = max(smooth(0.7, 1.0, abs(u)), smooth(0.82, 1.0, t))
                    c = tuple(PINK[k] * (1 - rim) + RIM[k] * rim for k in range(3))
                    v[fur] = 0.003 * rim
                else:
                    c = CREAM_BACK
                    v[fur] = 0.0045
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
    for j in range(NT):          # side rims
        for i in (0, NU):
            q = [f[j][i], f[j + 1][i], b[j + 1][i], b[j][i]]
            bm.faces.new(q if i == 0 else q[::-1])
    for i in range(NU):          # tip rim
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
    # seat on the skull at the upper corner of the head
    probe = Vector((sx * 0.74, 0.02, 0.66)).normalized()      # lower, at the side of the crown
    hit, normal, _, _ = bvh.ray_cast(H + probe * 0.3, -probe)
    z_axis = Vector((sx * math.sin(math.radians(38)), 0.06, math.cos(math.radians(38)))).normalized()  # splayed outward
    front = Vector((sx * 0.32, -1.0, 0.0))
    y_axis = -(front - z_axis * front.dot(z_axis)).normalized()      # local +Y points backward
    x_axis = y_axis.cross(z_axis).normalized()
    rot = Matrix((x_axis, y_axis, z_axis)).transposed().to_4x4()
    ear.matrix_world = Matrix.Translation(hit - z_axis * 0.009 + Vector((0, 0.004, 0))) @ rot
print("ears ok")
