# Muffin - step 4: eyeballs with a painted copper iris + glossy cornea.
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector, Matrix

scene = bpy.context.scene
ROOT = "/Users/xmoe/Documents/muffin"
TEX = os.path.join(ROOT, "blender", "textures")
os.makedirs(TEX, exist_ok=True)

EYE_R = 0.0150
EYES = {"L": Vector((0.026, -0.2555, 0.3455)), "R": Vector((-0.026, -0.2555, 0.3455))}

# ---------- iris texture (front-projected, centre = gaze axis) ----------
def make_iris(path, size=1024, seed=7):
    """Cat iris after the reference close-ups: amber-gold, dense fine radial fibres, darker
    crypts and gold flecks, a dark limbal ring, light pooling in the lower half. No pupil:
    the pupil is a separate disc the app can squeeze into a slit or open wide."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size]
    u = (xx + 0.5) / size * 2 - 1
    v = (yy + 0.5) / size * 2 - 1                     # Blender image rows go bottom -> top
    r = np.sqrt(u * u + v * v)
    a = np.arctan2(v, u)
    IRIS = 1.0
    fib = np.zeros_like(r)
    for _ in range(700):                              # fine wavy radial fibres
        a0 = rng.uniform(-np.pi, np.pi)
        wob = rng.uniform(0.01, 0.05) * np.sin(r * rng.uniform(8, 20) + rng.uniform(0, 6))
        da = np.angle(np.exp(1j * (a - a0 - wob)))
        width = rng.uniform(0.003, 0.010)
        r0 = rng.uniform(0.05, 0.5)
        fib += rng.uniform(-1, 1) * np.exp(-(da / width) ** 2) * (r > r0) * (r < rng.uniform(0.75, 0.98))
    fib = np.clip(0.5 + 0.22 * fib, 0, 1)
    crypts = np.zeros_like(r)                         # small dark pits
    for _ in range(90):
        cu, cv = rng.uniform(-0.8, 0.8, 2)
        if cu * cu + cv * cv > 0.75:
            continue
        crypts += np.exp(-(((u - cu) ** 2 + (v - cv) ** 2) / rng.uniform(0.0004, 0.002)))
    flecks = np.zeros_like(r)                         # bright gold flecks near the collarette
    for _ in range(140):
        aa, rr = rng.uniform(-np.pi, np.pi), rng.uniform(0.25, 0.6)
        flecks += np.exp(-(((u - rr * np.cos(aa)) ** 2 + (v - rr * np.sin(aa)) ** 2) / rng.uniform(0.0002, 0.0008)))
    t = np.clip(r / IRIS, 0, 1)
    inner = np.array((0.95, 0.70, 0.26))              # bright gold around the pupil
    mid = np.array((0.82, 0.50, 0.15))                # amber
    outer = np.array((0.50, 0.25, 0.06))              # copper-brown toward the rim
    base = np.where((t < 0.5)[..., None],
                    inner * (1 - t[..., None] / 0.5) + mid * (t[..., None] / 0.5),
                    mid * (1 - (t[..., None] - 0.5) / 0.5) + outer * ((t[..., None] - 0.5) / 0.5))
    base = base * (0.72 + 0.45 * fib[..., None])
    base = base * (1 - 0.22 * np.clip(crypts, 0, 1)[..., None]) + np.array((1.0, 0.85, 0.45)) * 0.12 * np.clip(flecks, 0, 1)[..., None]
    limbus = np.clip((r - 0.80) / 0.17, 0, 1)
    base *= (1 - 0.88 * limbus[..., None] ** 1.2)    # dark limbal ring
    light = np.clip(0.80 - 0.32 * v, 0.55, 1.15)      # light pools low in the eye, lid shades the top
    base *= light[..., None]
    sclera = np.array((0.07, 0.045, 0.03))   # hidden under the lids; in shadow
    out = np.clip((r - IRIS) / 0.02, 0, 1)
    base = base * (1 - out[..., None]) + sclera * out[..., None]
    img = bpy.data.images.get("iris") or bpy.data.images.new("iris", size, size, alpha=False)
    img.scale(size, size)
    rgba = np.concatenate([np.clip(base, 0, 1), np.ones((size, size, 1))], axis=2)
    img.pixels.foreach_set(rgba.astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    return img

iris_img = make_iris(os.path.join(TEX, "iris.png"))

def get_mat(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    return m

eye_mat = get_mat("Eye")
nt = eye_mat.node_tree
bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
tex = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None) or nt.nodes.new("ShaderNodeTexImage")
tex.image = iris_img
tex.extension = 'EXTEND'
nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.6
if "Specular IOR Level" in bsdf.inputs:
    bsdf.inputs["Specular IOR Level"].default_value = 0.0   # the cornea carries the gloss; keeps the pupil black

pupil_mat = get_mat("Pupil")
_b = next(n for n in pupil_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
_b.inputs["Base Color"].default_value = (0.004, 0.003, 0.003, 1)
_b.inputs["Roughness"].default_value = 0.35

cornea_mat = get_mat("Cornea")
nt = cornea_mat.node_tree
bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
bsdf.inputs["Base Color"].default_value = (1, 1, 1, 1)
bsdf.inputs["Roughness"].default_value = 0.02
bsdf.inputs["Alpha"].default_value = 0.04
for attr, val in (("blend_method", 'BLEND'), ("surface_render_method", 'BLENDED')):
    try:
        setattr(cornea_mat, attr, val)
    except (AttributeError, TypeError):
        pass

def sphere(name, r, segs=48, rings=32):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob

for side, c in EYES.items():
    for nm in (f"Eye_{side}", f"Cornea_{side}"):
        old = bpy.data.objects.get(nm)
        if old:
            bpy.data.objects.remove(old, do_unlink=True)
    sx = 1 if side == "L" else -1
    # gaze: forward (-Y), slightly outward and a touch up
    gaze = Vector((sx * 0.07, -1, 0.03)).normalized()
    rot = gaze.to_track_quat('-Y', 'Z').to_matrix().to_4x4()

    eye = sphere(f"Eye_{side}", EYE_R)
    # planar UV projection along local -Y (gaze) for the iris image
    me = eye.data
    uv = me.uv_layers.new(name="UVMap")
    for loop in me.loops:
        p = me.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = (p.x / EYE_R * 0.5 + 0.5, p.z / EYE_R * 0.5 + 0.5)
    # recess the iris: real eyes have a clear anterior chamber between the cornea and a nearly
    # flat iris, which gives the parallax depth that makes an eye look alive
    iris_r = EYE_R * 0.97
    for v in me.vertices:
        rr = (v.co.x ** 2 + v.co.z ** 2) ** 0.5
        if v.co.y < 0 and rr < iris_r:
            v.co.y += EYE_R * 0.24 * (1 - (rr / iris_r) ** 2)
    me.materials.append(eye_mat)
    eye.matrix_world = Matrix.Translation(c) @ rot

    # pupil: a black disc lying just in front of the recessed iris. Round at rest; the app
    # squeezes its local X into a vertical slit in bright light and opens it wide at night.
    for nm in (f"Pupil_{side}",):
        old = bpy.data.objects.get(nm)
        if old:
            bpy.data.objects.remove(old, do_unlink=True)
    pb = bmesh.new()
    PR = EYE_R * 0.50
    centre = pb.verts.new((0, 0, 0))
    ring_prev = None
    rings = []
    for ri in range(1, 7):
        rr = PR * ri / 6
        ring = []
        for k in range(48):
            ang = 2 * math.pi * k / 48
            x, z = rr * math.cos(ang), rr * math.sin(ang)
            y = -((EYE_R ** 2 - rr ** 2) ** 0.5) + EYE_R * 0.24 * (1 - (rr / iris_r) ** 2) - 0.0004
            ring.append(pb.verts.new((x, y, z)))
        rings.append(ring)
    centre.co.y = -EYE_R + EYE_R * 0.24 - 0.0004
    for k in range(48):
        pb.faces.new((centre, rings[0][(k + 1) % 48], rings[0][k]))
    for ri in range(5):
        for k in range(48):
            pb.faces.new((rings[ri][k], rings[ri][(k + 1) % 48], rings[ri + 1][(k + 1) % 48], rings[ri + 1][k]))
    pm = bpy.data.meshes.new(f"Pupil_{side}")
    pb.to_mesh(pm); pb.free()
    pupil = bpy.data.objects.new(f"Pupil_{side}", pm)
    scene.collection.objects.link(pupil)
    for f in pm.polygons:
        f.use_smooth = True
    pm.materials.append(pupil_mat)
    pupil.matrix_world = Matrix.Translation(c) @ rot

    # cornea: slightly larger, bulged forward
    cor = sphere(f"Cornea_{side}", EYE_R * 1.04)
    for v in cor.data.vertices:
        if v.co.y < 0:
            f = (-v.co.y / (EYE_R * 1.04)) ** 2
            v.co.y -= f * EYE_R * 0.10
    # keep only the central cap: a real cornea's rim is tucked under the lids; a full sphere
    # showed its grazing-angle reflection as a white outline around the eye opening
    cbm = bmesh.new()
    cbm.from_mesh(cor.data)
    cos_lim = math.cos(math.radians(52))
    gone = [v for v in cbm.verts if (-v.co.y / max(v.co.length, 1e-9)) < cos_lim]
    bmesh.ops.delete(cbm, geom=gone, context='VERTS')
    cbm.to_mesh(cor.data)
    cbm.free()
    cor.data.materials.append(cornea_mat)
    cor.matrix_world = Matrix.Translation(c) @ rot

print("eyes ok")
