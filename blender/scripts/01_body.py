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
mb.resolution = 0.0036
mb.render_resolution = 0.0036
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

def chain(keys, n_steps, stiff=2.0):
    """Interpolate a smooth chain of metaballs along (x, y, z, r, sx, sy, sz) keyframes."""
    def sample(u):
        pos = u * (len(keys) - 1)
        i = min(int(pos), len(keys) - 2)
        t = pos - i
        a, b = keys[i], keys[i + 1]
        return [a[k] + (b[k] - a[k]) * t for k in range(7)]
    for i in range(n_steps):
        u = i / max(n_steps - 1, 1)
        x, y, z, r, sx_, sy_, sz_ = sample(u)
        el((x, y, z), r, (sx_, sy_, sz_), stiff=stiff)

# --- torso: smooth continuous British Longhair body flowing seamlessly into plush chest & collar ---
chain([
    # x,     y,      z,     r,     sx,   sy,   sz
    (0.0, -0.172, 0.282, 0.084, 0.96, 0.88, 0.88),  # neck under compact feline skull
    (0.0, -0.145, 0.236, 0.104, 0.98, 0.88, 0.94),  # plush collar / ruff
    (0.0, -0.115, 0.188, 0.114, 0.94, 0.84, 0.90),  # deep brisket / chest
    (0.0, -0.060, 0.192, 0.116, 0.89, 0.80, 0.86),  # ribcage
    (0.0,  0.030, 0.188, 0.118, 0.90, 0.80, 0.84),  # mid belly
    (0.0,  0.125, 0.192, 0.112, 0.88, 0.80, 0.84),  # rounded rump
], n_steps=20)

# --- head: authentic, plush round British Longhair head (no pear pinch, no bulging eyes, no chin nub) ---
H = Vector((0, -0.205, 0.328))
el(H + Vector((0, 0.006, 0.004)), 0.095, (1.06, 0.96, 0.87))               # balanced feline cranium
el(H + Vector((0, -0.018, 0.022)), 0.052, (1.06, 0.94, 0.82))              # smooth forehead & brow base
for sx in (-1, 1):
    # fill temples/upper-sides smoothly below the ears so silhouette is round, not pear-shaped!
    el(H + Vector((sx * 0.040, -0.012, 0.010)), 0.040, (1.05, 0.92, 0.92))
    # plush round British Longhair cheeks flowing smoothly from temples to jaw
    el(H + Vector((sx * 0.041, -0.018, -0.013)), 0.048, (1.02, 0.95, 0.90))
    # soft cheekbone cushion framing outer lower eye
    el(H + Vector((sx * 0.039, -0.043, -0.007)), 0.018, (1.12, 0.94, 0.82))

# gentle forward-tapering feline nasal bridge & dainty British Longhair muzzle (clean front view!)
el(H + Vector((0, -0.056, -0.001)), 0.0155, (0.96, 1.04, 0.92))            # nasal bridge
el(H + Vector((0, -0.064, -0.013)), 0.0158, (1.02, 0.92, 0.78))            # nose tip support
el(H + Vector((0, -0.055, -0.023)), 0.025, (1.14, 0.80, 0.76))             # cohesive muzzle core
for sx in (-1, 1):
    # soft plump whisker pads curving gently into the rounded chin (no wide horizontal grin crease!)
    el(H + Vector((sx * 0.0135, -0.063, -0.023)), 0.0165, (1.06, 0.82, 0.78), stiff=2.1)
# smooth continuous feline chin & lower jaw blending softly with zero under-muzzle shelf
el(H + Vector((0, -0.052, -0.032)), 0.0195, (1.22, 0.88, 0.74))            # soft full chin transition
el(H + Vector((0, -0.026, -0.037)), 0.046, (1.18, 0.98, 0.76))             # smooth jaw into white ruff
# delicate subtle philtrum groove
el(H + Vector((0, -0.076, -0.025)), 0.0034, (0.38, 1.0, 1.4), neg=True, stiff=1.5)

# clean recessed eye sockets so eyeballs sit flush inside the face (zero bulging in side/3q views!)
for sx in (-1, 1):
    el((sx * 0.0310, -0.2640, 0.3385), 0.0235, (1.08, 0.92, 0.98), neg=True, stiff=2.6)

def paw(cx, cy, r, length):
    """Plump rounded British Longhair paw ('山竹小圆爪') resting cleanly on the floor."""
    el((cx, cy + 0.005, 0.022), r * 0.95, (0.96, length * 0.92, 0.66))
    toes = ((-0.0155, 0.005), (-0.0055, 0.0), (0.0055, 0.0), (0.0155, 0.005))
    for dx, dy in toes:
        el((cx + dx, cy - r * 0.70 + dy, 0.017), 0.0155, (0.98, 1.06, 0.92), stiff=3.0)
    for gx in (-0.0105, 0.0, 0.0105):
        el((cx + gx, cy - r * 0.94, 0.021), 0.0075, (0.42, 1.45, 1.3), stiff=1.7, neg=True)
    # gentle flat sole so pads stay strictly underneath
    el((cx, cy - 0.004, -0.011), r * 1.15, (1.1, length * 1.1, 0.55), neg=True, stiff=2.4)

# --- front legs: smooth continuous chains (eliminates segmented 'Michelin-man' rings) ---
for sx in (-1, 1):
    x = sx * 0.048
    chain([
        (x, -0.080, 0.168, 0.064, 0.85, 0.90, 0.95),  # shoulder
        (x, -0.089, 0.118, 0.048, 0.86, 0.88, 0.95),  # upper forearm
        (x, -0.097, 0.072, 0.039, 0.86, 0.88, 0.95),  # lower forearm
        (x, -0.102, 0.036, 0.035, 0.88, 0.90, 0.92),  # wrist into paw
    ], n_steps=9)
    paw(x, -0.112, 0.038, 1.04)

# --- hind legs: smooth continuous thigh -> shin -> hock -> paw ---
for sx in (-1, 1):
    x = sx * 0.058
    chain([
        (x, 0.105, 0.165, 0.084, 0.78, 0.95, 0.96),   # plush thigh
        (x, 0.132, 0.110, 0.054, 0.80, 0.92, 0.95),   # stifle / knee
        (x, 0.140, 0.068, 0.039, 0.84, 0.88, 0.95),   # shin / hock
        (x, 0.126, 0.034, 0.035, 0.86, 0.92, 0.90),   # metatarsus into paw
    ], n_steps=10)
    paw(x, 0.110, 0.039, 1.14)

# --- tail: soft graceful curved British Longhair plume tail tapering nicely to a rounded tip ---
n = 28
for i in range(n):
    t = i / (n - 1)
    y = 0.200 + t * 0.270
    # gentle feline S-arch: leaves rump softly, sweeps up into a soft graceful curve
    z = 0.204 - 0.025 * math.sin(t * math.pi * 0.85) + 0.036 * (t ** 1.55)
    # plush full middle, tapering smoothly toward the tip so it never looks like a blunt broom
    r = (0.054 * (1.0 - 0.44 * (t ** 1.45))) * 0.84
    el((0, y, z), r, stiff=2.0)

bpy.context.view_layer.update()
print("metaball elements:", len(mb.elements))
