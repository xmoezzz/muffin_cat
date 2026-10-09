# Muffin - step 1: base body volume from metaballs -> remeshed skin mesh.
# Convention: metres, cat faces -Y, Z up, standing rest pose.
import bpy, bmesh, math
from mathutils import Vector

def clear_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.metaballs, bpy.data.materials,
                 bpy.data.armatures, bpy.data.curves, bpy.data.actions):
        for d in list(coll):
            if d.users == 0:
                coll.remove(d)

clear_scene()

mb = bpy.data.metaballs.new("MuffinMeta")
mb.resolution = 0.004
mb.render_resolution = 0.004
mb.threshold = 0.15
meta = bpy.data.objects.new("MuffinMeta", mb)
bpy.context.scene.collection.objects.link(meta)

def el(co, r, s=(1, 1, 1), stiff=2.0, neg=False, kind='ELLIPSOID'):
    e = mb.elements.new(type=kind)
    e.co = co
    e.radius = r
    e.size_x, e.size_y, e.size_z = s
    e.stiffness = stiff
    e.use_negative = neg
    return e

# --- torso: cobby, deep chest, round rump; a dense chain avoids metaball "rings" ---
_keys = [  # y, z, radius, sx, sz
    (-0.10, 0.200, 0.140, 0.84, 0.90),
    (0.02, 0.185, 0.145, 0.86, 0.82),
    (0.13, 0.190, 0.135, 0.85, 0.82),
]
def _lerp_key(y):
    for a, b in zip(_keys, _keys[1:]):
        if a[0] <= y <= b[0]:
            t = (y - a[0]) / (b[0] - a[0])
            return [a[k] + (b[k] - a[k]) * t for k in range(5)]
    return list(_keys[0] if y < _keys[0][0] else _keys[-1])
for i in range(12):
    y = -0.10 + 0.23 * i / 11
    _, z, r, sx_, sz_ = _lerp_key(y)
    el((0, y, z), r * 0.8, (sx_, 0.75, sz_))
el((0, -0.11, 0.15), 0.09, (0.95, 0.8, 0.85))       # brisket
el((0, -0.15, 0.265), 0.095, (0.9, 0.85, 0.95)) # neck

# --- head: very round, broad skull, full cheeks (proportions measured from ref photos:
#     eye spacing ~0.28 x furred head width, nose ~0.6 x eye spacing below the eye line) ---
H = Vector((0, -0.205, 0.335))
el(H, 0.105, (1.0, 0.88, 0.86))                                       # cranium
for sx in (-1, 1):
    el(H + Vector((sx * 0.044, -0.028, -0.026)), 0.052, (1, 0.9, 0.9))  # full jowls / cheeks
el(H + Vector((0, -0.059, -0.038)), 0.032, (1.2, 0.72, 0.75))         # short broad muzzle
for sx in (-1, 1):
    el(H + Vector((sx * 0.0150, -0.068, -0.041)), 0.021, (1, 0.8, 0.85))  # whisker pads (puffy)
el(H + Vector((0, -0.051, -0.06)), 0.016, (1.1, 0.9, 0.7))            # chin
el(H + Vector((0, -0.015, -0.056)), 0.05, (1.15, 1.1, 0.6))           # lower jaw / throat
el(H + Vector((0, -0.067, -0.023)), 0.016, (1.05, 0.8, 0.85))         # nose pad: the most forward point
# skull landmarks real cat models are built from (brow ridge, cheekbones, nasal stop,
# puffy whisker pads with a philtrum groove between them)
for sx in (-1, 1):
    el(H + Vector((sx * 0.029, -0.055, 0.031)), 0.011, (1.4, 0.7, 0.5))     # subtle brow ridge over the eye
    el(H + Vector((sx * 0.046, -0.050, -0.006)), 0.017, (1.2, 0.8, 0.7))    # cheekbone (zygomatic)
el(H + Vector((0, -0.066, 0.008)), 0.013, (0.9, 0.8, 1.3))                 # nasal bridge between the eyes
el(H + Vector((0, -0.079, -0.041)), 0.006, (0.45, 1.0, 1.8), neg=True, stiff=1.5)  # philtrum groove
# eye sockets (negative): big round eyes, set closer than a generic cat
for sx in (-1, 1):
    el(H + Vector((sx * 0.026, -0.07, 0.012)), 0.026, neg=True, stiff=3.0)

def paw(cx, cy, r, length):
    """Round cat paw: pad mass + four toe beans along the front edge, grooves between them."""
    el((cx, cy + 0.004, 0.017), r * 0.92, (0.95, length * 0.9, 0.55))
    toes = ((-0.0185, 0.006), (-0.0064, 0.0), (0.0064, 0.0), (0.0185, 0.006))
    for dx, dy in toes:
        el((cx + dx, cy - r * 0.78 + dy, 0.0135), 0.0175, (1.0, 1.1, 0.9), stiff=3.2)
    for gx in (-0.0125, 0.0, 0.0125):
        el((cx + gx, cy - r * 1.02, 0.02), 0.009, (0.45, 1.6, 1.4), stiff=1.6, neg=True)

# --- front legs: short, thick, round white paws with visible toes ---
for sx in (-1, 1):
    x = sx * 0.05
    el((x, -0.085, 0.15), 0.075, (0.8, 0.9, 1.0))     # shoulder/upper arm
    el((x, -0.095, 0.09), 0.058, (0.85, 0.85, 1.1))   # forearm
    el((x, -0.10, 0.048), 0.048, (0.85, 0.85, 1.0))   # wrist
    paw(x, -0.112, 0.046, 1.05)

# --- hind legs: big thighs, hock, paw ---
for sx in (-1, 1):
    x = sx * 0.06
    el((x, 0.11, 0.15), 0.10, (0.75, 0.95, 1.0))    # thigh
    el((x, 0.145, 0.085), 0.058, (0.8, 0.9, 1.0))   # shin
    el((x, 0.135, 0.045), 0.048, (0.85, 0.85, 1.0)) # hock
    paw(x, 0.112, 0.047, 1.15)

# --- tail: thick base tapering, gentle droop ---
n = 24
for i in range(n):
    t = i / (n - 1)
    y = 0.21 + t * 0.27
    z = 0.21 - 0.05 * t + 0.03 * math.sin(t * math.pi)
    el((0, y, z), (0.055 - 0.025 * t) * 0.8, stiff=2.0)

bpy.context.view_layer.update()
print("metaball elements:", len(mb.elements))
