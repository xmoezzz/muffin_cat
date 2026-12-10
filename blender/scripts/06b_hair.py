# Muffin - step 6b: luxurious layered British Longhair lock cards draping over the shell undercoat.
# Roots anchor deep inside the dense shell coat with feathered staggered root fades (never visible
# as flat paper edges), while silky multi-wisp ribbons sweep cleanly OUTSIDE the shell silhouette
# across the body mantle, billowing snowy-white chest ruff, airy cheek halo, belly skirt, hind
# britches, leg feathering, and squirrel-plume tail.
# Runs after 06_fur.py and reuses its per-vertex fields (co, no, L, L_full, col, comb, stand, droop).
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector

scene = bpy.context.scene
ROOT = os.environ.get("MUFFIN_ROOT") or (os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) if "__file__" in globals() else os.getcwd())
TEX = os.path.join(ROOT, "blender", "textures")
proxy = bpy.data.objects["FurProxy"]
rig = bpy.data.objects["MuffinRig"]
pme = proxy.data
assert len(co) == len(pme.vertices), "06_fur.py fields must be for FurProxy"

N_CARDS = 14000
ROWS = 5
VARIANTS = 4

# ------------------------------------------------------------------ fine silky multi-wisp lock atlas
def make_lock_atlas(path, cell_w=256, h=1024, seed=37):
    rng = np.random.default_rng(seed)
    W = cell_w * VARIANTS
    alpha = np.zeros((h, W), np.float32)
    tint = np.full((h, W), 0.97, np.float32)

    u = np.linspace(0.0, 1.0, cell_w, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]

    def sm(e0, e1, x):
        t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    for var in range(VARIANTS):
        x_off = var * cell_w
        a_cell = np.zeros((h, cell_w), np.float32)
        t_cell = np.full((h, cell_w), 0.97, np.float32)

        # 7 fine silky overlapping sub-wisps per lock:
        # - staggered soft feathered roots (tapered teardrop base -> ZERO rectangular tape edges!)
        # - delicate silky longitudinal fibers throughout
        # - staggered airy pointed tips so every silhouette breaks into fine cat hairs
        n_plumes = 7
        centers = np.linspace(0.22, 0.78, n_plumes) + rng.uniform(-0.03, 0.03, n_plumes)
        for j in range(n_plumes):
            is_mid = 1.0 - abs(j - (n_plumes - 1) * 0.5) / ((n_plumes - 1) * 0.5 + 1e-6)
            v0 = float(rng.uniform(0.02, 0.09) if is_mid > 0.35 else rng.uniform(0.08, 0.18))
            lenf = float(rng.uniform(0.76, 0.99) if is_mid > 0.35 else rng.uniform(0.56, 0.84))
            x0 = float(0.50 + (centers[j] - 0.50) * 0.65)
            x1 = float(np.clip(centers[j] + (0.50 - centers[j]) * rng.uniform(0.15, 0.45) + rng.uniform(-0.05, 0.05), 0.12, 0.88))
            amp = float(rng.uniform(0.014, 0.034)) * (1.0 if rng.random() > 0.5 else -1.0)
            freq = float(rng.uniform(0.8, 1.5))
            ph = float(rng.uniform(0.0, 2.0 * np.pi))

            span = max(lenf - v0, 0.25)
            t = np.clip((v - v0) / span, 0.0, 1.2)
            active = (v >= v0).astype(np.float32)
            cx = x0 * (1.0 - t ** 1.1) + x1 * (t ** 1.1) + amp * np.sin(2.0 * np.pi * freq * t + ph) * (t ** 1.15)
            # teardrop profile: gently narrower at the root, full at mid-lock, tapering to fine silky point
            root_pinch = 0.52 + 0.48 * sm(0.0, 0.24, t)
            hw = float(rng.uniform(0.095, 0.145)) * root_pinch * np.clip(1.0 - t, 0.0, 1.0) ** 0.78
            d = np.abs(u - cx) / np.maximum(hw, 1e-4)

            u_rel = (u - cx) / np.maximum(hw, 0.02)
            f1 = rng.uniform(22.0, 32.0)
            f2 = rng.uniform(46.0, 64.0)
            p1, p2 = rng.uniform(0, 6.28), rng.uniform(0, 6.28)
            fibers = (0.54 + 0.28 * np.sin(u_rel * f1 + v * 2.5 + p1)
                      + 0.18 * np.sin(u_rel * f2 - v * 3.4 + p2))

            edge_soft = 1.0 - sm(0.38, 1.02, d + (1.0 - fibers) * (0.34 + 0.46 * np.clip(t, 0, 1)))
            root_fade = sm(0.0, 0.18, t)
            tip_fade = 1.0 - sm(0.80, 1.0, t)
            a_p = np.clip(edge_soft * root_fade * tip_fade * active * 1.15, 0.0, 1.0)

            plume_tint = float(rng.uniform(0.94, 1.03)) * (0.93 + 0.11 * np.clip(t, 0, 1)) * (0.94 + 0.10 * fibers)
            upd = a_p > a_cell
            a_cell = np.where(upd, a_p, a_cell)
            t_cell = np.where(upd, plume_tint, t_cell)

        # 18 delicate fine wispy cat-hair tips fanning past the edges
        for _ in range(18):
            v0 = float(rng.uniform(0.06, 0.24))
            lenf = float(rng.uniform(0.55, 0.98))
            x0 = float(rng.uniform(0.24, 0.76))
            x1 = float(np.clip(x0 + rng.uniform(-0.20, 0.20), 0.05, 0.95))
            amp = float(rng.uniform(-0.04, 0.04))
            t = np.clip((v - v0) / max(lenf - v0, 0.2), 0.0, 1.2)
            active = (v >= v0).astype(np.float32)
            cx = x0 * (1.0 - t) + x1 * t + amp * np.sin(np.pi * 1.5 * t) * t
            hw = float(rng.uniform(0.011, 0.022)) * np.clip(1.0 - t, 0.0, 1.0) ** 0.55 + 0.0035
            d = np.abs(u - cx) / hw
            a_w = np.clip((1.0 - d) * 1.30, 0.0, 1.0) * sm(0.0, 0.16, t) * (1.0 - sm(0.84, 1.0, t)) * active
            w_tint = float(rng.uniform(0.95, 1.05)) * (0.94 + 0.09 * np.clip(t, 0, 1))
            upd = a_w > a_cell
            a_cell = np.where(upd, a_w, a_cell)
            t_cell = np.where(upd, w_tint, t_cell)

        alpha[:, x_off:x_off + cell_w] = a_cell
        tint[:, x_off:x_off + cell_w] = np.where(a_cell > 0.02, t_cell, 0.97)

    rgba = np.stack([tint, tint, tint, alpha], -1)
    rgba[..., :3] = np.clip(rgba[..., :3], 0.0, 1.0)
    img = bpy.data.images.get("hair_lock") or bpy.data.images.new("hair_lock", W, h, alpha=True)
    img.scale(W, h)
    img.alpha_mode = 'STRAIGHT'
    img.pixels.foreach_set(rgba.astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    print("lock atlas coverage @0.28:", round(float((alpha > 0.28).mean()), 3))
    return img

lock_img = make_lock_atlas(os.path.join(TEX, "hair_lock.png"))

# ------------------------------------------------------------------ material
m = bpy.data.materials.get("HairCard") or bpy.data.materials.new("HairCard")
m.use_nodes = True
nt = m.node_tree
for n in list(nt.nodes):
    if n.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"):
        nt.nodes.remove(n)
bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = lock_img
vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Coat"
mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'
mul.inputs[0].default_value = 1.0
nt.links.new(vc.outputs["Color"], mul.inputs[6])
nt.links.new(tex.outputs["Color"], mul.inputs[7])
nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])
lt = nt.nodes.new("ShaderNodeMath"); lt.operation = 'LESS_THAN'; lt.inputs[1].default_value = 0.28
inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
nt.links.new(tex.outputs["Alpha"], lt.inputs[0])
nt.links.new(lt.outputs[0], inv.inputs[1])
nt.links.new(inv.outputs[0], bsdf.inputs["Alpha"])
bsdf.inputs["Roughness"].default_value = 0.68
for nm, v_ in (("Sheen Weight", 0.78), ("Sheen Roughness", 0.42), ("Specular IOR Level", 0.20)):
    if nm in bsdf.inputs:
        bsdf.inputs[nm].default_value = v_
