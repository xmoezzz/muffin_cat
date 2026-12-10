# Muffin - step 6b: soft silky long-hair tufts on top of the shell undercoat.
# Broad, overlapping feathered ribbons oriented tangentially with transferred smooth body
# normals so the chest ruff, cheek fluff, belly skirt, britches, and plume tail read as soft
# fluffy British Longhair locks without dark self-shadow patches or stiff icicle spikes.
# Runs after 06_fur.py and reuses its per-vertex fields (co, no, L_full, col, comb, stand, droop).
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

N_CARDS = 9200
ROWS = 6
VARIANTS = 4

# ------------------------------------------------------------------ silky wispy lock texture atlas
def make_lock_atlas(path, cell_w=256, h=1024, seed=21):
    rng = np.random.default_rng(seed)
    W = cell_w * VARIANTS
    alpha = np.zeros((h, W), np.float32)
    tint = np.zeros((h, W), np.float32)
    ky, kx = np.mgrid[-3:4, -3:4]
    for var in range(VARIANTS):
        x_off = var * cell_w
        # 4-5 delicate sub-wisps per lock so tips read as silky fine cat hairs, NOT flat bird feathers
        clumps = rng.uniform(0.18, 0.82, rng.integers(4, 6))
        for _ in range(95):
            x0 = rng.uniform(0.08, 0.92)
            cx = clumps[rng.integers(0, len(clumps))]
            lenf = rng.uniform(0.45, 0.98)
            amp = rng.uniform(0.015, 0.042)
            freq = rng.uniform(0.9, 2.2)
            ph = rng.uniform(0, 2 * np.pi)
            t = np.linspace(0, lenf, int(h * lenf * 1.4))
            gather = np.clip(t / lenf, 0, 1) ** 1.25 * 0.58
            x = x0 * (1 - gather) + cx * gather + amp * np.sin(2 * np.pi * freq * t + ph) * (0.25 + t)
            px = x * (cell_w - 14) + 7 + x_off
            py = t * (h - 8)
            # fine silky individual hair wisps with smooth wispy tips
            rad = 2.1 * (1.0 - 0.68 * (t / lenf)) + 0.45
            root_fade = np.clip(t / 0.07, 0.25, 1.0)
            tip_fade = np.clip((lenf - t) / 0.16, 0.0, 1.0)
            col_s = rng.uniform(0.89, 1.05)
            for dy, dx in zip(ky.ravel(), kx.ravel()):
                yy = np.clip(np.round(py).astype(int) + dy, 0, h - 1)
                xx = np.clip(np.round(px).astype(int) + dx, x_off, x_off + cell_w - 1)
                d = np.hypot(xx - px, yy - py)
                a = np.clip(1.22 - d / rad, 0, 1) * root_fade * tip_fade
                cur = alpha[yy, xx]
                upd = a > cur
                alpha[yy[upd], xx[upd]] = a[upd]
                tint[yy[upd], xx[upd]] = col_s * (0.87 + 0.17 * (t[upd] / lenf))
    # clean bright colour bleed into transparent pixels so alpha-to-coverage has zero dark fringes
    rgba = np.stack([tint, tint, tint, alpha], -1)
    rgba[..., :3] = np.clip(np.where(alpha[..., None] > 0.01, rgba[..., :3], 0.96), 0, 1)
    img = bpy.data.images.get("hair_lock") or bpy.data.images.new("hair_lock", W, h, alpha=True)
    img.scale(W, h)
    img.alpha_mode = 'STRAIGHT'
    img.pixels.foreach_set(rgba.astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    print("lock atlas coverage", round(float((alpha > 0.32).mean()), 3))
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
lt = nt.nodes.new("ShaderNodeMath"); lt.operation = 'LESS_THAN'; lt.inputs[1].default_value = 0.32
inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
nt.links.new(tex.outputs["Alpha"], lt.inputs[0])
nt.links.new(lt.outputs[0], inv.inputs[1])
nt.links.new(inv.outputs[0], bsdf.inputs["Alpha"])
bsdf.inputs["Roughness"].default_value = 0.65
for nm, v in (("Sheen Weight", 0.7), ("Sheen Roughness", 0.45), ("Specular IOR Level", 0.25)):
    if nm in bsdf.inputs:
        bsdf.inputs[nm].default_value = v
for attr, val in (("blend_method", 'CLIP'), ("surface_render_method", 'DITHERED')):
    try:
        setattr(m, attr, val)
    except (AttributeError, TypeError):
        pass
m.use_backface_culling = False
m["muffin_alpha_cutoff"] = 0.32

# ------------------------------------------------------------------ placement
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

# Focus silky flowing tufts on the cheek halo (发腮长毛), billowing chest ruff, belly skirt,
# britches, and plume tail so the head silhouette reads as airy British Longhair fur, not a buzz-cut ball!
t_y, t_z, t_ax = cent[:, 1], cent[:, 2], np.abs(cent[:, 0])
is_tail = smooth(0.19, 0.24, t_y) * smooth(0.12, 0.16, t_z)
is_ruff = smooth(-0.04, -0.12, t_y) * smooth(0.13, 0.22, t_z) * smooth(0.285, 0.240, t_z)
# lush silky cheek ruffs & ear-side fluff sweeping outward and back (matched to 7bf6a16c & b4febd78)
is_cheek = smooth(-0.14, -0.220, t_y) * smooth(0.268, 0.298, t_z) * smooth(0.375, 0.340, t_z) * smooth(0.038, 0.062, t_ax)
is_skirt = smooth(0.0, -0.35, Nt[:, 2]) * smooth(-0.14, -0.06, t_y) * smooth(0.20, 0.14, t_y)
is_britches = smooth(0.10, 0.16, t_y) * smooth(0.06, 0.11, t_z) * (1 - is_tail)
# avoid cards right under the chin fold where sitting bends the neck sharply
chin_keepout = smooth(-0.16, -0.22, t_y) * smooth(0.295, 0.268, t_z) * smooth(0.235, 0.260, t_z) * smooth(0.048, 0.022, t_ax)

zone = np.maximum.reduce([is_tail * 1.35, is_ruff * 1.60, is_cheek * 2.40, is_skirt * 0.85, is_britches * 0.95])
want = area * (smooth(0.018, 0.044, Lt) ** 1.05) * (0.08 + zone) * (1.0 - 0.9 * chin_keepout)
prob = want / want.sum()
pick = rng.choice(len(tris), N_CARDS, p=prob)
r1, r2 = rng.random(N_CARDS), rng.random(N_CARDS)
flip = r1 + r2 > 1
r1[flip], r2[flip] = 1 - r1[flip], 1 - r2[flip]
bary = np.stack([1 - r1 - r2, r1, r2], 1)

vweights = [{g.group: g.weight for g in v.groups} for v in pme.vertices]
down = np.array((0, 0, -1.0))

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
    # natural, plush tuft length: silky layered fluff on chest ruff & tapered plume tail
    is_t = float(smooth(0.19, 0.24, root[1]))
    is_r = float(smooth(-0.04, -0.12, root[1]) * smooth(0.14, 0.23, root[2]) * smooth(0.285, 0.24, root[2]))
    boost = 1.0 + 0.16 * max(is_t, is_r)
    length = float((L_full[tri] * w3).sum()) * rng.uniform(0.86, 1.26) * boost
    length *= 1.0 - 0.55 * float(smooth(0.36, 0.47, root[1]))   # graceful tapered tail tip
    base_col = (col[tri] * w3[:, None]).sum(0)

    # soft silky loft hugging the body curve smoothly (no feather-cape step on shoulders)
    lift = 0.18 + 0.26 * st + 0.12 * is_t + 0.08 * is_r
    lift = min(lift, 0.80)
    d0 = n * lift + cb * np.sqrt(max(1 - lift ** 2, 0.0))
    d0 += rng.normal(0, 0.09, 3)
    side = np.cross(cb, n); side /= np.linalg.norm(side) + 1e-9
    # delicate overlapping silky fur ribbons (not wide bird-feather paddles)
    width0 = rng.uniform(0.013, 0.021) * np.sqrt(max(length, 0.01) / 0.05)

    pts = [root + n * 0.004]
    dir_ = d0 / np.linalg.norm(d0)
    step = length / ROWS
    sag = (0.75 + 1.85 * dr) * rng.uniform(0.75, 1.25)
    for k in range(ROWS):
        s = (k + 1) / ROWS
        dir_ = dir_ + cb * 1.10 / ROWS + down * sag * s / ROWS
        dir_ /= np.linalg.norm(dir_)
        pts.append(pts[-1] + dir_ * step)

    wsum = {}
    for vi, wv in zip(tri, w3):
        for g, gw in vweights[vi].items():
            wsum[g] = wsum.get(g, 0.0) + gw * wv
    tot = sum(wsum.values()) or 1.0
    var = rng.integers(0, VARIANTS)

    # orient ribbon mostly TANGENTIALLY (facing outward like layered fur feathers) with slight
    # organic tilt so silhouettes still have soft volumetric fullness
    tilt = rng.uniform(-0.35, 0.35)
    rows = []
    for k, p in enumerate(pts):
        s = k / ROWS
        seg = (pts[min(k + 1, ROWS)] - pts[max(k - 1, 0)])
        seg /= np.linalg.norm(seg) + 1e-9
        ax = side * 0.90 + n * tilt
        ax -= seg * np.dot(ax, seg)
        ax /= np.linalg.norm(ax) + 1e-9
        w = width0 * (1.0 - 0.38 * s)
        # clean root-to-tip brightening so overlapping tufts blend seamlessly with shell fur
        cc = np.clip(base_col * (0.90 + 0.16 * s), 0, 1)
        pair = []
        for u, sgn in ((0.0, -1), (1.0, 1)):
            v = bm.verts.new(p + ax * (sgn * w / 2))
            v[cl] = (*cc, 1.0)
            for g, gw in wsum.items():
                v[dl][g] = gw / tot
            # gently blend smooth body normal with slight outward arch across the tuft
            vn = n + ax * (sgn * 0.14)
            vn /= np.linalg.norm(vn) + 1e-9
            smooth_normals.append(tuple(vn))
            pair.append((v, ((var + u) / VARIANTS, s)))
        rows.append(pair)
    for k in range(ROWS):
        quad = [rows[k][0], rows[k][1], rows[k + 1][1], rows[k + 1][0]]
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

# Apply transferred smooth body normals: eliminates dark patchy self-shading on cards!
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
