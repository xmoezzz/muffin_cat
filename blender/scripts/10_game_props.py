# Game props: turn raw CC0 Poly Haven glTFs (tools/fetch_polyhaven.py) into light GLBs.
#
# Every mesh object becomes its own GLB (origin at the centre of its base, real-world scale) in
# desktop-pet/assets/polyhaven/models/, plus manifest.json with sizes for placement/collision.
# Scanned trees carry millions of leaf-card triangles; they're thinned by keeping a random
# subset of whole cards (scaled up so the canopy keeps its silhouette) and the wood decimated.
#
# Run in Blender:  exec(open(".../10_game_props.py").read())   (works in its own scene)
import bpy, bmesh, json, math, os, random
from mathutils import Vector

# project root: $MUFFIN_ROOT, else two levels up from this script (blender/scripts/..)
ROOT = os.environ.get("MUFFIN_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "blender", "source_models")
OUT = os.path.join(ROOT, "desktop-pet", "assets", "polyhaven", "props")
os.makedirs(OUT, exist_ok=True)

# per asset: (leaf_keep_fraction, wood_triangle_budget per object, only these objects or None)
TREES = {
    "fir_tree_01": (0.05, 9000, None),
    "island_tree_02": (0.07, 9000, None),
    "fir_sapling": (0.35, 4000, None),
}
DEFAULT_BUDGET = 40000           # anything heavier gets decimated to this
# real props made of several parts (lid, latch, pot + plant...) stay one model; other assets
# are sets of independent variants (rocks, grass clumps, shrubs, trees) and are split
JOIN = {"Barrel_01", "wine_barrel_01", "wooden_crate_01", "wooden_crate_02", "wooden_lantern_01",
        "potted_plant_02", "potted_plant_04", "planter_box_02", "painted_wooden_bench",
        "street_lamp_01", "street_lamp_02", "planter_pot_clay"}

LEAF_HINTS = ("twig", "leaves", "leaf", "foliage")

def tri_count(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)

def is_leaf_material(m):
    if m is None:
        return False
    if any(h in m.name.lower() for h in LEAF_HINTS):
        return True
    return getattr(m, "surface_render_method", "") == "BLENDED"

def select_only(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]

def decimate_to(ob, budget):
    t = tri_count(ob)
    if t <= budget:
        return
    select_only([ob])
    mod = ob.modifiers.new("Dec", 'DECIMATE')
    mod.ratio = budget / t
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)

