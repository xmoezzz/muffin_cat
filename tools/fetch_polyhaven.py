#!/usr/bin/env python3
"""Download the CC0 Poly Haven assets used by the night-walk game.

All assets are CC0 (public domain) from https://polyhaven.com.

  textures -> desktop-pet/assets/polyhaven/textures/<id>/{diff,nor_gl,rough}.jpg  (1k)
  models   -> blender/source_models/<id>/  (raw glTF, optimised later by
              blender/scripts/10_game_props.py into desktop-pet/assets/polyhaven/models/)

Usage: python3 tools/fetch_polyhaven.py
"""
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX_DIR = os.path.join(ROOT, "desktop-pet", "assets", "polyhaven", "textures")
RAW_DIR = os.path.join(ROOT, "blender", "source_models")
API = "https://api.polyhaven.com/files/"
# Poly Haven asks API users to identify themselves (the default urllib agent gets a 403).
HEADERS = {"User-Agent": "muffin-desktop-pet/0.1 (asset fetch script)"}

TEXTURES = [
    # shrine
    "leaf_scattered_gravel", "gravel_floor_02", "stone_pathway", "mossy_rock", "japanese_cedar_bark",
    "hinoki_planks", "grey_roof_tiles", "japanese_stone_wall", "forest_ground_04",
    "wood_peeling_paint_weathered",
    # campus
    "interlocking_concrete_pavers", "worn_asphalt", "leafy_grass", "red_brick", "concrete_wall_008",
    "granite_tile",
    # shopping street
    "asphalt_02", "japanese_cedar_planks", "white_plaster_rough_01", "grey_roof_tiles_02", "wood_shutter",
]

MODELS = [
    # vegetation
    "fir_tree_01", "fir_sapling", "island_tree_02", "shrub_02", "shrub_03", "shrub_04", "fern_02",
    "grass_medium_01", "grass_medium_02", "dead_tree_trunk", "tree_stump_01",
    # rocks
    "rock_moss_set_01", "rock_moss_set_02", "stone_01", "boulder_01",
    # street / campus furniture
    "street_lamp_01", "street_lamp_02", "painted_wooden_bench", "planter_box_02",
    "potted_plant_02", "potted_plant_04", "planter_pot_clay",
    # shopping street clutter
    "wooden_lantern_01", "wooden_crate_01", "wooden_crate_02", "Barrel_01", "wine_barrel_01",
]


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS)) as r:
        return json.load(r)


def download(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".part"
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS)) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    os.replace(tmp, path)


def fetch_texture(tid):
    files = get_json(API + tid)
    for key, name in (("Diffuse", "diff"), ("nor_gl", "nor_gl"), ("Rough", "rough")):
        url = files[key]["1k"]["jpg"]["url"]
        download(url, os.path.join(TEX_DIR, tid, f"{name}.jpg"))


def fetch_model(mid):
    g = get_json(API + mid)["gltf"]["1k"]["gltf"]
    out = os.path.join(RAW_DIR, mid)
    download(g["url"], os.path.join(out, os.path.basename(g["url"])))
    for rel, info in g["include"].items():
        download(info["url"], os.path.join(out, rel))


def main():
    only = set(sys.argv[1:])
    for tid in TEXTURES:
        if only and tid not in only:
            continue
        print("texture", tid, flush=True)
        fetch_texture(tid)
    for mid in MODELS:
        if only and mid not in only:
            continue
        print("model", mid, flush=True)
        fetch_model(mid)
    print("done")


if __name__ == "__main__":
    main()
