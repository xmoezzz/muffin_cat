# Muffin - step 9: export the rigged, animated cat to assets/muffin.glb and fix up materials.
import bpy, json, struct, os

ROOT = os.environ.get("MUFFIN_ROOT") or (os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) if "__file__" in globals() else os.getcwd())
OUT = os.path.join(ROOT, "desktop-pet", "assets", "muffin.glb")
os.makedirs(os.path.dirname(OUT), exist_ok=True)

rig = bpy.data.objects["MuffinRig"]
parts = [rig] + [o for o in bpy.data.objects if o.parent == rig]

# export from the rest pose with idle as the active action
rig.animation_data.action = bpy.data.actions["idle"]
bpy.context.scene.frame_set(1)

bpy.ops.object.select_all(action='DESELECT')
for o in parts:
    o.hide_set(False)
    o.hide_viewport = False
    o.select_set(True)
bpy.context.view_layer.objects.active = rig

bpy.ops.export_scene.gltf(
    filepath=OUT,
    export_format='GLB',
    use_selection=True,
    export_yup=True,
    export_apply=False,
    export_texcoords=True,
    export_normals=True,
    export_materials='EXPORT',
    export_image_format='AUTO',
    export_vertex_color='ACTIVE',
    export_all_vertex_colors=False,
    export_extras=True,
    export_skins=True,
    export_def_bones=False,     # keep non-deforming root (root motion) and lid bones
    export_animations=True,
    export_animation_mode='ACTIONS',
    # only the channels each action keys: lets the tongue clips layer over body clips
    export_force_sampling=False,
    export_optimize_animation_size=True,
    export_optimize_animation_keep_anim_armature=False,
    export_anim_slide_to_zero=True,
)

# ---- post-process: alpha clip per fur shell, cornea blend, double-sided shells ----
with open(OUT, "rb") as f:
    data = f.read()
magic, version, length = struct.unpack_from("<III", data, 0)
jlen, jtype = struct.unpack_from("<II", data, 12)
gltf = json.loads(data[20:20 + jlen])
rest = data[20 + jlen:]

for m in gltf.get("materials", []):
    name = m.get("name", "")
    if name.startswith("Fur_"):
        cutoff = (m.get("extras") or {}).get("muffin_fur_cutoff")
        m["alphaMode"] = "MASK"
        m["alphaCutoff"] = float(cutoff) if cutoff is not None else 0.5
        m["doubleSided"] = True
        pbr = m.setdefault("pbrMetallicRoughness", {})
        pbr["metallicFactor"] = 0.0
        pbr["roughnessFactor"] = 0.6
    elif name == "HairCard":
        m["alphaMode"] = "MASK"
        m["alphaCutoff"] = 0.32
        m["doubleSided"] = True
        pbr = m.setdefault("pbrMetallicRoughness", {})
        pbr["metallicFactor"] = 0.0
        pbr["roughnessFactor"] = 0.65
    elif name == "Cornea":
        m["alphaMode"] = "BLEND"
        pbr = m.setdefault("pbrMetallicRoughness", {})
        pbr["baseColorFactor"] = [1, 1, 1, 0.035]
        pbr["metallicFactor"] = 0.0
        pbr["roughnessFactor"] = 0.02
    elif name in ("LidSkin", "LidSeam", "Eyelid"):
        m["doubleSided"] = True

for s in gltf.get("samplers", []):
    s["wrapS"] = 10497   # REPEAT
    s["wrapT"] = 10497

js = json.dumps(gltf, separators=(",", ":")).encode()
js += b" " * ((4 - len(js) % 4) % 4)
out = struct.pack("<III", magic, version, 12 + 8 + len(js) + len(rest))
out += struct.pack("<II", len(js), jtype) + js + rest
with open(OUT, "wb") as f:
    f.write(out)

print("exported", OUT, round(len(out) / 1e6, 1), "MB")
print("materials:", [(m["name"], m.get("alphaMode", "OPAQUE"), m.get("alphaCutoff")) for m in gltf["materials"]][:6], "...")
print("animations:", [(a["name"], len(a["channels"])) for a in gltf.get("animations", [])])
print("meshes:", [(m["name"], len(m["primitives"])) for m in gltf["meshes"]])
print("nodes:", len(gltf["nodes"]), "skins:", len(gltf.get("skins", [])))

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "blender", "muffin.blend"), copy=True)
print("saved", os.path.join(ROOT, "blender", "muffin.blend"))
