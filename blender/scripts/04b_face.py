# Muffin - step 4b: nose leather, crisp feline eyeliner rims, blink lids, whiskers, mouth,
# tongue, and fluffy white ear furnishings (all ride on the head/ear bones later).
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

scene = bpy.context.scene
body = bpy.data.objects["MuffinBody"]
bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())

for nm in ("Nose", "Lids", "Whiskers", "Mouth", "Tongue", "EarTuft_L", "EarTuft_R"):
    ob = bpy.data.objects.get(nm)
    if ob:
        bpy.data.objects.remove(ob, do_unlink=True)

def mat(name, color, rough, sheen=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    return m

def smooth(e0, e1, x):
    t = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3 - 2 * t)

def surface_point(origin, direction):
    hit = bvh.ray_cast(Vector(origin), Vector(direction).normalized())
    return hit[0], hit[1]

# ---------------- nose leather: dainty pink rounded inverted triangle with soft nostrils ----------------
p, n = surface_point((0, -0.5, 0.3125), (0, 1, 0))
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=1.0)
for v in bm.verts:
    x, y, z = v.co
    w = 0.0108 * (0.44 + 0.56 * (z + 1) / 2)       # dainty salmon-pink nose matching 7bf6a16c
    v.co = Vector((x * w, y * 0.0046, z * 0.0072))
    # crisp cute comma nostril dimples on lower front
    for sx in (-1, 1):
        d = math.hypot(v.co.x - sx * 0.0035, v.co.z + 0.0012)
        if v.co.y < 0 and d < 0.0022:
            v.co.y += 0.0018 * (1 - d / 0.0022)
nm = bpy.data.meshes.new("Nose")
bm.to_mesh(nm); bm.free()
nose = bpy.data.objects.new("Nose", nm)
scene.collection.objects.link(nose)
for f in nm.polygons:
    f.use_smooth = True
nm.materials.append(mat("NoseLeather", (0.93, 0.44, 0.46), 0.36))
nose.matrix_world = (Matrix.Translation(p + Vector((0, 0.0010, 0.0005)))
                     @ Matrix.Rotation(math.radians(-15), 4, 'X'))

# ---------------- feline eyeliner & lid rim: authentic almond-round British Longhair eyes ----------------
EYE_R = bpy.data.objects["Eye_L"].dimensions.x / 2
MASK_R = EYE_R * 1.045
APER_A, APER_UP, APER_LO = 0.96, 0.64, 0.70

body_bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
body_col = body.data.color_attributes["Coat"]

def coat_at(p):
    loc, _, fi, _ = body_bvh.find_nearest(p)
    vs = body.data.polygons[fi].vertices
    c = [sum(body_col.data[v].color[k] for v in vs) / len(vs) for k in range(3)]
    return c

def aperture(xn, outward):
    """Upper/lower boundary (in units of R) of the eye opening at normalised x in [-1, 1]."""
    t = max(0.0, 1 - xn * xn)
    tilt = 0.09 * xn * outward                     # classic subtle feline slant (outer corner slightly up)
    up = APER_UP * t ** 0.55 + tilt
    lo = -APER_LO * t ** 0.62 + tilt
    lo -= 0.13 * math.exp(-((xn + outward) / 0.24) ** 2)   # crisp inner feline tear-duct corner
    return up, lo

lid_mat = mat("Eyelid", (1, 1, 1), 0.98)
nt = lid_mat.node_tree
bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
vcn = next((n for n in nt.nodes if n.type == "VERTEX_COLOR"), None) or nt.nodes.new("ShaderNodeVertexColor")
vcn.layer_name = "Coat"
nt.links.new(vcn.outputs["Color"], bsdf.inputs["Base Color"])
if "Specular IOR Level" in bsdf.inputs:
    bsdf.inputs["Specular IOR Level"].default_value = 0.0

