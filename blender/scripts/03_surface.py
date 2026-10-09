# Muffin - step 3: skin + fur proxy meshes, UVs, coat colour and fur-length attributes.
#   MuffinBody : ~45k verts, the visible skin (face, nose, paws carry the detail)
#   FurProxy   : ~13k verts copy the fur shells are grown from (keeps the shell count cheap)
# The coat pattern follows the reference photos: cream crown/back/tail, narrow white blaze
# between the eyes widening to a white muzzle and chin, big white bib, white legs and paws.
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix

scene = bpy.context.scene
body = bpy.data.objects["MuffinBody"]

def select_only(ob):
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob

def decimate(ob, target_verts):
    select_only(ob)
    mod = ob.modifiers.new("Decimate", 'DECIMATE')
    mod.ratio = min(1.0, target_verts / len(ob.data.vertices))
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.shade_smooth()

def smart_uv(ob):
    select_only(ob)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004,
                             area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode='OBJECT')

old = bpy.data.objects.get("FurProxy")
if old:
    bpy.data.objects.remove(old, do_unlink=True)
proxy = bpy.data.objects.new("FurProxy", body.data.copy())
scene.collection.objects.link(proxy)
decimate(body, 45000)
decimate(proxy, 13000)
smart_uv(proxy)

def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)

HEAD = np.array((0, -0.205, 0.335))
EYE_X, EYE_Z = 0.026, 0.3455
NOSE = np.array((0, -0.281, 0.309))

# linear-space colours sampled from the reference photos
CREAM_DEEP = np.array((0.55, 0.30, 0.13))
CREAM      = np.array((0.72, 0.46, 0.24))
WHITE      = np.array((0.87, 0.83, 0.77))
PINK       = np.array((0.86, 0.46, 0.48))
PAD        = np.array((0.70, 0.36, 0.36))