def thin_cards(ob, keep, seed=1):
    """Keep `keep` of the loose leaf cards, scaling survivors up around their own centre."""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    parent = list(range(len(bm.verts)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for e in bm.edges:
        a, b = find(e.verts[0].index), find(e.verts[1].index)
        if a != b:
            parent[a] = b
    islands = {}
    for v in bm.verts:
        islands.setdefault(find(v.index), []).append(v)
    rng = random.Random(seed)
    grow = 1.0 / math.sqrt(keep)
    doomed = []
    for verts in islands.values():
        if rng.random() < keep:
            c = sum((v.co for v in verts), Vector()) / len(verts)
            for v in verts:
                v.co = c + (v.co - c) * grow
        else:
            doomed.extend(verts)
    bmesh.ops.delete(bm, geom=doomed, context='VERTS')
    bm.to_mesh(me)
    bm.free()
    me.update()
    return len(islands)

def process(mid):
    path = next((os.path.join(RAW, mid, f) for f in os.listdir(os.path.join(RAW, mid)) if f.endswith(".gltf")), None)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == 'MESH']
    # bake parent transforms into each mesh and drop empties
    for o in meshes:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    for o in new:
        if o.type != 'MESH':
            bpy.data.objects.remove(o, do_unlink=True)
    if mid in JOIN and len(meshes) > 1:
        select_only(meshes)
        bpy.ops.object.join()
        meshes = [bpy.context.view_layer.objects.active]
        meshes[0].name = mid
    leaf_keep, wood_budget, only = TREES.get(mid, (None, DEFAULT_BUDGET, None))
    results = []
    for o in meshes:
        if only and o.name not in only:
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        select_only([o])
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        parts = [o]
        if leaf_keep is not None and len(o.data.materials) > 1:
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.mesh.separate(type='MATERIAL')
            bpy.ops.object.mode_set(mode='OBJECT')
            parts = list(bpy.context.selected_objects)
        for p in parts:
            mat = p.data.materials[0] if p.data.materials else None
            if leaf_keep is not None and is_leaf_material(mat):
                thin_cards(p, leaf_keep)
            else:
                decimate_to(p, wood_budget if leaf_keep is not None else DEFAULT_BUDGET)
        select_only(parts)
        if len(parts) > 1:
            bpy.ops.object.join()
        ob = bpy.context.view_layer.objects.active
        # origin at the centre of the base
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        base = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
        ob.data.transform(__import__("mathutils").Matrix.Translation(-base))
        ob.location = (0, 0, 0)
        # leaves export as alpha-tested (MASK) rather than blended
        for m in ob.data.materials:
            if m and is_leaf_material(m):
                try:
                    m.surface_render_method = 'DITHERED'
                except (AttributeError, TypeError):
                    pass
        name = f"{mid}__{ob.name}".replace(".", "_")
        select_only([ob])
        out = os.path.join(OUT, name + ".gltf")
        # separate glTF + one shared texture folder: variants reuse the same jpgs on disk
        bpy.ops.export_scene.gltf(filepath=out, export_format='GLTF_SEPARATE', use_selection=True,
                                  export_texture_dir="textures", export_yup=True, export_apply=True,
                                  export_animations=False, export_image_format='AUTO')
        size = hi - lo
        # Compute accurate ground-level collision footprint in glTF Y-up space (x, z_up -> y, -y_blender -> z)
        BOX_ASSETS = {"painted_wooden_bench", "planter_box_02", "wooden_crate_01", "wooden_crate_02",
                      "dead_tree_trunk", "rock_moss_set_01", "rock_moss_set_02", "boulder_01"}
        INSET_ROCKS = {"rock_moss_set_01", "rock_moss_set_02", "boulder_01"}
        # shifted verts in glTF Y-up: gx = p.x - base.x, gy = p.z - lo.z, gz = -(p.y - base.y)
        gpts = [(p.x - base.x, p.z - lo.z, -(p.y - base.y)) for p in pts]
        if mid in ("fir_tree_01", "island_tree_02"):
            y0, y1 = (0.20, 0.70) if size.z > 5.0 else (0.05, 0.55)
            sl = [q for q in gpts if y0 <= q[1] <= y1] or gpts
        else:
            sl = [q for q in gpts if q[1] <= 0.65] or gpts
        xs = [q[0] for q in sl]; zs = [q[2] for q in sl]
        cx, cz = (min(xs) + max(xs)) * 0.5, (min(zs) + max(zs)) * 0.5
        lx, lz = max(xs) - min(xs), max(zs) - min(zs)
        rs = sorted(math.hypot(q[0] - cx, q[2] - cz) for q in sl)
        if mid == "fir_tree_01":
            shaft = [q for q in gpts if 0.35 <= q[1] <= 0.95]
            if shaft:
                cx = (min(q[0] for q in shaft) + max(q[0] for q in shaft)) * 0.5
                cz = (min(q[2] for q in shaft) + max(q[2] for q in shaft)) * 0.5
                rs2 = sorted(math.hypot(q[0] - cx, q[2] - cz) for q in sl)
                foot = min(rs2[int(len(rs2) * 0.85)], 0.48)
            else:
                foot = rs[int(len(rs) * 0.92)]
        elif mid == "island_tree_02":
            foot = rs[int(len(rs) * 0.92)]
        elif mid == "tree_stump_01":
            st = [q for q in gpts if 0.12 <= q[1] <= 0.60] or sl
            cx = (min(q[0] for q in st) + max(q[0] for q in st)) * 0.5
            cz = (min(q[2] for q in st) + max(q[2] for q in st)) * 0.5
            lx = max(q[0] for q in st) - min(q[0] for q in st)
            lz = max(q[2] for q in st) - min(q[2] for q in st)
            rs2 = sorted(math.hypot(q[0] - cx, q[2] - cz) for q in st)
            foot = rs2[int(len(rs2) * 0.90)]
        else:
            foot = rs[int(len(rs) * 0.98)]
        box_scale = 0.86 if mid in INSET_ROCKS else 1.0
        results.append({
            "file": f"polyhaven/props/{name}.gltf",
            "asset": mid,
            "size": [size.x, size.z, size.y],
            "foot": round(float(foot), 4),
            "foot_offset": [round(float(cx), 4), round(float(cz), 4)],
            "foot_box": [round(float(lx * box_scale), 4), round(float(lz * box_scale), 4)],
            "shape": "box" if mid in BOX_ASSETS else "circle",
            "tris": tri_count(ob),
        })
        bpy.data.objects.remove(ob, do_unlink=True)
    return results

main_scene = bpy.context.window.scene
work = bpy.data.scenes.get("PropWork") or bpy.data.scenes.new("PropWork")
bpy.context.window.scene = work
manifest = []
for mid in sorted(os.listdir(RAW)):
    if not os.path.isdir(os.path.join(RAW, mid)):
        continue
    try:
        r = process(mid)
        manifest.extend(r)
        print(mid, [(x["file"].split("/")[-1], x["tris"]) for x in r])
    except Exception as e:  # keep going; report at the end
        print("FAILED", mid, e)
bpy.context.window.scene = main_scene
bpy.data.scenes.remove(work)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images):
    for d in list(coll):
        if d.users == 0:
            coll.remove(d)
with open(os.path.join(OUT, "manifest.json"), "w") as f:
    json.dump(manifest, f, indent=1)
print("props:", len(manifest), "total tris", sum(m["tris"] for m in manifest))
