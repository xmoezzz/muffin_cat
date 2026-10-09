# Muffin - step 6b: flowing long-hair cards on top of the shell undercoat.
# Shells give density but read like plush at the silhouette; real longhair shows silky locks
# that flow and droop. Each card is a curved, tapered ribbon textured with a procedural lock
# of hair (4 variants in one atlas), rooted on the fur proxy where the coat is long, combed
# along the same field as the shells, drooping more the longer it is, and skinned like the skin.
# Runs after 06_fur.py and reuses its per-vertex fields (co, no, L_full, col, comb, stand, droop).
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector

scene = bpy.context.scene
ROOT = "/Users/xmoe/Documents/muffin"
TEX = os.path.join(ROOT, "blender", "textures")
proxy = bpy.data.objects["FurProxy"]
rig = bpy.data.objects["MuffinRig"]
pme = proxy.data
assert len(co) == len(pme.vertices), "06_fur.py fields must be for FurProxy"

N_CARDS = 9000
ROWS = 7                      # segments along a card
VARIANTS = 4

# ------------------------------------------------------------------ lock texture atlas
def make_lock_atlas(path, cell_w=256, h=1024, seed=21):
    rng = np.random.default_rng(seed)
    W = cell_w * VARIANTS
    alpha = np.zeros((h, W), np.float32)
    tint = np.zeros((h, W), np.float32)
    ky, kx = np.mgrid[-3:4, -3:4]
    for var in range(VARIANTS):
        x_off = var * cell_w
        clumps = rng.uniform(0.38, 0.62, rng.integers(1, 3))
        for _ in range(64):
            x0 = rng.uniform(0.08, 0.92)
            cx = clumps[rng.integers(0, len(clumps))]
            lenf = rng.uniform(0.62, 1.0)
            amp = rng.uniform(0.01, 0.035)
            freq = rng.uniform(1.0, 2.6)
            ph = rng.uniform(0, 2 * np.pi)
            t = np.linspace(0, lenf, int(h * lenf * 2))
            gather = np.clip(t / lenf, 0, 1) ** 1.4
            x = x0 * (1 - gather) + cx * gather + amp * np.sin(2 * np.pi * freq * t + ph) * (0.3 + t)
            px = x * (cell_w - 8) + 4 + x_off
            py = t * (h - 4)
            rad = 2.2 * (1 - 0.8 * t / lenf) + 0.4
            col = rng.uniform(0.85, 1.05)
            for dy, dx in zip(ky.ravel(), kx.ravel()):
                yy = np.clip(np.round(py).astype(int) + dy, 0, h - 1)
                xx = np.clip(np.round(px).astype(int) + dx, x_off, x_off + cell_w - 1)
                d = np.hypot(xx - px, yy - py)
                a = np.clip(1.3 - d / rad, 0, 1)
                cur = alpha[yy, xx]
                upd = a > cur
                alpha[yy[upd], xx[upd]] = a[upd]
                tint[yy[upd], xx[upd]] = col * (0.78 + 0.27 * (t[upd] / lenf))
    rgba = np.stack([tint, tint, tint, alpha], -1)
    rgba[..., :3] = np.clip(rgba[..., :3] + (alpha[..., None] == 0) * 0.9, 0, 1)  # no dark halo
    img = bpy.data.images.get("hair_lock") or bpy.data.images.new("hair_lock", W, h, alpha=True)
    img.scale(W, h)
    img.alpha_mode = 'STRAIGHT'
    img.pixels.foreach_set(rgba.astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    print("lock atlas coverage", round(float((alpha > 0.3).mean()), 3))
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
lt = nt.nodes.new("ShaderNodeMath"); lt.operation = 'LESS_THAN'; lt.inputs[1].default_value = 0.35
inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
nt.links.new(tex.outputs["Alpha"], lt.inputs[0])
nt.links.new(lt.outputs[0], inv.inputs[1])
nt.links.new(inv.outputs[0], bsdf.inputs["Alpha"])
bsdf.inputs["Roughness"].default_value = 0.5
for attr, val in (("blend_method", 'CLIP'), ("surface_render_method", 'DITHERED')):
    try:
        setattr(m, attr, val)
    except (AttributeError, TypeError):
        pass
m.use_backface_culling = False
m["muffin_alpha_cutoff"] = 0.35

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
Lt = L_full[tris].mean(1)
want = area * smooth(0.022, 0.06, Lt) ** 1.2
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

for i in range(N_CARDS):
    tri = tris[pick[i]]
    w3 = bary[i]
    root = (co[tri] * w3[:, None]).sum(0)
    n = (no[tri] * w3[:, None]).sum(0); n /= np.linalg.norm(n) + 1e-9
    cb = (comb[tri] * w3[:, None]).sum(0); cb /= np.linalg.norm(cb) + 1e-9
    st = float((stand[tri] * w3).sum())
    dr = float((droop[tri] * w3).sum())
    length = float((L_full[tri] * w3).sum()) * rng.uniform(1.25, 1.85)
    length *= 1.0 - 0.55 * float(smooth(0.40, 0.50, root[1]))   # taper toward the tail tip: no spikes
    base_col = (col[tri] * w3[:, None]).sum(0)
    # silky locks leave the coat at a shallow angle, then follow the comb and fall with gravity
    lift = 0.22 + 0.33 * st
    d0 = n * lift + cb * np.sqrt(max(1 - lift ** 2, 0.0))
    d0 += rng.normal(0, 0.10, 3)
    side = np.cross(cb, n); side /= np.linalg.norm(side) + 1e-9
    width0 = rng.uniform(0.011, 0.019) * np.sqrt(length / 0.06)
    pts = [root - n * 0.001]
    dir_ = d0 / np.linalg.norm(d0)
    step = length / ROWS
    sag = (1.1 + 3.0 * dr) * rng.uniform(0.7, 1.3)
    for k in range(ROWS):
        s = (k + 1) / ROWS
        dir_ = dir_ + cb * 0.9 / ROWS + down * sag * s / ROWS
        dir_ /= np.linalg.norm(dir_)
        pts.append(pts[-1] + dir_ * step)
    # weights: blend of the root triangle's vertex weights
    wsum = {}
    for vi, wv in zip(tri, w3):
        for g, gw in vweights[vi].items():
            wsum[g] = wsum.get(g, 0.0) + gw * wv
    tot = sum(wsum.values()) or 1.0
    var = rng.integers(0, VARIANTS)
    # ribbon faces the silhouette: width mostly along the normal, a bit along the side
    rows = []
    for k, p in enumerate(pts):
        s = k / ROWS
        seg = (pts[min(k + 1, ROWS)] - pts[max(k - 1, 0)])
        seg /= np.linalg.norm(seg) + 1e-9
        ax = side * 0.5 + n * 0.85
        ax -= seg * np.dot(ax, seg)
        ax /= np.linalg.norm(ax) + 1e-9
        w = width0 * (1 - 0.55 * s)
        cc = np.clip(base_col * (0.80 + 0.32 * s), 0, 1)
        pair = []
        for u, sgn in ((0.0, -1), (1.0, 1)):
            v = bm.verts.new(p + ax * (sgn * w / 2))
            v[cl] = (*cc, 1.0)
            for g, gw in wsum.items():
                v[dl][g] = gw / tot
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
