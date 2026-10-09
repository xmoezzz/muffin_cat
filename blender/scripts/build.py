# Rebuild Muffin from scratch. In Blender:
#   exec(open("/Users/xmoe/Documents/muffin/blender/scripts/build.py").read())
# Set STEPS before exec to run a subset, e.g. STEPS = ["05_rig.py"].
import time
_S = "/Users/xmoe/Documents/muffin/blender/scripts/"
_ALL = ["01_body.py", "02_mesh.py", "03_surface.py", "04_eyes.py", "04b_face.py",
        "05_rig.py", "06_fur.py", "06b_hair.py", "07_anim.py", "08_scene.py"]
import os
for _f in globals().get("STEPS", _ALL):
    if not os.path.exists(_S + _f):
        print("skip (missing)", _f)
        continue
    _t = time.time()
    exec(open(_S + _f).read(), globals())
    print(f"{_f}: {time.time() - _t:.1f}s")
exec(open(_S + "util_cam.py").read(), globals())