bm = bmesh.new()
cl = bm.verts.layers.float_color.new("Coat")
RIM_DARK = (0.032, 0.020, 0.016)                  # crisp feline dark brown-black eyeliner
for side in ("L", "R"):
    eye = bpy.data.objects[f"Eye_{side}"]
    mw = eye.matrix_world.copy()
    rot = mw.to_3x3().normalized()
    outward = 1.0 if (rot @ Vector((1, 0, 0))).x * (1 if side == "L" else -1) > 0 else -1.0
    NPHI, NROW = 72, 8
    rows = []
    for j in range(NROW):
        rho = j / (NROW - 1)
        row = []
        for i in range(NPHI):
            phi = 2 * math.pi * i / NPHI
            dx, dz = math.cos(phi), math.sin(phi)
            lo_r, hi_r = 0.0, 1.2
            for _ in range(30):
                mid = (lo_r + hi_r) / 2
                xn = mid * dx / APER_A
                if abs(xn) >= 1:
                    hi_r = mid
                    continue
                up, lo = aperture(xn, outward)
                if lo <= mid * dz <= up:
                    lo_r = mid
                else:
                    hi_r = mid
            bx, bz = lo_r * dx, lo_r * dz
            r2 = min(bx * bx + bz * bz, 0.98)
            edge = Vector((bx, -math.sqrt(1 - r2), bz))
            # tuck neatly back into the socket (88 deg) instead of bulging past the cheeks
            back = Vector((dx * math.sin(math.radians(88)), -math.cos(math.radians(88)), dz * math.sin(math.radians(88))))
            dirv = edge.lerp(back, rho ** 0.85).normalized()
            p_local = dirv * MASK_R
            if j == 0:
                p_local = dirv * (MASK_R * 0.980)  # crisp rim hugs the cornea (> 1.02 * EYE_R)
            elif j == 1:
                p_local = dirv * (MASK_R * 0.986)  # smooth eyeliner edge, always outside Eye_L
            else:
                # stay strictly outside Eye_L (>= 1.022 * EYE_R) so the eyeball never pokes through
                p_local = dirv * (MASK_R * 0.984)
            pw = mw @ p_local
            v = bm.verts.new(pw)
            inner = max(0.0, -dx * outward)
            if j <= 1:
                pink = (inner ** 7) * 0.42 if j == 0 else 0.0
                v[cl] = tuple(RIM_DARK[k] * (1 - pink) + (0.62, 0.38, 0.38)[k] * pink for k in range(3)) + (1.0,)
            elif j == 2:
                c = coat_at(pw)
                mix = 0.65
                v[cl] = tuple(RIM_DARK[k] * (1 - mix) + c[k] * 0.96 * mix for k in range(3)) + (1.0,)
            else:
                c = coat_at(pw)
                v[cl] = (c[0] * 0.96, c[1] * 0.96, c[2] * 0.96, 1.0)
            row.append(v)
        rows.append(row)
    for j in range(NROW - 1):
        for i in range(NPHI):
            bm.faces.new((rows[j][i], rows[j][(i + 1) % NPHI], rows[j + 1][(i + 1) % NPHI], rows[j + 1][i]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
lm = bpy.data.meshes.new("Lids")
bm.to_mesh(lm); bm.free()
lids = bpy.data.objects.new("Lids", lm)
scene.collection.objects.link(lids)
for f in lm.polygons:
    f.use_smooth = True
lm.materials.append(lid_mat)
lm.color_attributes.active_color = lm.color_attributes["Coat"]
lm.color_attributes.render_color_index = lm.color_attributes.find("Coat")

# ---------------- whiskers: fine tapered graceful curves ----------------
rng = np.random.default_rng(5)
wh_mat = mat("Whisker", (0.95, 0.93, 0.90), 0.35)
bm = bmesh.new()

def whisker(root, direction, length, r0, droop, sides=5, segs=10):
    direction = direction.normalized()
    side = direction.cross(Vector((0, 0, 1)))
    if side.length < 1e-6:
        side = direction.cross(Vector((1, 0, 0)))
    side.normalize()
    up = side.cross(direction).normalized()
    pts = []
    for i in range(segs + 1):
        t = i / segs
        pts.append(root + direction * (length * t) - up * (droop * length * t * t))
    rings = []
    for i, pt in enumerate(pts):
        t = i / segs
        r = r0 * (1 - 0.88 * t)
        tan = (pts[min(i + 1, segs)] - pts[max(i - 1, 0)]).normalized()
        s_ = tan.cross(up)
        if s_.length < 1e-6:
            s_ = side
        s_.normalize()
        u_ = s_.cross(tan).normalized()
        rings.append([bm.verts.new(pt + (s_ * math.cos(2 * math.pi * k / sides)
                                         + u_ * math.sin(2 * math.pi * k / sides)) * r)
                      for k in range(sides)])
    for i in range(segs):
        for k in range(sides):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % sides],
                          rings[i + 1][(k + 1) % sides], rings[i + 1][k]))
    tip = bm.verts.new(pts[-1] + (pts[-1] - pts[-2]).normalized() * 0.001)
    for k in range(sides):
        bm.faces.new((rings[-1][k], rings[-1][(k + 1) % sides], tip))

