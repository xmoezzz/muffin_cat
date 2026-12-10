# Muffin - step 5: armature + automatic weights. Cat faces -Y; left side is +X.
import bpy, math
from mathutils import Vector

scene = bpy.context.scene
body = bpy.data.objects["MuffinBody"]

old = bpy.data.objects.get("MuffinRig")
if old:
    bpy.data.objects.remove(old, do_unlink=True)

arm = bpy.data.armatures.new("MuffinRig")
rig = bpy.data.objects.new("MuffinRig", arm)
scene.collection.objects.link(rig)
arm.display_type = 'STICK'
rig.show_in_front = True

bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
eb = arm.edit_bones

def bone(name, head, tail, parent=None, connect=False, deform=True, roll=0.0):
    b = eb.new(name)
    b.head, b.tail = Vector(head), Vector(tail)
    b.roll = roll
    b.use_deform = deform
    if parent:
        b.parent = eb[parent]
        b.use_connect = connect
    return b

bone("root", (0, 0.02, 0), (0, -0.08, 0), deform=False)
bone("hips", (0, 0.10, 0.20), (0, 0.18, 0.20), "root")
bone("spine_01", (0, 0.10, 0.20), (0, 0.02, 0.202), "root")
bone("spine_02", (0, 0.02, 0.202), (0, -0.06, 0.208), "spine_01", True)
bone("chest", (0, -0.06, 0.208), (0, -0.12, 0.225), "spine_02", True)
bone("neck", (0, -0.12, 0.225), (0, -0.175, 0.285), "chest", True)
bone("head", (0, -0.175, 0.285), (0, -0.27, 0.328), "neck", True)
for s, sx in (("L", 1), ("R", -1)):
    lid = bpy.data.objects.get(f"Lid_{s}")
    if lid is not None:
        c = lid.matrix_world.translation
        up = (lid.matrix_world.to_3x3().normalized() @ Vector((0, 0, 1))).normalized()
        lb = bone(f"lid.{s}", c, c + up * 0.012, "head", deform=False)
    ear = bpy.data.objects[f"Ear_{s}"]
    base = ear.matrix_world.translation
    axis = (ear.matrix_world.to_3x3().normalized() @ Vector((0, 0, 1))).normalized()
    bone(f"ear.{s}", base, base + axis * 0.04, "head", deform=False)

tongue = bpy.data.objects.get("Tongue")
if tongue is not None:
    root, tip = Vector(tongue["root"]), Vector(tongue["tip"])
    mid = root.lerp(tip, 0.45)
    bone("tongue_01", root, mid, "head")
    bone("tongue_02", mid, tip, "tongue_01", True)

# tail follows the gently curved metaball spine of the tail
pts = []
for i in range(7):
    t = i / 6
    pts.append((0, 0.18 + t * 0.290, 0.204 - 0.025 * math.sin(t * math.pi * 0.85) + 0.036 * (t ** 1.55)))
prev = "hips"
for i in range(6):
    n = f"tail_{i + 1:02d}"
    bone(n, pts[i], pts[i + 1], prev, connect=(i > 0))
    prev = n

for s, sx in (("L", 1), ("R", -1)):
    x = sx * 0.05
    bone(f"shoulder.{s}", (sx * 0.035, -0.06, 0.25), (x, -0.085, 0.165), "chest")
    bone(f"upperarm.{s}", (x, -0.085, 0.165), (x, -0.075, 0.10), f"shoulder.{s}", True)
    bone(f"forearm.{s}", (x, -0.075, 0.10), (x, -0.10, 0.03), f"upperarm.{s}", True)
    bone(f"hand.{s}", (x, -0.10, 0.03), (x, -0.135, 0.012), f"forearm.{s}", True)
    x = sx * 0.06
    bone(f"thigh.{s}", (x, 0.11, 0.19), (x, 0.075, 0.115), "hips")
    bone(f"shin.{s}", (x, 0.075, 0.115), (x, 0.16, 0.065), f"thigh.{s}", True)
    bone(f"foot.{s}", (x, 0.16, 0.065), (x, 0.13, 0.016), f"shin.{s}", True)
    bone(f"toe.{s}", (x, 0.13, 0.016), (x, 0.09, 0.01), f"foot.{s}", True)

