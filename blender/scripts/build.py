# Rebuild Muffin from scratch. In Blender:
#   blender -b --factory-startup --python blender/scripts/build.py
# Set STEPS before exec (or env MUFFIN_STEPS="05_rig.py,07_anim.py") to run a subset.
import os, time

_THIS = os.path.abspath(__file__) if "__file__" in globals() else os.path.join(
    os.environ.get("MUFFIN_ROOT", os.getcwd()), "blender", "scripts", "build.py"
)
_S = os.path.dirname(_THIS) + os.sep
os.environ.setdefault("MUFFIN_ROOT", os.path.dirname(os.path.dirname(os.path.dirname(_THIS))))

_ALL = ["01_body.py", "02_mesh.py", "03_surface.py", "04_eyes.py", "04b_face.py",
        "05_rig.py", "06_fur.py", "06b_hair.py", "07_anim.py", "08_scene.py"]

_env_steps = os.environ.get("MUFFIN_STEPS")
_steps = [s.strip() for s in _env_steps.split(",") if s.strip()] if _env_steps else globals().get("STEPS", _ALL)

for _f in _steps:
    _p = os.path.join(_S, _f)
    if not os.path.exists(_p):
        print("skip (missing)", _f)
        continue
    _t = time.time()
    exec(open(_p, encoding="utf-8").read(), globals())
    print(f"{_f}: {time.time() - _t:.1f}s", flush=True)
exec(open(os.path.join(_S, "util_cam.py"), encoding="utf-8").read(), globals())