for sx in (-1, 1):
    # muzzle whiskers: lush sweeping British Longhair sweeps from the whisker pads
    for row in range(4):
        for k in range(3):
            o = Vector((sx * (0.010 + 0.0048 * k + rng.uniform(0, 0.002)), -0.6,
                        0.305 - 0.0030 * row + rng.uniform(-0.001, 0.001)))
            p, n = surface_point(o, (0, 1, 0))
            if p is None:
                continue
            d = Vector((sx * 1.0, -0.28 + 0.10 * k, 0.05 - 0.12 * row + rng.uniform(-0.04, 0.04)))
            whisker(p - n * 0.002, d, rng.uniform(0.068, 0.105) * (1 - 0.10 * row),
                    0.00038, rng.uniform(0.14, 0.26))
    # delicate brow whiskers above the eyes
    for k in range(4):
        o = Vector((sx * (0.025 + 0.0055 * k), -0.6, 0.356 + 0.002 * k))
        p, n = surface_point(o, (0, 1, 0))
        if p is None:
            continue
        whisker(p - n * 0.002, Vector((sx * 0.65, -0.55, 0.55)), rng.uniform(0.026, 0.040),
                0.00028, 0.18)
    # cheek whiskers
    for k in range(2):
        o = Vector((sx * 0.3, -0.235 + 0.006 * k, 0.315 + 0.006 * k))
        p, n = surface_point(o, (-sx, 0, 0))
        if p is None:
            continue
        whisker(p - n * 0.002, Vector((sx * 1.0, -0.1, 0.20)), rng.uniform(0.032, 0.044),
                0.00026, 0.12)

wm = bpy.data.meshes.new("Whiskers")
bm.to_mesh(wm); bm.free()
whiskers = bpy.data.objects.new("Whiskers", wm)
scene.collection.objects.link(whiskers)
for f in wm.polygons:
    f.use_smooth = True
wm.materials.append(wh_mat)
print("face parts ok; whisker verts", len(wm.vertices))

# ---------------- blink / sleep eyelids: seamless coat-matched furry caps with soft lash arc ----------------
for side in ("L", "R"):
    ob = bpy.data.objects.get(f"Lid_{side}")
    if ob:
        bpy.data.objects.remove(ob, do_unlink=True)
lid_skin = mat("LidSkin", (1, 1, 1), 0.96)
_lnt = lid_skin.node_tree
_lbsdf = next(n for n in _lnt.nodes if n.type == "BSDF_PRINCIPLED")
_lvcn = next((n for n in _lnt.nodes if n.type == "VERTEX_COLOR"), None) or _lnt.nodes.new("ShaderNodeVertexColor")
_lvcn.layer_name = "Coat"
_lnt.links.new(_lvcn.outputs["Color"], _lbsdf.inputs["Base Color"])
if "Specular IOR Level" in _lbsdf.inputs:
    _lbsdf.inputs["Specular IOR Level"].default_value = 0.0