for attr, val in (("blend_method", 'CLIP'), ("surface_render_method", 'DITHERED')):
    try:
        setattr(m, attr, val)
    except (AttributeError, TypeError):
        pass
m.use_backface_culling = False
m["muffin_alpha_cutoff"] = 0.28

# ------------------------------------------------------------------ full-coat longhair placement
rng = np.random.default_rng(31)
tris = []
for p in pme.polygons:
    vs = list(p.vertices)
    for k in range(1, len(vs) - 1):
        tris.append((vs[0], vs[k], vs[k + 1]))
tris = np.array(tris)
a, b, c = co[tris[:, 0]], co[tris[:, 1]], co[tris[:, 2]]
area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
cent = (a + b + c) / 3.0
Lt = L_full[tris].mean(1)
Nt = no[tris].mean(1)

t_y, t_z, t_ax = cent[:, 1], cent[:, 2], np.abs(cent[:, 0])
is_tail = smooth(0.18, 0.24, t_y) * smooth(0.11, 0.16, t_z)
is_ruff = smooth(0.01, -0.12, t_y) * smooth(0.11, 0.22, t_z) * smooth(0.300, 0.245, t_z)
# airy British Longhair cheek ruffs & ear-side halo framing both sides of the face
is_cheek = smooth(-0.10, -0.220, t_y) * smooth(0.262, 0.296, t_z) * smooth(0.382, 0.335, t_z) * smooth(0.044, 0.066, t_ax)
# gentle back-of-crown fluff (keep front forehead & brow clean plush shell fur!)
is_crown = smooth(-0.12, -0.210, t_y) * smooth(0.358, 0.390, t_z) * smooth(-0.232, -0.195, t_y)
is_skirt = smooth(0.08, -0.35, Nt[:, 2]) * smooth(-0.14, -0.05, t_y) * smooth(0.20, 0.13, t_y)
is_britches = smooth(0.08, 0.16, t_y) * smooth(0.05, 0.115, t_z) * (1 - is_tail)
is_leg_feather = smooth(-0.01, -0.10, t_y) * smooth(0.05, 0.14, t_z) * smooth(-0.05, 0.50, Nt[:, 1])

