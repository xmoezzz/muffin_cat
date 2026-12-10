# Muffin - step 7: animation clips for the desktop pet.
# Poses are written as rotations about WORLD axes of the rest pose, converted per bone, so the
# numbers read naturally: +X pitch swings a limb backward / tips the head down, +Z yaws left.
import bpy, math
from mathutils import Vector, Quaternion, Matrix

rig = bpy.data.objects["MuffinRig"]
FPS = 24
scene = bpy.context.scene
scene.render.fps = FPS

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
rest = {b.name: b.bone.matrix_local.to_3x3().normalized() for b in rig.pose.bones}
for b in rig.pose.bones:
    b.rotation_mode = 'QUATERNION'

def q_world(bone, axis, deg):
    """Rotation about a world axis (in the rest frame) expressed in the bone's local space."""
    la = (rest[bone].inverted() @ axis).normalized()
    return Quaternion(la, math.radians(deg))

LID_AXIS = {s: Vector(bpy.data.objects[f"Lid_{s}"]["lid_axis"]).normalized() for s in ("L", "R")}

def lid_q(side, closed):
    # the lid cap was modelled swung open by lid_open_deg (negative) about the eye's horizontal
    # axis; rotating back by the same amount about that world axis closes it over the eyeball
    open_deg = -bpy.data.objects[f"Lid_{side}"]["lid_open_deg"]
    return q_world(f"lid.{side}", LID_AXIS[side], open_deg * closed)

def blink_curve(t, at, dur=0.18):
    d = abs(t - at)
    return max(0.0, 1 - d / (dur / 2))

BONES = [b.name for b in rig.pose.bones]

def new_action(name):
    act = bpy.data.actions.get(name)
    if act:
        bpy.data.actions.remove(act)
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    rig.animation_data_create()
    rig.animation_data.action = act
    return act

TONGUE_BONES = {"tongue_01", "tongue_02"}

def apply_pose(frame, pose):
    """pose: {bone: [(axis, deg), ...] | Quaternion}, plus '_root_loc', '_breath', '_tongue'.

    Body clips never key the tongue; tongue clips ('_tongue' present) key only the tongue, so
    the app can layer a lick over any body clip."""
    tongue_only = "_tongue" in pose
    if tongue_only:
        out, curl, side = pose["_tongue"]
        t1 = rig.pose.bones["tongue_01"]
        t1.location = (0, out, 0)          # slide forward along the bone (out of the mouth)
        t1.rotation_quaternion = q_world("tongue_01", Z, side)
        t1.keyframe_insert("location", frame=frame)
        t1.keyframe_insert("rotation_quaternion", frame=frame)
        t2 = rig.pose.bones["tongue_02"]
        t2.rotation_quaternion = q_world("tongue_02", X, -curl)   # tip curls up toward the nose
        t2.keyframe_insert("rotation_quaternion", frame=frame)
        return
    # Breathing: a barely visible rise of the back (spine_02 pitches, chest counter-pitches so
    # the head and front legs stay put). Never scale bones: scaling chest scaled everything
    # parented to it, making the whole front of the cat swell and shrink.
    br = pose.get("_breath", 0.0)
    breath = {"spine_02": [(X, -0.8 * br)], "chest": [(X, 0.8 * br)]}
    for b in rig.pose.bones:
        if b.name in TONGUE_BONES:
            continue
        q = Quaternion()
        spec = pose.get(b.name, [])
        if not isinstance(spec, Quaternion):
            spec = list(spec) + breath.get(b.name, [])
        if isinstance(spec, Quaternion):
            q = spec
        else:
            for axis, deg in spec:
                q = q_world(b.name, axis, deg) @ q
        b.rotation_quaternion = q
        b.location = (0, 0, 0)
        b.scale = (1, 1, 1)
        b.keyframe_insert("rotation_quaternion", frame=frame)
    root = rig.pose.bones["root"]
    root.location = rest["root"].inverted() @ Vector(pose.get("_root_loc", (0, 0, 0)))
    root.keyframe_insert("location", frame=frame)

def bake(name, seconds, pose_fn, loop=True):
    act = new_action(name)
    n = int(round(seconds * FPS))
    last = n if loop else n
    for f in range(0, last + 1):
        t = f / FPS
        apply_pose(f + 1, pose_fn(t, f / n))
    act.frame_range = (1, n + 1)
    # linear-ish sampling is fine at 24 fps; keep bezier for smoothness
    print(f"{name}: {n + 1} frames")
    return act

S = math.sin
TAU = 2 * math.pi

# ------------------------------------------------------------------ shared pieces
def tail_wave(p, amp_yaw, amp_pitch, base_pitch=0.0, base_yaw=0.0, speed=1.0, lag=0.12):
    out = {}
    for i in range(6):
        ph = TAU * (p * speed - i * lag)
        out[f"tail_{i + 1:02d}"] = [(Z, base_yaw + amp_yaw * S(ph) * (0.5 + i * 0.15)),
                                    (X, base_pitch + amp_pitch * S(ph * 0.5 + 1.0))]
    return out

