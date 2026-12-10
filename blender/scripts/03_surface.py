# Muffin - step 3: skin + fur proxy meshes, UVs, coat colour and fur-length attributes.
#   MuffinBody : ~45k verts, the visible skin (face, nose, paws carry the detail)
#   FurProxy   : ~15k verts copy the fur shells are grown from (smoother head/ruff coverage)
# The coat pattern follows the reference photos in pics/: warm peach-cream crown/back/tail
# with faint forehead tabby markings, soft white blaze between the eyes widening to snowy white
# whisker pads, chin, big plush ruff/bib, white front legs and paws.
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
decimate(proxy, 15000)
smart_uv(proxy)

def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)

HEAD = np.array((0, -0.205, 0.328))
EYE_X, EYE_Y, EYE_Z = 0.0310, -0.2525, 0.3385
EYE_R = 0.0156
NOSE = np.array((0, -0.281, 0.312))

# linear-space colours calibrated for AgX / Bevy PBR (warm peach-apricot cream matching pics/)
CREAM_DEEP = np.array((0.54, 0.28, 0.11))
CREAM      = np.array((0.72, 0.44, 0.20))
CREAM_PALE = np.array((0.82, 0.59, 0.36))
WHITE      = np.array((0.91, 0.88, 0.84))
PINK       = np.array((0.90, 0.43, 0.46))
PAD        = np.array((0.75, 0.40, 0.40))