# strictly protect eyes, brow, forehead front, nose, philtrum, chin tip, and whisker pads
d_eye_l = np.linalg.norm(cent - np.array((0.0310, -0.2525, 0.3385)), axis=1)
d_eye_r = np.linalg.norm(cent - np.array((-0.0310, -0.2525, 0.3385)), axis=1)
d_nose  = np.linalg.norm(cent - np.array((0.0, -0.281, 0.312)), axis=1)
eye_clear  = 1.0 - smooth(0.028, 0.044, np.minimum(d_eye_l, d_eye_r))
nose_clear = 1.0 - smooth(0.028, 0.044, d_nose)
face_front_clear = smooth(-0.212, -0.242, t_y) * smooth(0.272, 0.294, t_z) * smooth(0.392, 0.365, t_z) * smooth(0.060, 0.040, t_ax)
# smooth out the chin-to-chest crease so no horizontal collar strip sits right under the chin
chin_lip = smooth(-0.195, -0.240, t_y) * smooth(0.252, 0.272, t_z) * smooth(0.305, 0.282, t_z) * smooth(0.055, 0.025, t_ax)
face_keepout = np.clip(np.maximum.reduce([eye_clear, nose_clear, face_front_clear, chin_lip * 0.85]), 0.0, 1.0)
paw_sole = (1.0 - smooth(0.015, 0.038, t_z)) * smooth(-0.10, -0.60, Nt[:, 2])

zone = np.maximum.reduce([
    is_tail * 2.50,
    is_ruff * 2.60,
    is_cheek * 2.80,
    is_crown * 0.45,
    is_skirt * 1.65,
    is_britches * 1.60,
    is_leg_feather * 1.15,
])
want = area * (smooth(0.018, 0.044, Lt) ** 0.90) * (0.65 + zone) * (1.0 - face_keepout) * (1.0 - paw_sole)
prob = want / want.sum()
pick = rng.choice(len(tris), N_CARDS, p=prob)
r1, r2 = rng.random(N_CARDS), rng.random(N_CARDS)
flip = r1 + r2 > 1
r1[flip], r2[flip] = 1 - r1[flip], 1 - r2[flip]
bary = np.stack([1 - r1 - r2, r1, r2], 1)

vweights = [{g.group: g.weight for g in v.groups} for v in pme.vertices]
down = np.array((0.0, 0.0, -1.0))

bm = bmesh.new()
uvl = bm.loops.layers.uv.new("UVMap")
cl = bm.verts.layers.float_color.new("Coat")
dl = bm.verts.layers.deform.new()
smooth_normals = []  # store transferred smooth body normal per created vertex