LID_OPEN_DEG = -155.0
for side in ("L", "R"):
    eye = bpy.data.objects[f"Eye_{side}"]
    mw = eye.matrix_world.copy()
    c = mw.translation.copy()
    rot = mw.to_3x3().normalized()
    outward = 1.0 if (rot @ Vector((1, 0, 0))).x * (1 if side == "L" else -1) > 0 else -1.0
    bm = bmesh.new()
    cl_lid = bm.verts.layers.float_color.new("Coat")
    # sit flush over Lids with a gently flattened front dome so closed sleeping eyes blend seamlessly
    # into the soft furry face (no spherical button bulge!)
    R = MASK_R * 1.004
    na, nb = 28, 56
    rows = []
    for i in range(na + 1):
        alpha = math.radians(78) * i / na
        row = []
        for j in range(nb):
            beta = 2 * math.pi * j / nb
            p = Vector((math.sin(alpha) * math.cos(beta), -math.cos(alpha) * 0.90, math.sin(alpha) * math.sin(beta))) * R
            v = bm.verts.new(p)
            # sample exact surrounding face coat colour at the CLOSED world position
            pw = mw @ p
            col_c = coat_at(pw)
            # crisp yet soft peaceful sleeping lash curve ("︶") across the lower-mid eyelid
            xn = p.x / R
            zn = p.z / R
            arc_z = -0.18 + 0.17 * (xn * xn) + 0.05 * xn * outward
            d_arc = abs(zn - arc_z)
            in_span = smooth(0.86, 0.62, abs(xn)) * (1.0 if p.y < 0 else 0.0)
            lash = (1.0 - smooth(0.030, 0.088, d_arc)) * in_span
            rim_edge = smooth(na - 3.5, na - 0.5, i) * 0.50 if math.sin(beta) < 0.2 else 0.0
            dark = max(lash, rim_edge)
            # match surrounding fur brightness seamlessly
            shade = 0.98 - 0.05 * smooth(0.1, -0.4, zn)
            c_final = tuple(col_c[k] * shade * (1.0 - dark) + (0.045, 0.028, 0.022)[k] * dark for k in range(3))
            v[cl_lid] = (*c_final, 1.0)
            row.append(v)
        rows.append(row)
    for i in range(na):
        for j in range(nb):
            bm.faces.new((rows[i][j], rows[i][(j + 1) % nb], rows[i + 1][(j + 1) % nb], rows[i + 1][j]))
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0),
                     matrix=Matrix.Rotation(math.radians(LID_OPEN_DEG), 3, 'X'))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me_ = bpy.data.meshes.new(f"Lid_{side}")
    bm.to_mesh(me_); bm.free()
    ob = bpy.data.objects.new(f"Lid_{side}", me_)
    scene.collection.objects.link(ob)
    for f in me_.polygons:
        f.use_smooth = True
    me_.materials.append(lid_skin)
    me_.color_attributes.active_color = me_.color_attributes["Coat"]
    me_.color_attributes.render_color_index = me_.color_attributes.find("Coat")
    ob.matrix_world = Matrix.Translation(c) @ rot.to_4x4()
    ob["lid_axis"] = list(rot @ Vector((1, 0, 0)))
    ob["lid_open_deg"] = LID_OPEN_DEG

# ---------------- mouth line: delicate cute ":3" / "ω" cat smile ----------------
mouth_mat = mat("MouthLine", (0.52, 0.28, 0.29), 0.55)
bm = bmesh.new()

def tube(points, r0, r1, sides=6):
    rings = []
    n_ = len(points)
    for i, pt in enumerate(points):
        t = i / (n_ - 1)
        r = r0 + (r1 - r0) * t
        tan = (points[min(i + 1, n_ - 1)] - points[max(i - 1, 0)]).normalized()
        a = tan.cross(Vector((0, 1, 0)))
        if a.length < 1e-6:
            a = tan.cross(Vector((1, 0, 0)))
        a.normalize()
        b = tan.cross(a).normalized()
        rings.append([bm.verts.new(pt + (a * math.cos(2 * math.pi * k / sides)
                                         + b * math.sin(2 * math.pi * k / sides)) * r)
                      for k in range(sides)])
    for i in range(n_ - 1):
        for k in range(sides):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % sides],
                          rings[i + 1][(k + 1) % sides], rings[i + 1][k]))

def on_face(x, z, inset=-0.0024):
    p_, n_ = surface_point((x, -0.6, z), (0, 1, 0))
    return p_ - n_ * inset

nose_bottom = nose.matrix_world.translation.z - 0.0048
philtrum = [on_face(0, nose_bottom - 0.0056 * t, inset=-0.0018) for t in (0.0, 0.33, 0.66, 1.0)]
tube(philtrum, 0.00048, 0.00050)
MOUTH_Z = nose_bottom - 0.0056
for sx in (-1, 1):
    # soft natural closed cat lip line nestled subtly beneath the plush muzzle (not a hard cartoon wire)
    pts = [on_face(
        sx * 0.0120 * t,
        MOUTH_Z - 0.0024 * math.sin(math.pi * min(t, 0.88)) * (1.0 - 0.25 * t) + 0.0005 * (t ** 2.0),
        inset=-0.0016 * (1.0 - 0.75 * t)
    ) for t in [i / 10 for i in range(11)]]
    tube(pts, 0.00050, 0.00018)
mm = bpy.data.meshes.new("Mouth")
bm.to_mesh(mm); bm.free()
mouth = bpy.data.objects.new("Mouth", mm)
scene.collection.objects.link(mouth)
for f in mm.polygons:
    f.use_smooth = True
mm.materials.append(mouth_mat)