def coat(me):
    N = len(me.vertices)
    co = np.empty(N * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(N, 3)
    no = np.empty(N * 3, np.float32); me.vertices.foreach_get("normal", no); no = no.reshape(N, 3)
    X, Y, Z = co.T
    AX = np.abs(X)
    up = no[:, 2]

    def blob(c, r):
        return 1 - smooth(0.0, r, np.linalg.norm(co - np.asarray(c), axis=1))

    head = smooth(-0.13, -0.17, Y) * smooth(0.262, 0.292, Z)
    tail = smooth(0.195, 0.245, Y) * smooth(0.11, 0.155, Z)
    legs = 1 - smooth(0.06, 0.155, Z)     # smoother transition from torso into legs!
    paw = 1 - smooth(0.015, 0.048, Z)
    face_front = head * smooth(-0.240, -0.264, Y)

    # ---- white amount ----
    w = np.zeros(N)
    w = np.maximum(w, smooth(0.08, -0.38, up) * (1 - head) * (1 - tail))           # belly
    w = np.maximum(w, smooth(0.12, 0.070, Z) * (1 - tail))                         # lower body
    facing_front = smooth(0.02, -0.45, no[:, 1])
    # big generous snowy-white chest ruff / bib flowing down from chin over the chest
    w = np.maximum(w, smooth(-0.03, -0.11, Y) * smooth(0.32, 0.20, Z) * facing_front * (1 - head * 0.72))
    # white front legs & shoulders front
    front_leg = smooth(-0.04, -0.078, Y) * smooth(0.17, 0.11, Z) * smooth(0.088, 0.058, AX)
    w = np.maximum(w, front_leg)
    w = np.maximum(w, legs)
    # face: narrow feathered white teardrop blaze between wider-set eyes widening cleanly into
    # snowy-white muzzle butterfly while warm peach-cream sweeps around both cheeks (7bf6a16c)
    half = 0.0055 + np.clip((EYE_Z - 0.005 - Z) * 1.25, 0, 0.048)
    blaze = face_front * smooth(0.0055, -0.0045, AX - half) * (1 - smooth(0.356, 0.382, Z))
    muzzle = head * smooth(0.320, 0.303, Z) * smooth(-0.232, -0.262, Y) * smooth(0.048, 0.028, AX)
    chin = head * smooth(0.294, 0.278, Z) * smooth(-0.19, -0.24, Y) * smooth(0.055, 0.032, AX)
    w = np.maximum(w, np.maximum(blaze, np.maximum(muzzle, chin)))
    # hind legs: warm peach-cream thighs, white socks/paws
    thigh = smooth(0.075, 0.02, np.abs(Y - 0.115)) * smooth(0.032, 0.070, AX) * smooth(0.080, 0.135, Z)
    w = w * (1 - 0.88 * thigh)
    # tail: warm peach-cream top & sides, pale creamy-white fluffy underside
    w = np.where(tail > 0.5, np.maximum(w * 0.22, smooth(0.10, -0.58, up) * 0.55), w)
    w = np.clip(w, 0, 1)

    # warm peach-cream gradient + distinct soft forehead tabby markings (seen in 5a935297 & 7bf6a16c)
    deep = np.clip(smooth(0.22, 0.27, Z) * (1 - head) * smooth(0.35, 0.90, up)
                   + head * smooth(0.345, 0.390, Z) * 0.65, 0, 1)
    brow_zone = head * smooth(-0.225, -0.258, Y) * smooth(0.346, 0.362, Z) * (1 - smooth(0.378, 0.398, Z))
    tabby = brow_zone * smooth(0.008, 0.017, AX) * (0.5 + 0.5 * np.cos((AX - 0.017) * 280.0))
    cheek_pale = head * smooth(0.038, 0.068, AX) * smooth(0.335, 0.290, Z)

    cream = CREAM * (1 - 0.58 * deep[:, None]) + CREAM_DEEP * (0.58 * deep[:, None])
    cream = cream * (1 - 0.52 * tabby[:, None]) + CREAM_DEEP * (0.52 * tabby[:, None])
    cream = cream * (1 - 0.28 * cheek_pale[:, None]) + CREAM_PALE * (0.28 * cheek_pale[:, None])
    col = cream * (1 - w[:, None]) + WHITE * w[:, None]

    # keep eye area bright and clean (no dark panda rings!)
    alm = ((AX - EYE_X) / (EYE_R * 1.02)) ** 2 + ((Z - EYE_Z) / (EYE_R * 0.78)) ** 2
    ring = smooth(0.95, 1.15, alm) * smooth(1.45, 1.18, alm) * (Y < -0.236)
    col = col * (1 - 0.06 * ring[:, None])

    # pink paw pads strictly underneath the foot
    pad = paw * smooth(-0.65, -0.90, up) * (Z < 0.012)
    col = col * (1 - pad[:, None]) + PAD * pad[:, None]
    nose = np.clip(blob(NOSE, 0.0068) * 1.6, 0, 1) * (Y < -0.272)
    col = col * (1 - nose[:, None]) + PINK * nose[:, None]

    # ---- fur length (m): balanced British Longhair coat (fluffy mane, cheek halo, feathered legs, plume tail) ----
    L = np.full(N, 0.046)                                           # lush flowing long body coat
    belly_skirt = smooth(0.05, -0.38, up) * (1 - head) * (1 - tail)
    L = L * (1 - belly_skirt) + 0.058 * belly_skirt                 # soft draping belly skirt
    # tiered snowy-white chest ruff / mane ("大围脖") framing throat & chest without hiding paws
    ruff = smooth(0.01, -0.125, Y) * smooth(0.12, 0.22, Z) * smooth(0.305, 0.245, Z)
    L = L * (1 - ruff) + 0.068 * ruff
    britches = smooth(0.08, 0.17, Y) * smooth(0.055, 0.12, Z) * (1 - tail)
    L = L * (1 - britches) + 0.058 * britches                       # fluffy hind trousers ("毛裤")
    # luxurious squirrel-plume tail ("大长毛尾")
    tail_tip = smooth(0.36, 0.48, Y)
    L = L * (1 - tail) + (0.080 * (1 - 0.34 * tail_tip)) * tail
    L = L * (1 - head) + head * 0.021                               # plush velvety-long head base
    # airy feathery cheek ruffs ("发腮长毛") + ear-side fluff breaking up the head silhouette
    cheek = head * blob(HEAD + (0, -0.008, -0.014), 0.108) * smooth(0.042, 0.064, AX)
    L = np.maximum(L, 0.060 * cheek)
    crown = head * smooth(0.352, 0.392, Z) * (1 - face_front * 0.65)
    L = np.maximum(L, 0.030 * crown)                                # soft plush crown fur
    L = L * (1 - face_front * 0.58)                                 # keep face center neat & expressive
    # fluffy feathered legs (longhair feathering behind front legs while keeping cute paws clear)
    L = L * (1 - legs * 0.40)
    front_feather = smooth(-0.01, -0.10, Y) * smooth(0.05, 0.14, Z) * smooth(-0.05, 0.55, no[:, 1]) * (1 - head)
    L = np.maximum(L, 0.046 * front_feather)
    L = L * (1 - paw * 0.62)

    # tight eye clearance so plush fur overlaps directly onto the crisp dark eyeliner
    eyes = smooth(1.02, 0.84, alm) * (Y < -0.236)
    L = L * (1 - 0.38 * smooth(1.85, 1.05, alm) * (Y < -0.236))
    muzzle_tip = np.clip(blob(NOSE + (0, 0, -0.005), 0.017) * 1.5, 0, 1)
    # keep philtrum right below the nose neat so the cute pink nose & subtle ":3" line read cleanly
    philtrum_trim = np.clip(blob(NOSE + (0, -0.002, -0.008), 0.009) * 1.5, 0, 1)
    L = L * (1 - 0.72 * muzzle_tip) * (1 - 0.65 * philtrum_trim)
    L = L * (1 - nose) * (1 - np.clip(eyes * 1.9, 0, 1)) * (1 - pad)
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
bsdf.inputs["Roughness"].default_value = 0.85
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
