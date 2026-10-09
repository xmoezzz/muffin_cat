//! Embeds the night-walk scenery (assets/polyhaven/{textures,props}) into the executable: the
//! program always ships as one self-contained file. Missing scenery is a build error.

use std::fs;
use std::path::{Path, PathBuf};

fn collect(dir: &Path, root: &Path, out: &mut Vec<(String, PathBuf)>) {
    let Ok(entries) = fs::read_dir(dir) else { return };
    let mut entries: Vec<_> = entries.flatten().collect();
    entries.sort_by_key(|e| e.path());
    for e in entries {
        let p = e.path();
        if p.is_dir() {
            collect(&p, root, out);
        } else if let Ok(rel) = p.strip_prefix(root) {
            let rel = rel.to_string_lossy().replace('\\', "/");
            out.push((rel, p.canonicalize().unwrap_or(p)));
        }
    }
}

fn main() {
    let manifest = PathBuf::from(std::env::var("CARGO_MANIFEST_DIR").unwrap());
    let assets = manifest.join("assets");
    let mut files = Vec::new();
    for sub in ["polyhaven/textures", "polyhaven/props"] {
        collect(&assets.join(sub), &assets, &mut files);
        println!("cargo:rerun-if-changed=assets/{sub}");
    }
    if !assets.join("polyhaven/props/manifest.json").is_file() || !assets.join("muffin.glb").is_file() {
        panic!(
            "\n\nScenery assets are missing (desktop-pet/assets/polyhaven). Create them first:\n  \
             python3 tools/fetch_polyhaven.py\n  \
             blender -b --factory-startup --python blender/scripts/10_game_props.py\n\n"
        );
    }
    let mut code = String::from("/// (asset path, bytes) for every embedded scenery file.\npub static SCENERY: &[(&str, &[u8])] = &[\n");
    for (rel, abs) in &files {
        code += &format!("    ({rel:?}, include_bytes!({:?})),\n", abs.to_string_lossy());
    }
    code += "];\n";
    let out = PathBuf::from(std::env::var("OUT_DIR").unwrap()).join("scenery.rs");
    fs::write(out, code).unwrap();
    println!("cargo:rerun-if-changed=build.rs");
}
