# Muffin - step 4b: nose leather, eyelid rims, whiskers (all ride on the head bone later).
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

# ---------------- nose leather: rounded inverted triangle with nostrils ----------------
p, n = surface_point((0, -0.5, 0.311), (0, 1, 0))
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=1.0)
for v in bm.verts:
    x, y, z = v.co
    w = 0.0118 * (0.55 + 0.45 * (z + 1) / 2)       # wider at top: inverted triangle
    v.co = Vector((x * w, y * 0.0052, z * 0.0082))
    # nostril dimples on the lower front
    for sx in (-1, 1):
        d = math.hypot(v.co.x - sx * 0.0036, v.co.z + 0.0012)
        if v.co.y < 0 and d < 0.0022:
            v.co.y += 0.0016 * (1 - d / 0.0022)
nm = bpy.data.meshes.new("Nose")
bm.to_mesh(nm); bm.free()
nose = bpy.data.objects.new("Nose", nm)
scene.collection.objects.link(nose)
for f in nm.polygons:
    f.use_smooth = True
nm.materials.append(mat("NoseLeather", (0.86, 0.40, 0.38), 0.45))   # salmon pink
# sit on the muzzle, tipped back to follow the face plane
nose.matrix_world = (Matrix.Translation(p + Vector((0, 0.0024, 0.001)))   # set into the muzzle
                     @ Matrix.Rotation(math.radians(-18), 4, 'X'))

# ---------------- eyelid mask: fur-coloured shell with an almond opening ----------------
# Muffin's eyes are almond shaped (outer corner a little higher, small tear-duct notch at the
# inner corner) with a thin dark rim, and the fur comes right up to that rim. A shell slightly
# larger than the eyeball, open only in that almond, gives exactly this; the blink lids slide
# underneath it.
EYE_R = bpy.data.objects["Eye_L"].dimensions.x / 2
MASK_R = EYE_R * 1.055
APER_A, APER_UP, APER_LO = 0.98, 0.55, 0.60       # half-width / upper / lower extents (x R)

body_bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
body_col = body.data.color_attributes["Coat"]

def coat_at(p):
    loc, _, fi, _ = body_bvh.find_nearest(p)
    vs = body.data.polygons[fi].vertices
    c = [sum(body_col.data[v].color[k] for v in vs) / len(vs) for k in range(3)]
    return c

def aperture(xn, outward):
    """Upper/lower boundary (in units of R) of the almond at normalised x in [-1, 1]."""
    t = max(0.0, 1 - xn * xn)
    tilt = 0.12 * xn * outward
    up = APER_UP * t ** 0.62 + tilt
    lo = -APER_LO * t ** 0.75 + tilt
    lo -= 0.16 * math.exp(-((xn + outward) / 0.28) ** 2)      # tear-duct notch, inner corner
    return up, lo

lid_mat = mat("Eyelid", (1, 1, 1), 0.7)
nt = lid_mat.node_tree
bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
vcn = next((n for n in nt.nodes if n.type == "VERTEX_COLOR"), None) or nt.nodes.new("ShaderNodeVertexColor")
vcn.layer_name = "Coat"
nt.links.new(vcn.outputs["Color"], bsdf.inputs["Base Color"])

bm = bmesh.new()
cl = bm.verts.layers.float_color.new("Coat")
RIM_DARK = (0.10, 0.06, 0.045)
for side in ("L", "R"):
    eye = bpy.data.objects[f"Eye_{side}"]
    mw = eye.matrix_world.copy()
    rot = mw.to_3x3().normalized()
    outward = 1.0 if (rot @ Vector((1, 0, 0))).x * (1 if side == "L" else -1) > 0 else -1.0
    NPHI, NROW = 72, 9
    rows = []
    for j in range(NROW):
        rho = j / (NROW - 1)                       # 0 at the almond edge -> 1 far around the ball
        row = []
        for i in range(NPHI):
            phi = 2 * math.pi * i / NPHI
            dx, dz = math.cos(phi), math.sin(phi)
            # boundary of the almond along this direction (bisection in the projected plane)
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
            # edge point on the sphere's front, then sweep back over the ball to ~110 deg
            r2 = min(bx * bx + bz * bz, 0.98)
            edge = Vector((bx, -math.sqrt(1 - r2), bz))
            back = Vector((dx * math.sin(math.radians(110)), -math.cos(math.radians(110)), dz * math.sin(math.radians(110))))
            dirv = edge.lerp(back, rho ** 0.8).normalized()
            p_local = dirv * MASK_R
            if j == 0:
                p_local = dirv * (MASK_R * 0.985)      # rim tucks in toward the eyeball
            pw = mw @ p_local
            v = bm.verts.new(pw)
            inner = max(0.0, -dx * outward)              # 1 toward the nose
            if j <= 1:
                # dark lid margin; pink third eyelid showing at the inner corner
                pink = inner ** 6 if j == 0 else 0.0
                v[cl] = tuple(RIM_DARK[k] * (1 - pink) + (0.55, 0.36, 0.36)[k] * pink for k in range(3)) + (1.0,)
            else:
                c = coat_at(pw)
                c = [x * 0.7 for x in c]                # bare lid skin sits in shadow under the fur
                if j in (3, 4) and dz > 0.25:
                    c = [x * 0.62 for x in c]           # upper lid fold ("double eyelid") crease
                v[cl] = (*c, 1.0)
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

