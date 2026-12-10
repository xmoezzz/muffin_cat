# Muffin - step 4: eyeballs with a rich honey-amber iris, velvety black pupil + glossy cornea.
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector, Matrix

scene = bpy.context.scene
ROOT = os.environ.get("MUFFIN_ROOT") or (os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) if "__file__" in globals() else os.getcwd())
TEX = os.path.join(ROOT, "blender", "textures")
os.makedirs(TEX, exist_ok=True)

# True-feline eye spacing (~2.0x eye diameter) nestled flush inside the orbital frame
EYE_R = 0.0156
EYES = {"L": Vector((0.0310, -0.2525, 0.3385)), "R": Vector((-0.0310, -0.2525, 0.3385))}

# ---------- iris texture (vectorized, fast, deep honey-amber-copper matching pics/) ----------
def make_iris(path, size=1024, seed=7):
    """Warm honey-amber cat iris with crisp dark limbal ring, fine radial fibres, and
    soft caustic glow in the lower hemisphere. Pupil is a separate dynamic disc."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = (xx + 0.5) / size * 2.0 - 1.0
    v = (yy + 0.5) / size * 2.0 - 1.0
    r = np.sqrt(u * u + v * v)
    a = np.arctan2(v, u)

    # Vectorized radial fibres via angular harmonics with radial wobble (~50x faster than loop)
    fib = np.zeros_like(r)
    for freq in (19, 31, 47, 73, 107, 151, 211):
        ph = rng.uniform(0, 2 * np.pi)
        wob = rng.uniform(0.06, 0.18) * np.sin(r * rng.uniform(7, 18) + rng.uniform(0, 6))
        amp = 1.0 / (freq ** 0.42)
        fib += amp * np.sin(freq * (a + wob) + ph)
    fib = np.clip(0.5 + 0.36 * fib, 0.0, 1.0)

    # Subtle mottled depth / crypts & warm golden collarette ring
    mottle = (
        np.sin(u * 13.0 + np.cos(v * 11.0)) * np.cos(v * 15.0 - np.sin(u * 9.0)) * 0.5
        + np.sin(u * 29.0 + v * 23.0) * 0.25
    )
    collarette = np.exp(-((r - 0.54) / 0.14) ** 2)

    t = np.clip(r, 0.0, 1.0)[..., None]
    inner = np.array((0.98, 0.72, 0.22), dtype=np.float32)   # luminous bright golden-honey near pupil
    mid   = np.array((0.84, 0.50, 0.11), dtype=np.float32)   # glowing warm honey-amber
    outer = np.array((0.40, 0.18, 0.035), dtype=np.float32)  # rich amber-copper rim
    base = np.where(
        t < 0.52,
        inner * (1.0 - t / 0.52) + mid * (t / 0.52),
        mid * (1.0 - (t - 0.52) / 0.48) + outer * ((t - 0.52) / 0.48),
    )
    base = base * (0.76 + 0.40 * fib[..., None]) * (0.94 + 0.10 * mottle[..., None])
    base = base + np.array((0.18, 0.11, 0.03), dtype=np.float32) * (collarette * fib)[..., None]

    # Strong, crisp dark limbal ring framing the outer iris (key to expressive cat eyes)
    limbus = np.clip((r - 0.77) / 0.17, 0.0, 1.0)
    base *= (1.0 - 0.92 * (limbus[..., None] ** 1.15))

    # Gentle natural shading: upper lid casts soft shadow, lower iris catches translucent light
    light = np.clip(0.88 - 0.28 * v, 0.56, 1.16)
    base *= light[..., None]

    sclera = np.array((0.04, 0.025, 0.018), dtype=np.float32)
    out = np.clip((r - 0.98) / 0.02, 0.0, 1.0)
    base = base * (1.0 - out[..., None]) + sclera * out[..., None]

    img = bpy.data.images.get("iris") or bpy.data.images.new("iris", size, size, alpha=False)
    img.scale(size, size)
    rgba = np.concatenate([np.clip(base, 0, 1), np.ones((size, size, 1), dtype=np.float32)], axis=2)
    img.pixels.foreach_set(rgba.ravel())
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
bsdf.inputs["Roughness"].default_value = 0.85
if "Specular IOR Level" in bsdf.inputs:
    bsdf.inputs["Specular IOR Level"].default_value = 0.0

pupil_mat = get_mat("Pupil")
_b = next(n for n in pupil_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
_b.inputs["Base Color"].default_value = (0.001, 0.001, 0.001, 1)
_b.inputs["Roughness"].default_value = 1.0
if "Specular IOR Level" in _b.inputs:
    _b.inputs["Specular IOR Level"].default_value = 0.0

cornea_mat = get_mat("Cornea")
nt = cornea_mat.node_tree
bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1)
bsdf.inputs["Roughness"].default_value = 0.015
bsdf.inputs["Alpha"].default_value = 0.012
if "Specular IOR Level" in bsdf.inputs:
    bsdf.inputs["Specular IOR Level"].default_value = 0.85
if "Coat Weight" in bsdf.inputs:
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.01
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
    for nm in (f"Eye_{side}", f"Cornea_{side}", f"Pupil_{side}"):
        old = bpy.data.objects.get(nm)
        if old:
            bpy.data.objects.remove(old, do_unlink=True)
    sx = 1 if side == "L" else -1
    # gaze: focused, warm forward gaze so front-facing eye contact feels alive and sweet
    gaze = Vector((sx * 0.025, -1.0, 0.005)).normalized()
    rot = gaze.to_track_quat('-Y', 'Z').to_matrix().to_4x4()

    eye = sphere(f"Eye_{side}", EYE_R)
    me = eye.data
    uv = me.uv_layers.new(name="UVMap")
    for loop in me.loops:
        p = me.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = (p.x / EYE_R * 0.5 + 0.5, p.z / EYE_R * 0.5 + 0.5)
    # recess the iris behind the clear anterior chamber
    iris_r = EYE_R * 0.97
    for v in me.vertices:
        rr = (v.co.x ** 2 + v.co.z ** 2) ** 0.5
        if v.co.y < 0 and rr < iris_r:
            v.co.y += EYE_R * 0.24 * (1 - (rr / iris_r) ** 2)
    me.materials.append(eye_mat)
    eye.matrix_world = Matrix.Translation(c) @ rot

    # pupil disc: large expressive indoor-cat round pupil matching HD photo 7bf6a16c (~62% iris)
    pb = bmesh.new()
    PR = EYE_R * 0.61
    centre = pb.verts.new((0, 0, 0))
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

    # glossy cornea cap tucked under the lids
    cor = sphere(f"Cornea_{side}", EYE_R * 1.035)
    for v in cor.data.vertices:
        if v.co.y < 0:
            f = (-v.co.y / (EYE_R * 1.035)) ** 2
            v.co.y -= f * EYE_R * 0.09
    cbm = bmesh.new()
    cbm.from_mesh(cor.data)
    cos_lim = math.cos(math.radians(55))
    gone = [v for v in cbm.verts if (-v.co.y / max(v.co.length, 1e-9)) < cos_lim]
    bmesh.ops.delete(cbm, geom=gone, context='VERTS')
    cbm.to_mesh(cor.data)
    cbm.free()
    cor.data.materials.append(cornea_mat)
    cor.matrix_world = Matrix.Translation(c) @ rot

print("eyes ok")