bpy.ops.object.mode_set(mode='OBJECT')

# ---------- bind body with automatic (heat) weights ----------
body.parent = None
for m in list(body.modifiers):
    if m.type == 'ARMATURE':
        body.modifiers.remove(m)
body.vertex_groups.clear()
bpy.ops.object.select_all(action='DESELECT')
body.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.parent_set(type='ARMATURE_AUTO')
# the tongue bones sit inside the head: they must not pull on the skin
for nm in ("tongue_01", "tongue_02"):
    vg = body.vertex_groups.get(nm)
    if vg:
        body.vertex_groups.remove(vg)
bpy.ops.object.select_all(action='DESELECT')
body.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.vertex_group_normalize_all(lock_active=False)
# any vertex left without weights (it only had tongue influence) follows the head
head_vg = body.vertex_groups["head"]
orphans = [v.index for v in body.data.vertices if not any(g.weight > 1e-4 for g in v.groups)]
if orphans:
    head_vg.add(orphans, 1.0, 'REPLACE')
counts = {vg.name: 0 for vg in body.vertex_groups}
for v in body.data.vertices:
    for g in v.groups:
        if g.weight > 0.01:
            counts[body.vertex_groups[g.group].name] += 1
unweighted = sum(1 for v in body.data.vertices if not any(g.weight > 0.01 for g in v.groups))
print("weights:", counts)
print("unweighted verts:", unweighted)

# ---------- fur proxy: copy the skin weights so shells follow the skin exactly ----------
proxy = bpy.data.objects.get("FurProxy")
if proxy is not None:
    proxy.vertex_groups.clear()
    for m in list(proxy.modifiers):
        proxy.modifiers.remove(m)
    for vg in body.vertex_groups:
        proxy.vertex_groups.new(name=vg.name)
    dt = proxy.modifiers.new("WeightXfer", 'DATA_TRANSFER')
    dt.object = body
    dt.use_vert_data = True
    dt.data_types_verts = {'VGROUP_WEIGHTS'}
    dt.vert_mapping = 'POLYINTERP_NEAREST'
    dt.layers_vgroup_select_src = 'ALL'
    dt.layers_vgroup_select_dst = 'NAME'
    bpy.ops.object.select_all(action='DESELECT')
    proxy.hide_set(False)
    proxy.select_set(True)
    bpy.context.view_layer.objects.active = proxy
    bpy.ops.object.modifier_apply(modifier=dt.name)
    proxy.hide_set(True)

# ---------- tongue: skinned to its two bones ----------
if tongue is not None:
    mw = tongue.matrix_world.copy()
    tongue.parent = rig
    tongue.matrix_world = mw
    for m in list(tongue.modifiers):
        tongue.modifiers.remove(m)
    tongue.modifiers.new("Armature", 'ARMATURE').object = rig

# ---------- rigid parts ride on their bones ----------
for nm, bn in (("Eye_L", "head"), ("Eye_R", "head"), ("Cornea_L", "head"), ("Cornea_R", "head"),
               ("Nose", "head"), ("Lids", "head"), ("Whiskers", "head"),
               ("Pupil_L", "head"), ("Pupil_R", "head"),
               ("Mouth", "head"), ("Lid_L", "lid.L"), ("Lid_R", "lid.R"),
               ("Ear_L", "ear.L"), ("Ear_R", "ear.R"), ("EarTuft_L", "ear.L"), ("EarTuft_R", "ear.R")):
    ob = bpy.data.objects.get(nm)
    if ob is None:
        continue
    mw = ob.matrix_world.copy()
    ob.parent = rig
    ob.parent_type = 'BONE'
    ob.parent_bone = bn
    ob.matrix_world = mw
