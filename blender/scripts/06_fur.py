# Muffin - step 6: long-hair shell fur.
# Builds a soft plush tileable strand texture and N skinned shell layers offset along
# normal + comb + gravity. Smooth normal preservation and soft tapered clumps prevent
# stipple noise at the silhouette in both Blender and Bevy.
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector

scene = bpy.context.scene
ROOT = os.environ.get("MUFFIN_ROOT") or (os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) if "__file__" in globals() else os.getcwd())
TEX = os.path.join(ROOT, "blender", "textures")
os.makedirs(TEX, exist_ok=True)

N_SHELLS = 28
TILE_M = 0.048            # world size of one strand-texture tile (softer macro longhair clumps)
TEX_SIZE = 1024

body = bpy.data.objects["FurProxy"]
rig = bpy.data.objects["MuffinRig"]

# ---------------------------------------------------------------- strand texture
def make_strands(path, size=TEX_SIZE, seed=3):
    rng = np.random.default_rng(seed)
    alpha = np.zeros((size, size), np.float32)
    tint = np.ones((size, size), np.float32)
    px_per_m = size / TILE_M
    n_clumps = 180
    cx = rng.uniform(0, size, n_clumps)
    cy = rng.uniform(0, size, n_clumps)
    clen = rng.uniform(0.62, 1.0, n_clumps) ** 0.65
    ctint = rng.uniform(0.91, 1.04, n_clumps)
    strands = 8500
    which = rng.integers(0, n_clumps, strands)
    spread = 0.0028 * px_per_m
    sx = (cx[which] + rng.normal(0, spread, strands)) % size
    sy = (cy[which] + rng.normal(0, spread, strands)) % size
    sh = np.clip(clen[which] * rng.uniform(0.84, 1.0, strands), 0.25, 1.0)
    # dense downy undercoat fills the base cleanly
    under = rng.random(strands) < 0.36
    sh[under] *= rng.uniform(0.34, 0.60, under.sum())
    # slightly plumper soft strands eliminate harsh stipple static on silhouettes
    rad_px = rng.uniform(0.00090, 0.00150, strands) * px_per_m
    R = int(np.ceil(rad_px.max())) + 1
    oy, ox = np.mgrid[-R:R + 1, -R:R + 1]
    for i in range(strands):
        x0, y0 = int(sx[i]), int(sy[i])
        d = np.sqrt((ox + x0 - sx[i]) ** 2 + (oy + y0 - sy[i]) ** 2) / rad_px[i]
        prof = sh[i] * np.clip(1 - d, 0, 1) ** 0.55
        ys = (oy + y0) % size
        xs = (ox + x0) % size
        cur = alpha[ys, xs]
        m = prof > cur
        alpha[ys[m], xs[m]] = prof[m]
        tint[ys[m], xs[m]] = ctint[which[i]] * (1.0 if not under[i] else 0.94)
    rgba = np.stack([tint, tint, tint, alpha], axis=-1)
    rgba[..., :3] = np.clip(rgba[..., :3], 0, 1)
    img = bpy.data.images.get("fur_strands") or bpy.data.images.new("fur_strands", size, size, alpha=True)
    img.scale(size, size)
    img.alpha_mode = 'STRAIGHT'
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    cov = [(alpha > t).mean() for t in (0.05, 0.3, 0.6, 0.9)]
    print("strand coverage @0.05/.3/.6/.9:", [round(float(c), 3) for c in cov])
    return img

strand_img = make_strands(os.path.join(TEX, "fur_strands.png"))

# ---------------------------------------------------------------- per-vertex fields (rest pose)
me = body.data
N = len(me.vertices)
co = np.empty(N * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(N, 3)
no = np.empty(N * 3, np.float32); me.vertices.foreach_get("normal", no); no = no.reshape(N, 3)
L = np.empty(N, np.float32); me.attributes["fur_len"].data.foreach_get("value", L)
col = np.empty(N * 4, np.float32); me.color_attributes["Coat"].data.foreach_get("color", col)
col = col.reshape(N, 4)[:, :3]
X, Y, Z = co.T
AX = np.abs(X)

def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)

def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)

edges = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get("vertices", edges)
edges = edges.reshape(-1, 2)
deg = np.bincount(edges.ravel(), minlength=N).astype(np.float32)

def laplace(a, iters, keep=0.0):
    a = a.copy()
    for _ in range(iters):
        acc = np.zeros_like(a)
        np.add.at(acc, edges[:, 0], a[edges[:, 1]])
        np.add.at(acc, edges[:, 1], a[edges[:, 0]])
        nb = acc / np.maximum(deg, 1)[(...,) + (None,) * (a.ndim - 1)]
        a = keep * a + (1 - keep) * nb
    return a

no = laplace(no, 10, keep=0.25)
no = no / np.maximum(np.linalg.norm(no, axis=1, keepdims=True), 1e-9)
L = laplace(L, 4, keep=0.45)