for i in range(N_CARDS):
    tri = tris[pick[i]]
    w3 = bary[i]
    root = (co[tri] * w3[:, None]).sum(0)
    n = (no[tri] * w3[:, None]).sum(0); n /= np.linalg.norm(n) + 1e-9
    cb = (comb[tri] * w3[:, None]).sum(0); cb /= np.linalg.norm(cb) + 1e-9
    st = float((stand[tri] * w3).sum())
    dr = float((droop[tri] * w3).sum())
    L_sh = float((L[tri] * w3).sum())
    L_f = float((L_full[tri] * w3).sum())

    is_t = float(smooth(0.18, 0.24, root[1]) * smooth(0.11, 0.16, root[2]))
    is_r = float(smooth(0.01, -0.12, root[1]) * smooth(0.11, 0.22, root[2]) * smooth(0.300, 0.245, root[2]))
    is_ch = float(smooth(-0.10, -0.220, root[1]) * smooth(0.262, 0.296, root[2])
                  * smooth(0.382, 0.335, root[2]) * smooth(0.044, 0.066, abs(root[0])))
    is_cr = float(smooth(-0.12, -0.210, root[1]) * smooth(0.358, 0.390, root[2]))
    is_head_any = float(smooth(-0.13, -0.18, root[1]) * smooth(0.265, 0.295, root[2]))

    # Balanced British Longhair lock length: lush & clearly longhair without hiding paws or face
    boost = 1.0 + 0.16 * is_t + 0.12 * is_r + 0.22 * is_ch
    length = L_f * rng.uniform(0.84, 1.18) * boost
    length *= 1.0 - 0.18 * float(smooth(0.38, 0.48, root[1]))
    # keep upper neck / throat ruff slightly shorter so it tiers cleanly into the bigger chest mane
    throat = float(smooth(-0.12, -0.20, root[1]) * smooth(0.22, 0.275, root[2]))
    length *= (1.0 - 0.30 * throat)
    base_col = (col[tri] * w3[:, None]).sum(0)

    flow_cb = cb.copy()
    if is_ch > 0.25:
        sgn_x = 1.0 if root[0] >= 0.0 else -1.0
        ch_dir = np.array((sgn_x * 1.15, 0.36, -0.22))
        ch_dir /= np.linalg.norm(ch_dir)
        flow_cb = flow_cb * (1.0 - 0.68 * is_ch) + ch_dir * (0.68 * is_ch)
        flow_cb /= np.linalg.norm(flow_cb) + 1e-9
    elif is_r > 0.25:
        r_dir = np.array((root[0] * 1.4, -0.15, -1.0))
        r_dir /= np.linalg.norm(r_dir)
        flow_cb = flow_cb * (1.0 - 0.50 * is_r) + r_dir * (0.50 * is_r)
        flow_cb /= np.linalg.norm(flow_cb) + 1e-9
    elif is_t > 0.25:
        # tail plume flows along tail & flares gracefully outward (stays clean in sit/sleep curls!)
        t_dir = np.array((root[0] * 1.8, 0.92, -0.28))
        t_dir /= np.linalg.norm(t_dir)
        flow_cb = flow_cb * (1.0 - 0.42 * is_t) + t_dir * (0.42 * is_t)
        flow_cb /= np.linalg.norm(flow_cb) + 1e-9

    # Anchor roots DEEP inside the dense shell fur (18-42% shell height) so NO card root edge
    # is ever exposed, while the feathered mid-shaft & tips sweep cleanly outside the shell coat!
    root_lift = 0.002 + L_sh * st * rng.uniform(0.18, 0.42)
    lift = 0.24 + 0.22 * st + 0.20 * is_t + 0.14 * is_r + 0.22 * is_ch - 0.10 * is_cr
    lift = min(max(lift, 0.18), 0.72)
    d0 = n * lift + flow_cb * np.sqrt(max(1.0 - lift ** 2, 0.0))
    d0 += rng.normal(0.0, 0.09, 3)
    d0 /= np.linalg.norm(d0) + 1e-9

    side = np.cross(flow_cb, n)
    if np.linalg.norm(side) < 1e-6:
        side = np.cross(np.array((0.0, 0.0, 1.0)), n)
    side /= np.linalg.norm(side) + 1e-9

    # Finer delicate ribbons on head/cheeks/throat, fuller layered locks on body/mane/tail
    width0 = rng.uniform(0.017, 0.029) * np.sqrt(max(length, 0.015) / 0.060)
    if is_head_any > 0.25 or is_ch > 0.25 or is_cr > 0.25:
        width0 *= 0.56
    elif throat > 0.35:
        width0 *= 0.72
    elif is_t > 0.3:
        width0 *= 1.08

    pts = [root + n * root_lift]
    dir_ = d0.copy()
    step = length / ROWS
    sag = (0.65 + 1.55 * dr + 0.32 * is_t + 0.38 * is_r) * rng.uniform(0.78, 1.22)
    for k in range(ROWS):
        s = (k + 1) / ROWS
        dir_ = dir_ + flow_cb * (1.25 / ROWS) + down * (sag * s / ROWS)
        dir_ /= np.linalg.norm(dir_) + 1e-9
        nxt = pts[-1] + dir_ * step
        if nxt[2] < 0.008:
            nxt = nxt.copy()
            nxt[2] = 0.008 + 0.002 * s
        pts.append(nxt)

    wsum = {}
    for vi, wv in zip(tri, w3):
        for g, gw in vweights[vi].items():
            wsum[g] = wsum.get(g, 0.0) + gw * wv
    tot = sum(wsum.values()) or 1.0
    var = rng.integers(0, VARIANTS)

    # Keep ribbons mostly TANGENTIAL so the front face (outward smooth normal +n) faces the viewer
    # cleanly from every angle -> eliminates dark grey/blue backface patches!
    tilt = rng.uniform(-0.28, 0.28) if rng.random() < 0.85 else rng.uniform(-0.46, 0.46)

    rows = []
    for k, p in enumerate(pts):
        s = k / ROWS
        seg = (pts[min(k + 1, ROWS)] - pts[max(k - 1, 0)])
        seg /= np.linalg.norm(seg) + 1e-9
        ax = side * 0.92 + n * tilt
        ax -= seg * np.dot(ax, seg)
        ax /= np.linalg.norm(ax) + 1e-9
        # gently pinch the root (k=0) and taper smoothly toward the tips
        root_taper = 0.55 + 0.45 * min(s / 0.25, 1.0)
        w = width0 * root_taper * (1.0 - 0.30 * s)
        # luminous root-to-tip shading matching the plush shell undercoat seamlessly
        cc = np.clip(base_col * (0.93 + 0.13 * s), 0.0, 1.0)
        pair = []
        for u_c, sgn in ((0.0, -1), (1.0, 1)):
            v_bm = bm.verts.new(p + ax * (sgn * w * 0.5))
            v_bm[cl] = (*cc, 1.0)
            for g, gw in wsum.items():
                v_bm[dl][g] = gw / tot
            vn = n * 0.90 + ax * (sgn * 0.12)
            vn /= np.linalg.norm(vn) + 1e-9
            smooth_normals.append(tuple(vn))
            pair.append((v_bm, ((var + u_c) / VARIANTS, s)))
        rows.append(pair)
    for k in range(ROWS):
        q0, q1, q2, q3 = rows[k][0], rows[k][1], rows[k + 1][1], rows[k + 1][0]
        # guarantee front face normal points outward (+n) so GPU backface normal flip never darkens front cards
        e1 = q1[0].co - q0[0].co
        e2 = q3[0].co - q0[0].co
        geo_n = e1.cross(e2)
        quad = [q0, q1, q2, q3] if (geo_n.x * n[0] + geo_n.y * n[1] + geo_n.z * n[2]) >= 0 else [q0, q3, q2, q1]
        f = bm.faces.new([q[0] for q in quad])
        f.smooth = True
        for loop, q in zip(f.loops, quad):
            loop[uvl].uv = q[1]

old = bpy.data.objects.get("MuffinHair")
if old:
    bpy.data.objects.remove(old, do_unlink=True)
hme = bpy.data.meshes.new("MuffinHair")
bm.to_mesh(hme)
bm.free()

# Apply transferred smooth body normals so 14k overlapping locks shade like one cohesive fluffy coat
hme.normals_split_custom_set_from_vertices(smooth_normals)

hair = bpy.data.objects.new("MuffinHair", hme)
scene.collection.objects.link(hair)
hme.materials.append(m)
hme.color_attributes.active_color = hme.color_attributes["Coat"]
hme.color_attributes.render_color_index = hme.color_attributes.find("Coat")
for vg in proxy.vertex_groups:
    hair.vertex_groups.new(name=vg.name)
hair.parent = rig
hair.modifiers.new("Armature", 'ARMATURE').object = rig
print("hair cards", N_CARDS, "verts", len(hme.vertices))