def lids(closed_l, closed_r=None):
    if closed_r is None:
        closed_r = closed_l
    return {"lid.L": lid_q("L", closed_l), "lid.R": lid_q("R", closed_r)}

# ------------------------------------------------------------------ IDLE (4 s, standing)
def idle(t, p):
    pose = {}
    pose.update(tail_wave(p, 9, 6, base_pitch=10))
    look = 10 * S(TAU * p) + 4 * S(TAU * 2 * p + 0.6)
    pose["neck"] = [(X, -3 + 2 * S(TAU * p * 2))]
    pose["head"] = [(Z, look), (Y, 4 * S(TAU * p + 1.2))]
    tw = max(0.0, S(TAU * (p * 2) - 1.2)) ** 8
    pose["ear.L"] = [(Y, -18 * tw)]
    pose["ear.R"] = [(Y, 8 * max(0.0, S(TAU * p * 3 + 2.0)) ** 10)]
    blink = max(blink_curve(p, 0.32, 0.05), blink_curve(p, 0.80, 0.05))
    pose.update(lids(blink))
    pose["_breath"] = S(TAU * p * 3)
    return pose

# ------------------------------------------------------------------ WALK (1 s cycle, in place)
def walk(t, p):
    pose = {}
    # lateral sequence: LH 0, LF .25, RH .5, RF .75
    legs = {"L": (0.0, 0.25), "R": (0.5, 0.75)}
    for s, (ph_h, ph_f) in legs.items():
        a = TAU * (p - ph_f)
        swing = S(a)                                 # + = leg back
        lift = max(0.0, S(a - math.pi / 2)) ** 1.5      # foot off the ground while swinging forward
        pose[f"upperarm.{s}"] = [(X, 24 * swing)]
        pose[f"forearm.{s}"] = [(X, -38 * lift)]
        pose[f"hand.{s}"] = [(X, 30 * lift - 10 * swing)]
        a = TAU * (p - ph_h)
        swing = S(a)
        lift = max(0.0, S(a - math.pi / 2)) ** 1.5
        pose[f"thigh.{s}"] = [(X, 22 * swing - 6 * lift)]
        pose[f"shin.{s}"] = [(X, 22 * lift)]
        pose[f"foot.{s}"] = [(X, -26 * lift)]
        pose[f"toe.{s}"] = [(X, 18 * lift)]
    pose["spine_01"] = [(Z, 3 * S(TAU * p))]
    pose["spine_02"] = [(Z, -3 * S(TAU * p))]
    pose["chest"] = [(Z, 2 * S(TAU * p + 0.5))]
    pose["neck"] = [(X, 5), (Z, -2 * S(TAU * p))]
    pose["head"] = [(X, -3 + 1.2 * S(TAU * 2 * p))]
    pose.update(tail_wave(p, 10, 4, base_pitch=16, speed=1, lag=0.1))
    pose["_root_loc"] = (0, 0, 0.004 * S(TAU * 2 * p))
    pose["_breath"] = 0.3 * S(TAU * 2 * p)
    return pose

# ------------------------------------------------------------------ SIT (4 s loop)
def sit_base():
    # angles derived from target segment directions (side view): thigh forward, shin back-down,
    # metatarsus flat on the floor; rump drops ~10 cm and the torso pitches up 44 deg.
    pose = {
        "_root_loc": (0, 0.03, -0.10),
        "spine_01": [(X, -34)],
        "spine_02": [(X, -6)],
        "chest": [(X, -4)],
        "neck": [(X, 22)],
        "head": [(X, 24)],
        "hips": [(X, -20)],
        "shoulder.L": [(X, 4)], "shoulder.R": [(X, 4)],
        "upperarm.L": [(X, 38)], "upperarm.R": [(X, 38)],
        "forearm.L": [(X, 0)], "forearm.R": [(X, 0)],
        "hand.L": [(X, 4)], "hand.R": [(X, 4)],
        "thigh.L": [(X, -35), (Y, -8)], "thigh.R": [(X, -35), (Y, 8)],
        "shin.L": [(X, 40)], "shin.R": [(X, 40)],
        "foot.L": [(X, -44)], "foot.R": [(X, -44)],
        "toe.L": [(X, 50)], "toe.R": [(X, 50)],
    }
    return pose

def sit(t, p):
    pose = sit_base()
    # tail lies on the floor and curls around the left paws
    for i in range(6):
        pitch = (-30, 22, 6, 2, 0, 0)[i]
        pose[f"tail_{i + 1:02d}"] = [(X, pitch),
                                     (Z, 24 + 6 * S(TAU * p - i * 0.5) * (i / 5))]
    pose["head"] = pose["head"] + [(Z, 8 * S(TAU * p))]
    pose["ear.L"] = [(Y, -14 * max(0.0, S(TAU * p * 2 + 1)) ** 12)]
    pose.update(lids(blink_curve(p, 0.55, 0.05)))
    pose["_breath"] = S(TAU * p * 3)
    return pose

