# Muffin 🐱

A desktop pet of Muffin, a cream-and-white British Longhair. She strolls along the bottom of your screen, sits, naps and licks her lips; you can pet her and pick her up. Click her three times for a little night-walk game.

<p align="center">
  <img src="docs/screenshots/desktop-pet.jpg" width="48%" alt="Muffin on the desktop">
  <img src="docs/screenshots/face.jpg" width="48%" alt="Muffin's face">
</p>

## Night walk

<p align="center">
  <img src="docs/screenshots/shrine.jpg" width="32%" alt="夜の神社">
  <img src="docs/screenshots/campus.jpg" width="32%" alt="九州大学 伊都キャンパス">
  <img src="docs/screenshots/shopping-street.jpg" width="32%" alt="夜の商店街">
</p>

夜の神社 · 九州大学 伊都キャンパス · 夜の商店街. Find the 8 煮干し hidden in each scene.

## Usage

Download the archive for your system from [Releases](../../releases) (Windows x64 / macOS Apple Silicon / Linux x64), unpack it and run `muffin-pet`. Keep the `assets` folder next to the program.

| Input | Action |
| --- | --- |
| Left click | Pet her |
| Drag | Pick her up |
| Right click | Sit / nap |
| Triple click | Start the night walk (fullscreen) |
| Esc | Leave the game / quit |

In the game: WASD to move, Shift to run, Space to jump, E to sit, L to lick, drag the mouse to turn the camera, 1/2/3 to switch scenes.

> macOS: if the app won't open, run `xattr -dr com.apple.quarantine muffin-pet`

## Build from source

```sh
cd desktop-pet
cargo run --release
```

The cat model is generated in Blender by the scripts in `blender/scripts/`; the game scenery is downloaded with `tools/fetch_polyhaven.py`.

## Credits

Scenery textures and models from [Poly Haven](https://polyhaven.com) (CC0).