# ---------------- tongue: retracted behind the lips at rest, skinned to tongue_01/02 ----------------
tongue_mat = mat("Tongue", (0.84, 0.38, 0.42), 0.32)
TONGUE_LEN = 0.032
mouth_front = on_face(0, MOUTH_Z, inset=0.0)
TONGUE_TIP_REST = mouth_front + Vector((0, 0.0045, -0.0015))
TONGUE_ROOT = TONGUE_TIP_REST + Vector((0, TONGUE_LEN, 0.004))
bm = bmesh.new()
dl = bm.verts.layers.deform.new()
rows_, segs_ = 18, 14
ring_list = []
for i in range(rows_ + 1):
    t = i / rows_
    w = 0.0078 * (1 - 0.18 * t) * (1 - t ** 6) ** 0.5 + 0.0004
    th = 0.0022 * (1 - 0.4 * t) * (1 - t ** 6) ** 0.5 + 0.0003
    base = TONGUE_ROOT.lerp(TONGUE_TIP_REST, t)
    ring = []
    for k in range(segs_):
        a = 2 * math.pi * k / segs_
        x = w * math.cos(a)
        z = th * math.sin(a)
        if z > 0:
            z -= 0.0011 * math.exp(-(x / (w * 0.35)) ** 2) * (1 - t) ** 0.3
        v = bm.verts.new(base + Vector((x, 0, z)))
        g1 = 1.0 - smooth(0.25, 0.6, t)
        v[dl][0] = g1
        v[dl][1] = 1.0 - g1
        ring.append(v)
    ring_list.append(ring)
for i in range(rows_):
    for k in range(segs_):
        bm.faces.new((ring_list[i][k], ring_list[i][(k + 1) % segs_],
                      ring_list[i + 1][(k + 1) % segs_], ring_list[i + 1][k]))
bm.faces.new(ring_list[0][::-1])
tip_c = bm.verts.new(TONGUE_TIP_REST + Vector((0, -0.0003, 0)))
tip_c[dl][1] = 1.0
for k in range(segs_):
    bm.faces.new((ring_list[-1][k], ring_list[-1][(k + 1) % segs_], tip_c))
tm = bpy.data.meshes.new("Tongue")
bm.to_mesh(tm); bm.free()
tongue = bpy.data.objects.new("Tongue", tm)
scene.collection.objects.link(tongue)
tongue.vertex_groups.new(name="tongue_01")
tongue.vertex_groups.new(name="tongue_02")
for f in tm.polygons:
    f.use_smooth = True
tm.materials.append(tongue_mat)
tongue["root"] = list(TONGUE_ROOT)
tongue["tip"] = list(TONGUE_TIP_REST)

# ---------------- ear tufts: soft silky white wisps sweeping gently across the inner ear ----------------
tuft_mat = mat("EarTuft", (0.91, 0.88, 0.84), 0.72)
for side in ("L", "R"):
    ear = bpy.data.objects[f"Ear_{side}"]
    mw = ear.matrix_world
    rot3 = mw.to_3x3().normalized()
    bm = bmesh.new()
    # delicate curved wisps rooted along the inner-front ear base, sweeping SIDEWAYS across the
    # ear cavity (never poking straight up above the ear rim like spikes!)
    sx_sweep = -1.0 if side == "L" else 1.0
    for k in range(42):
        # concentrate along the inner margin & lower half of the ear cup
        u = rng.uniform(-0.85, 0.45) if side == "L" else rng.uniform(-0.45, 0.85)
        t = rng.uniform(0.05, 0.52)
        half = 0.032 * (1 - t ** 2.2) ** 0.56 * (1 - 0.36 * t)
        local = Vector((u * half, 0.015 * (1 - u * u) * (1 - t) ** 0.55 - 0.0055 * t * t - 0.0012, 0.066 * t))
        # sweep gently sideways & forward across the pink ear opening (stays below the ear tip)
        d_local = Vector((sx_sweep * 1.15 + rng.uniform(-0.22, 0.22),
                          -0.68 - rng.uniform(0, 0.25),
                          0.26 + rng.uniform(-0.14, 0.18)))
        whisker(mw @ local, rot3 @ d_local, rng.uniform(0.016, 0.027),
                rng.uniform(0.00055, 0.00090), rng.uniform(0.14, 0.28), sides=4, segs=6)
    em_ = bpy.data.meshes.new(f"EarTuft_{side}")
    bm.to_mesh(em_); bm.free()
    tob = bpy.data.objects.new(f"EarTuft_{side}", em_)
    scene.collection.objects.link(tob)
    for f in em_.polygons:
        f.use_smooth = True
    em_.materials.append(tuft_mat)
print("mouth, tongue, ear tufts ok")