def coat(me):
    N = len(me.vertices)
    co = np.empty(N * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(N, 3)
    no = np.empty(N * 3, np.float32); me.vertices.foreach_get("normal", no); no = no.reshape(N, 3)
    X, Y, Z = co.T
    AX = np.abs(X)
    up = no[:, 2]

    def blob(c, r):
        return 1 - smooth(0.0, r, np.linalg.norm(co - np.asarray(c), axis=1))

    head = smooth(-0.13, -0.17, Y) * smooth(0.27, 0.30, Z)
    tail = smooth(0.20, 0.25, Y) * smooth(0.12, 0.16, Z)
    legs = 1 - smooth(0.07, 0.13, Z)
    paw = 1 - smooth(0.012, 0.04, Z)
    face_front = head * smooth(-0.245, -0.268, Y)

    # ---- white amount ----
    w = np.zeros(N)
    w = np.maximum(w, smooth(0.10, -0.35, up) * (1 - head) * (1 - tail))           # belly
    w = np.maximum(w, smooth(0.115, 0.075, Z) * (1 - tail))                           # lower body
    facing_front = smooth(-0.05, -0.55, no[:, 1])
    w = np.maximum(w, smooth(-0.06, -0.12, Y) * smooth(0.31, 0.22, Z) * facing_front * (1 - head))  # big bib
    front_leg = smooth(-0.05, -0.08, Y) * smooth(0.14, 0.11, Z) * smooth(0.075, 0.06, AX)  # front legs white
    w = np.maximum(w, front_leg)
    w = np.maximum(w, legs)
    # face: blaze ~7 mm half-width between the eyes, widening to the whisker pads
    # thin white line between the eyes, widening only below the eye line (as in the photos)
    half = 0.0035 + np.clip((EYE_Z - 0.012 - Z) * 0.9, 0, 0.05)
    blaze = face_front * smooth(0.003, -0.003, AX - half) * (1 - smooth(0.368, 0.38, Z))
    muzzle = head * smooth(0.322, 0.305, Z) * smooth(-0.23, -0.26, Y) * smooth(0.05, 0.035, AX)
    chin = head * smooth(0.297, 0.282, Z)
    w = np.maximum(w, np.maximum(blaze, np.maximum(muzzle, chin)))
    # hind legs: cream thighs, white feet
    thigh = smooth(0.06, 0.02, np.abs(Y - 0.12)) * smooth(0.035, 0.07, AX) * smooth(0.09, 0.13, Z)
    w = w * (1 - 0.85 * thigh)
    # tail: cream, paler underneath
    w = np.where(tail > 0.5, np.maximum(w * 0.3, smooth(0.0, -0.6, up) * 0.55), w)
    w = np.clip(w, 0, 1)

    deep = np.clip(smooth(0.24, 0.27, Z) * (1 - head) * smooth(0.5, 0.9, up)
                   + head * smooth(0.37, 0.41, Z) * 0.6, 0, 1)
    cream = CREAM * (1 - 0.6 * deep[:, None]) + CREAM_DEEP * (0.6 * deep[:, None])
    col = cream * (1 - w[:, None]) + WHITE * w[:, None]
    # around the eyes (reference close-ups): fur/skin a little darker right around the lids, and
    # the tear-duct line running from each inner corner down toward the nose
    er_ = 0.0150
    alm = ((AX - EYE_X) / (er_ * 0.98)) ** 2 + ((Z - EYE_Z) / (er_ * 0.70)) ** 2
    ring = smooth(0.9, 1.4, alm) * smooth(3.4, 2.0, alm) * (Y < -0.24)
    col = col * (1 - 0.2 * ring[:, None]) + np.array((0.45, 0.28, 0.15)) * 0.12 * ring[:, None]
    for sx in (-1, 1):
        a_ = np.array((sx * 0.0125, -0.267, 0.341))
        b_ = np.array((sx * 0.0072, -0.279, 0.326))
        ab = b_ - a_
        tp = np.clip(((co - a_) @ ab) / (ab @ ab), 0, 1)
        dist = np.linalg.norm(co - (a_ + tp[:, None] * ab), axis=1)
        tear = (1 - smooth(0.0012, 0.0036, dist)) * (1 - 0.6 * tp)
        col = col * (1 - 0.6 * tear[:, None]) + np.array((0.22, 0.13, 0.09)) * 0.6 * tear[:, None]
    # pink paw pads and toe beans underneath
    pad = paw * smooth(-0.3, -0.7, up)
    col = col * (1 - pad[:, None]) + PAD * pad[:, None]
    nose = np.clip(blob(NOSE, 0.008) * 1.6, 0, 1) * (Y < -0.272)
    col = col * (1 - nose[:, None]) + PINK * nose[:, None]

    # ---- fur length (m) ----
    L = np.full(N, 0.040)                                           # silky body coat
    L = np.where(up < -0.3, 0.05, L)                                # belly skirt
    ruff = smooth(-0.05, -0.13, Y) * smooth(0.16, 0.24, Z) * (1 - face_front)
    L = L * (1 - ruff) + 0.066 * ruff                               # mane / bib
    britches = smooth(0.12, 0.17, Y) * smooth(0.06, 0.10, Z) * (1 - tail)
    L = L * (1 - britches) + 0.055 * britches                       # hind "trousers"
    L = L * (1 - tail) + 0.078 * tail                               # plume tail
    L = L * (1 - head) + head * 0.017                               # plush head
    cheek = head * blob(HEAD + (0, -0.03, -0.035), 0.085) * smooth(0.042, 0.07, AX)
    L = np.maximum(L, 0.042 * cheek)                                # wide cheek ruff
    crown = head * smooth(0.365, 0.40, Z) * (1 - face_front)
    L = np.maximum(L, 0.03 * crown)                                 # domed, fluffy crown
    L = L * (1 - face_front * 0.7)                                  # short face fur
    L = L * (1 - legs * 0.6)                                        # legs: short so they read
    L = L * (1 - paw * 0.75)                                        # toes visible
    # almond-shaped clearance matching the eyelid opening (04b_face.py), not a round hole
    er = 0.0150
    almond = ((AX - EYE_X) / (er * 0.98)) ** 2 + ((Z - EYE_Z) / (er * 0.70)) ** 2
    eyes = smooth(1.12, 0.88, almond) * (Y < -0.24)          # fur right up to the lid margin
    L = L * (1 - 0.65 * smooth(4.0, 1.4, almond) * (Y < -0.24))  # short fine fur around the eyes
    muzzle_tip = np.clip(blob(NOSE + (0, 0, -0.008), 0.02) * 1.5, 0, 1)
    L = L * (1 - 0.8 * muzzle_tip)
    L = L * (1 - nose) * (1 - np.clip(eyes * 1.8, 0, 1)) * (1 - pad)
    L = np.clip(L, 0, None)

    for name in ("Coat", "fur_len"):
        if name in me.attributes:
            me.attributes.remove(me.attributes[name])
    ca = me.color_attributes.new("Coat", 'FLOAT_COLOR', 'POINT')
    ca.data.foreach_set("color", np.concatenate([col, np.ones((N, 1))], 1).astype(np.float32).ravel())
    me.color_attributes.active_color = ca
    me.color_attributes.render_color_index = me.color_attributes.find("Coat")
    me.attributes.new("fur_len", 'FLOAT', 'POINT').data.foreach_set("value", L.astype(np.float32))
    return L

coat(body.data)
L = coat(proxy.data)

mat = bpy.data.materials.get("Skin") or bpy.data.materials.new("Skin")
mat.use_nodes = True
nt = mat.node_tree
bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
vc = next((n for n in nt.nodes if n.type == "VERTEX_COLOR"), None) or nt.nodes.new("ShaderNodeVertexColor")
vc.layer_name = "Coat"
nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.8
for ob in (body, proxy, bpy.data.objects.get("Ear_L"), bpy.data.objects.get("Ear_R")):
    if ob is None:
        continue
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    if ob.name.startswith("Ear_"):
        ob.data.color_attributes.active_color = ob.data.color_attributes["Coat"]
        ob.data.color_attributes.render_color_index = ob.data.color_attributes.find("Coat")
proxy.hide_set(True)
proxy.hide_render = True
print("skin verts", len(body.data.vertices), "proxy verts", len(proxy.data.vertices),
      "fur_len max", float(L.max()))