# ---------------- whiskers: tapered curved tubes ----------------
rng = np.random.default_rng(5)
wh_mat = mat("Whisker", (0.92, 0.90, 0.86), 0.35)
bm = bmesh.new()

def whisker(root, direction, length, r0, droop, sides=5, segs=10):
    direction = direction.normalized()
    side = direction.cross(Vector((0, 0, 1))).normalized()
    up = side.cross(direction).normalized()
    pts = []
    for i in range(segs + 1):
        t = i / segs
        pts.append(root + direction * (length * t) - up * (droop * length * t * t))
    rings = []
    for i, pt in enumerate(pts):
        t = i / segs
        r = r0 * (1 - 0.9 * t)
        tan = (pts[min(i + 1, segs)] - pts[max(i - 1, 0)]).normalized()
        s_ = tan.cross(up).normalized()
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
    # muzzle whiskers: 4 rows on the whisker pad
    for row in range(4):
        for k in range(3):
            o = Vector((sx * (0.010 + 0.0045 * k + rng.uniform(0, 0.002)), -0.6,
                        0.303 - 0.0035 * row + rng.uniform(-0.001, 0.001)))
            p, n = surface_point(o, (0, 1, 0))
            if p is None:
                continue
            d = Vector((sx * 1.0, -0.35 + 0.1 * k, 0.12 - 0.12 * row + rng.uniform(-0.05, 0.05)))
            whisker(p - n * 0.002, d, rng.uniform(0.055, 0.085) * (1 - 0.12 * row),
                    0.00045, rng.uniform(0.08, 0.18))
    # brow whiskers above the eyes
    for k in range(3):
        o = Vector((sx * (0.021 + 0.006 * k), -0.6, 0.362 + 0.002 * k))
        p, n = surface_point(o, (0, 1, 0))
        if p is None:
            continue
        whisker(p - n * 0.002, Vector((sx * 0.7, -0.6, 0.45)), rng.uniform(0.022, 0.032),
                0.00032, 0.15)
    # cheek whiskers
    for k in range(2):
        o = Vector((sx * 0.3, -0.24 + 0.006 * k, 0.315 + 0.006 * k))
        p, n = surface_point(o, (-sx, 0, 0))
        if p is None:
            continue
        whisker(p - n * 0.002, Vector((sx * 1.0, -0.1, 0.25)), rng.uniform(0.03, 0.04),
                0.0003, 0.1)

wm = bpy.data.meshes.new("Whiskers")
bm.to_mesh(wm); bm.free()
whiskers = bpy.data.objects.new("Whiskers", wm)
scene.collection.objects.link(whiskers)
for f in wm.polygons:
    f.use_smooth = True
wm.materials.append(wh_mat)
print("face parts ok; whisker verts", len(wm.vertices))

# ---------------- eyelids: spherical caps, modelled OPEN; bone lid.X rotates them closed ----------------
for side in ("L", "R"):
    ob = bpy.data.objects.get(f"Lid_{side}")
    if ob:
        bpy.data.objects.remove(ob, do_unlink=True)
lid_skin = mat("LidSkin", (0.16, 0.10, 0.07), 0.95)   # reads as the upper lid's shadow on the eye
LID_OPEN_DEG = -140.0   # tucked behind the eyelid mask when open
for side in ("L", "R"):
    eye = bpy.data.objects[f"Eye_{side}"]
    c = eye.matrix_world.translation.copy()
    rot = eye.matrix_world.to_3x3().normalized()
    bm = bmesh.new()
    R = EYE_R * 1.03
    na, nb = 24, 48
    rows = []
    for i in range(na + 1):
        alpha = math.radians(82) * i / na
        row = []
        for j in range(nb):
            beta = 2 * math.pi * j / nb
            # cap centred on local -Y (the gaze)
            # slightly flattened along the gaze (still clear of the eyeball at 1.04 R)
            p = Vector((math.sin(alpha) * math.cos(beta), -math.cos(alpha) * 0.97, math.sin(alpha) * math.sin(beta))) * R
            row.append(bm.verts.new(p))
        rows.append(row)
    for i in range(na):
        for j in range(nb):
            f = bm.faces.new((rows[i][j], rows[i][(j + 1) % nb], rows[i + 1][(j + 1) % nb], rows[i + 1][j]))
            a_mid = math.radians(82) * (i + 0.5) / na
            b_mid = 2 * math.pi * (j + 0.5) / nb
            # closed-eye seam: a downward-curving arc across the lower lid, plus the lid edge
            seam = abs(a_mid - math.radians(28)) < math.radians(3.6) and math.sin(b_mid) < -0.3
            f.material_index = 1 if (seam or i >= na - 2) else 0
    # open: swing the cap up and back into the socket
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0),
                     matrix=Matrix.Rotation(math.radians(LID_OPEN_DEG), 3, 'X'))
    me_ = bpy.data.meshes.new(f"Lid_{side}")
    bm.to_mesh(me_); bm.free()
    ob = bpy.data.objects.new(f"Lid_{side}", me_)
    scene.collection.objects.link(ob)
    for f in me_.polygons:
        f.use_smooth = True
    me_.materials.append(lid_skin)
    me_.materials.append(lid_mat)
    ob.matrix_world = Matrix.Translation(c) @ rot.to_4x4()
    ob["lid_axis"] = list(rot @ Vector((1, 0, 0)))
    ob["lid_open_deg"] = LID_OPEN_DEG