rng = np.random.default_rng(11)
nz = laplace(rng.normal(0, 1, N), 7, keep=0.2)
nz = nz / max(float(np.abs(nz).max()), 1e-6)
L = L * (1 + 0.12 * nz)

# Preserve full longhair lengths for layered hair cards; smoothly cap shell depth so 28 shells
# stay velvety & seamless with zero onion-ring stepping while hair cards drape freely outside
L_full = L.copy()
L = np.minimum(L_full, 0.028 + 0.36 * np.maximum(L_full - 0.028, 0.0))

head = smooth(-0.13, -0.17, Y) * smooth(0.262, 0.292, Z)
tail = smooth(0.195, 0.245, Y) * smooth(0.12, 0.16, Z)
legs = 1 - smooth(0.075, 0.135, Z)
belly = smooth(-0.08, -0.45, no[:, 2]) * (1 - head) * (1 - tail)
ruff = smooth(-0.04, -0.13, Y) * smooth(0.15, 0.24, Z) * (1 - head * 0.8)

d_body = np.tile(np.array((0, 1.0, -0.50)), (N, 1))
# face groom radiates gently from nose and around the wider-set eyes across plush cheeks
nose = np.array((0, -0.289, 0.312))
d_head = unit(co - nose) + np.array((0, 0.48, 0.0))
for ex in (0.0310, -0.0310):
    rel = co - np.array((ex, -0.2525, 0.3385))
    w_eye = np.exp(-(np.linalg.norm(rel, axis=1) / 0.028) ** 2)[:, None]
    d_head = d_head * (1 - w_eye) + (unit(rel) + np.array((0, 0.35, 0.0))) * w_eye
d_cheek = np.stack([np.sign(X) * 1.0, np.full(N, 0.45), np.full(N, -0.35)], 1)
d_down = np.tile(np.array((0, 0.18, -1.0)), (N, 1))
d_tail = np.tile(np.array((0, 1.0, -0.10)), (N, 1))

cheek = head * smooth(0.038, 0.068, AX) * smooth(0.345, 0.295, Z)
d = d_body
d = d * (1 - ruff[:, None]) + d_down * ruff[:, None]
d = d * (1 - belly[:, None]) + d_down * belly[:, None]
d = d * (1 - legs[:, None]) + d_down * legs[:, None]
d = d * (1 - head[:, None]) + d_head * head[:, None]
d = d * (1 - cheek[:, None]) + d_cheek * cheek[:, None]
d = d * (1 - tail[:, None]) + d_tail * tail[:, None]
d = unit(laplace(unit(d + rng.normal(0, 0.18, (N, 3))), 3, keep=0.4))
comb = unit(d - no * np.sum(d * no, 1, keepdims=True))

# flowing longhair loft: stronger directional comb & gravity drape rather than stiff radial fuzz
stand = np.full(N, 0.68)
stand = stand * (1 - tail) + 0.76 * tail
stand = stand * (1 - ruff) + 0.74 * ruff
stand = stand * (1 - head) + 0.66 * head
lie = np.sqrt(np.clip(1 - stand ** 2, 0.0, 1.0))
droop = 0.26 * smooth(0.018, 0.052, L) * (1 - tail * 0.45)

# ---------------------------------------------------------------- materials
def fur_material(i, h):
    name = f"Fur_{i:02d}"
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"):
            nt.nodes.remove(n)
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = strand_img; tex.interpolation = 'Linear'
    vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Coat"
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'
    mul.inputs[0].default_value = 1.0
    nt.links.new(vc.outputs["Color"], mul.inputs[6])
    nt.links.new(tex.outputs["Color"], mul.inputs[7])
    nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])
    lt = nt.nodes.new("ShaderNodeMath"); lt.operation = 'LESS_THAN'
    lt.inputs[1].default_value = h
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(tex.outputs["Alpha"], lt.inputs[0])
    nt.links.new(lt.outputs[0], inv.inputs[1])
    nt.links.new(inv.outputs[0], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = 0.68
    for nm, v in (("Sheen Weight", 0.75), ("Sheen Roughness", 0.45), ("Specular IOR Level", 0.25)):
        if nm in bsdf.inputs:
            bsdf.inputs[nm].default_value = v
    for attr, val in (("blend_method", 'CLIP'), ("surface_render_method", 'DITHERED')):
        try:
            setattr(m, attr, val)
        except (AttributeError, TypeError):
            pass
    try:
        m.alpha_threshold = h
    except AttributeError:
        pass
    m.use_backface_culling = False
    m["muffin_fur_cutoff"] = float(h)
    return m

# ---------------------------------------------------------------- build shells
def uv_scale_of(me, uv):
    area3d = sum(p.area for p in me.polygons)
    uv_area = 0.0
    for p in me.polygons:
        idx = list(p.loop_indices)
        a = uv[idx[0]]
        for k in range(1, len(idx) - 1):
            b, c = uv[idx[k]], uv[idx[k + 1]]
            uv_area += abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) * 0.5
    return math.sqrt(area3d / max(uv_area, 1e-12)) / TILE_M