# ------------------------------------------------------------------ SLEEP (cozy loaf, 5 s loop)
def sleep(t, p):
    br = S(TAU * p * 2)
    pose = {
        "_root_loc": (0, 0.0, -0.092),
        # gentle relaxed loaf curve: chin nestled snugly onto chest ruff, sleeping face clearly visible!
        "spine_01": [(X, 2), (Z, -4)],
        "spine_02": [(X, 2), (Z, -4)],
        "chest": [(X, 2), (Z, -3)],
        "neck": [(X, 12 + 1.0 * br), (Z, -5)],
        "head": [(X, 3 + 0.6 * br), (Z, -10), (Y, -12)],
        # front paws tucked snugly under the chest ("loaf")
        "upperarm.L": [(X, 36)], "upperarm.R": [(X, 36)],
        "forearm.L": [(X, -96)], "forearm.R": [(X, -96)],
        "hand.L": [(X, 34)], "hand.R": [(X, 34)],
        # hind legs folded flat & cozy
        "thigh.L": [(X, -56), (Y, -6)], "thigh.R": [(X, -56), (Y, 6)],
        "shin.L": [(X, 42)], "shin.R": [(X, 42)],
        "foot.L": [(X, -45)], "foot.R": [(X, -45)],
        "toe.L": [(X, 50)], "toe.R": [(X, 50)],
        # softly relaxed sleeping ears
        "ear.L": [(Y, -12), (X, 5)], "ear.R": [(Y, 12), (X, 5)],
    }
    # wrap big fluffy plume tail warmly forward around her visible flank on the floor
    pitches = (-32, 16, 10, 4, 2, 0)
    yaws    = (-24, -26, -24, -20, -14, -8)
    for i in range(6):
        pose[f"tail_{i + 1:02d}"] = [
            (X, pitches[i]),
            (Z, yaws[i] + 1.5 * S(TAU * p) * (i / 5)),
        ]
    pose.update(lids(1.0))
    pose["_breath"] = 1.5 * br
    return pose

# ------------------------------------------------------------------ PET (2 s, happy lean into the hand)
def pet(t, p):
    pose = {}
    e = S(math.pi * p)                         # ease in/out over the clip
    pose["neck"] = [(X, -10 * e)]
    pose["head"] = [(Y, 16 * e), (X, -8 * e), (Z, 6 * S(TAU * p))]
    pose["ear.L"] = [(Y, 14 * e)]
    pose["ear.R"] = [(Y, -14 * e)]
    pose.update(tail_wave(p, 4, 0, base_pitch=10 + 55 * e, speed=3, lag=0.06))
    pose.update(lids(0.75 * e))                # contented half-closed eyes
    pose["_breath"] = S(TAU * p * 2)
    return pose

# ------------------------------------------------------------------ DANGLE (picked up / dragged)
def dangle(t, p):
    pose = {}
    w = S(TAU * p)
    for s in ("L", "R"):
        pose[f"upperarm.{s}"] = [(X, -12 + 5 * w)]
        pose[f"forearm.{s}"] = [(X, 8)]
        pose[f"thigh.{s}"] = [(X, 18 - 5 * w)]
        pose[f"shin.{s}"] = [(X, -10)]
        pose[f"foot.{s}"] = [(X, 12)]
    pose["spine_01"] = [(X, 8)]
    pose["neck"] = [(X, -6)]
    pose["head"] = [(X, -6), (Z, 6 * w)]
    pose["ear.L"] = [(Y, 20)]
    pose["ear.R"] = [(Y, -20)]
    for i in range(6):
        pose[f"tail_{i + 1:02d}"] = [(X, -28 if i == 0 else -6), (Z, 6 * S(TAU * p - i * 0.4))]
    pose["_breath"] = S(TAU * p * 2)
    return pose

# ------------------------------------------------------------------ TONGUE (layered clips)
def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)

def lick(t, p):
    # out, sweep up over the nose, back in
    out = 0.016 * (ease(p / 0.3) - ease((p - 0.62) / 0.3))
    curl = 62 * (ease((p - 0.22) / 0.18) - ease((p - 0.55) / 0.2))
    return {"_tongue": (out, curl, 4 * S(TAU * p))}

def blep(t, p):
    # Muffin's "blep": the tip pokes out and stays there for a moment
    e = ease(p / 0.12) - ease((p - 0.86) / 0.12)
    out = 0.0115 * e + 0.0005 * S(TAU * p * 3)
    return {"_tongue": (out, -14 * e, 0)}          # tip droops a little over the lower lip

for name, secs, fn in (("lick", 1.4, lick), ("blep", 3.5, blep),
                       ("idle", 4.0, idle), ("walk", 1.0, walk), ("sit", 4.0, sit),
                       ("sleep", 5.0, sleep), ("pet", 2.0, pet), ("dangle", 2.0, dangle)):
    bake(name, secs, fn)

rig.animation_data.action = bpy.data.actions["idle"]
scene.frame_start, scene.frame_end = 1, 97
scene.frame_set(1)