# ---------------- mouth line: philtrum + the two lip curves (the cat "人" mouth) ----------------
mouth_mat = mat("MouthLine", (0.26, 0.13, 0.12), 0.6)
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

def on_face(x, z, inset=0.0004):
    p_, n_ = surface_point((x, -0.6, z), (0, 1, 0))
    return p_ - n_ * inset

nose_bottom = nose.matrix_world.translation.z - 0.0055
philtrum = [on_face(0, nose_bottom - 0.0075 * t) for t in (0.0, 0.33, 0.66, 1.0)]
tube(philtrum, 0.00055, 0.0006)
MOUTH_Z = nose_bottom - 0.0075
for sx in (-1, 1):
    pts = [on_face(sx * 0.0115 * t, MOUTH_Z - 0.0042 * math.sin(math.pi * min(t, 0.85) / 0.85 * 0.5) * (1.0 - 0.3 * t))
           for t in [i / 8 for i in range(9)]]
    tube(pts, 0.0006, 0.0003)
mm = bpy.data.meshes.new("Mouth")
bm.to_mesh(mm); bm.free()
mouth = bpy.data.objects.new("Mouth", mm)
scene.collection.objects.link(mouth)
for f in mm.polygons:
    f.use_smooth = True
mm.materials.append(mouth_mat)

# ---------------- tongue: retracted behind the lips at rest, skinned to tongue_01/02 ----------------
tongue_mat = mat("Tongue", (0.80, 0.33, 0.37), 0.32)
TONGUE_LEN = 0.032
mouth_front = on_face(0, MOUTH_Z, inset=0.0)
TONGUE_TIP_REST = mouth_front + Vector((0, 0.0045, -0.0015))       # just inside the lips
TONGUE_ROOT = TONGUE_TIP_REST + Vector((0, TONGUE_LEN, 0.004))
bm = bmesh.new()
dl = bm.verts.layers.deform.new()
rows_, segs_ = 18, 14
ring_list = []
for i in range(rows_ + 1):
    t = i / rows_                                     # 0 root -> 1 tip
    w = 0.0078 * (1 - 0.18 * t) * (1 - t ** 6) ** 0.5 + 0.0004
    th = 0.0022 * (1 - 0.4 * t) * (1 - t ** 6) ** 0.5 + 0.0003
    base = TONGUE_ROOT.lerp(TONGUE_TIP_REST, t)
    ring = []
    for k in range(segs_):
        a = 2 * math.pi * k / segs_
        x = w * math.cos(a)
        z = th * math.sin(a)
        if z > 0:                                     # medial groove on the upper surface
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

# ---------------- ear tufts: white wisps from inside the ear ----------------
tuft_mat = mat("EarTuft", (0.90, 0.87, 0.82), 0.5)
for side in ("L", "R"):
    ear = bpy.data.objects[f"Ear_{side}"]
    mw = ear.matrix_world
    rot3 = mw.to_3x3().normalized()
    bm = bmesh.new()
    for k in range(22):
        u = rng.uniform(-0.65, 0.65)
        t = rng.uniform(0.04, 0.42)
        # point on the cupped inner surface (matches ear_mesh in 02_mesh.py)
        half = 0.025 * (1 - t ** 2.0) ** 0.55 * (1 - 0.55 * t)
        local = Vector((u * half, 0.011 * (1 - u * u) * (1 - t) ** 0.6 - 0.006 * t * t - 0.0005, 0.056 * t))
        d_local = Vector((u * 0.5 + rng.uniform(-0.2, 0.2), -0.55 - rng.uniform(0, 0.3), 1.0))
        whisker(mw @ local, rot3 @ d_local, rng.uniform(0.018, 0.034), 0.00032,
                rng.uniform(0.15, 0.35), sides=4, segs=6)
    em_ = bpy.data.meshes.new(f"EarTuft_{side}")
    bm.to_mesh(em_); bm.free()
    tob = bpy.data.objects.new(f"EarTuft_{side}", em_)
    scene.collection.objects.link(tob)
    em_.materials.append(tuft_mat)
print("mouth, tongue, ear tufts ok")