def grow(src, me, co, no, L, col, comb, stand, lie, droop, out_name, parent_bone=None):
    """Stack N_SHELLS offset copies of `src` (in its local space) into one mesh object."""
    old = bpy.data.objects.get(out_name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    N = len(me.vertices)
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    scale = uv_scale_of(me, uv)
    poly_v = [tuple(p.vertices) for p in me.polygons]
    keep = [i for i, pv in enumerate(poly_v) if max(L[list(pv)]) > 0.0020]
    used = sorted({vi for fi in keep for vi in poly_v[fi]})
    loop_uv = [[uv[li] for li in p.loop_indices] for p in me.polygons]
    weights = [[(g.group, g.weight) for g in v.groups] for v in me.vertices]
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    cl = bm.verts.layers.float_color.new("Coat")
    dl = bm.verts.layers.deform.new()
    down = np.array((0, 0, -1.0))
    if parent_bone is not None:
        down = np.array(src.matrix_world.to_3x3().inverted() @ Vector((0, 0, -1.0)))
    for s_ in range(1, N_SHELLS + 1):
        # slightly denser shell spacing near the outer tips where strands taper
        h = (s_ / N_SHELLS) ** 0.92
        pos = co + (no * (stand * h)[:, None] + comb * (lie * h)[:, None]
                    + down * (droop * h * h)[:, None]) * L[:, None]
        # clean soft ambient-occlusion gradient: soft warm shadow at roots, luminous marshmallow tips
        c = np.clip(col * (0.87 + 0.13 * (h ** 0.65)) * (1.0 + 0.06 * (h ** 2)), 0, 1)
        verts = {}
        for vi in used:
            v = bm.verts.new(pos[vi])
            v[cl] = (*c[vi], 1.0)
            for g, w in weights[vi]:
                v[dl][g] = w
            verts[vi] = v
        for fi in keep:
            f = bm.faces.new([verts[vi] for vi in poly_v[fi]])
            f.material_index = s_ - 1
            f.smooth = True
            for loop, puv in zip(f.loops, loop_uv[fi]):
                loop[uvl].uv = (puv[0] * scale, puv[1] * scale)
    fme = bpy.data.meshes.new(out_name)
    bm.to_mesh(fme)
    bm.free()
    ob = bpy.data.objects.new(out_name, fme)
    scene.collection.objects.link(ob)
    for s_ in range(1, N_SHELLS + 1):
        fme.materials.append(fur_material(s_, (s_ - 0.5) / N_SHELLS * 0.92))
    fme.color_attributes.active_color = fme.color_attributes["Coat"]
    fme.color_attributes.render_color_index = fme.color_attributes.find("Coat")
    if parent_bone is None:
        for vg in src.vertex_groups:
            ob.vertex_groups.new(name=vg.name)
        ob.parent = rig
        ob.modifiers.new("Armature", 'ARMATURE').object = rig
    else:
        ob.matrix_world = src.matrix_world.copy()
        mw = ob.matrix_world.copy()
        ob.parent = rig
        ob.parent_type = 'BONE'
        ob.parent_bone = parent_bone
        ob.matrix_world = mw
    print(out_name, "verts", len(fme.vertices))
    return ob

grow(body, me, co, no, L, col, comb, stand, lie, droop, "MuffinFur")

# ---- ears: plush velvety cream back & soft fluffy rim ----
for side in ("L", "R"):
    ear = bpy.data.objects[f"Ear_{side}"]
    em = ear.data
    if not em.uv_layers:
        em.uv_layers.new(name="UVMap")
        for loop in em.loops:
            p = em.vertices[loop.vertex_index].co
            em.uv_layers.active.data[loop.index].uv = (p.x, p.z)
    n_ = len(em.vertices)
    eco = np.empty(n_ * 3, np.float32); em.vertices.foreach_get("co", eco); eco = eco.reshape(n_, 3)
    eno = np.empty(n_ * 3, np.float32); em.vertices.foreach_get("normal", eno); eno = eno.reshape(n_, 3)
    eL = np.empty(n_, np.float32); em.attributes["fur_len"].data.foreach_get("value", eL)
    eL = eL * 1.45  # fluffier longhair ear backs & soft rim fur
    ecol = np.empty(n_ * 4, np.float32); em.color_attributes["Coat"].data.foreach_get("color", ecol)
    ecol = ecol.reshape(n_, 4)[:, :3]
    tip_dir = np.tile(np.array((0, 0, 1.0)), (n_, 1))
    ecomb = unit(tip_dir - eno * np.sum(tip_dir * eno, 1, keepdims=True))
    estand = np.full(n_, 0.68)
    grow(ear, em, eco, eno, eL, ecol, ecomb, estand, np.sqrt(1 - estand ** 2), np.zeros(n_),
         f"EarFur_{side}", parent_bone=f"ear.{side}")

skin = bpy.data.materials["Skin"]
nt = skin.node_tree
bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
bsdf.inputs["Roughness"].default_value = 0.85
