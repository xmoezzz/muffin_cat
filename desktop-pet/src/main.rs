//! Muffin: a fluffy British Longhair desktop pet.
//!
//! A transparent, borderless, always-on-top window holds a rigged glTF cat. The window itself
//! walks along the bottom of the screen; the cat can be petted, carried around and left to nap.

// No console window behind the pet on Windows release builds.
#![cfg_attr(all(windows, not(debug_assertions)), windows_subsystem = "windows")]

mod cat;
mod config;
mod debug;
mod env;
mod game;
mod input;
mod pet;

use bevy::prelude::*;
use bevy::window::{CompositeAlphaMode, PresentMode, WindowLevel, WindowResolution};

fn main() {
    let cfg = config::Config::from_args();
    let size = cfg.window_size();

    let window = Window {
        title: "Muffin".into(),
        resolution: WindowResolution::new(size.x as u32, size.y as u32),
        transparent: true,
        decorations: false,
        resizable: false,
        window_level: WindowLevel::AlwaysOnTop,
        // Hidden until it has been placed on the floor of the screen.
        visible: false,
        has_shadow: false,
        skip_taskbar: true,
        present_mode: PresentMode::AutoVsync,
        composite_alpha_mode: alpha_mode(),
        ..default()
    };

    let mut app = App::new();
    app.insert_resource(ClearColor(Color::NONE))
        .add_plugins(
            DefaultPlugins
                .set(WindowPlugin {
                    primary_window: Some(window),
                    ..default()
                })
                .set(AssetPlugin {
                    file_path: assets_dir(),
                    ..default()
                }),
        )
        .insert_resource(cfg)
        .add_plugins((cat::CatPlugin, pet::PetPlugin, input::InputPlugin, game::GamePlugin, debug::DebugPlugin));

    #[cfg(feature = "embed")]
    cat::embed_model(&mut app);

    app.run();
}

fn alpha_mode() -> CompositeAlphaMode {
    if cfg!(target_os = "macos") {
        CompositeAlphaMode::PostMultiplied
    } else if cfg!(target_os = "linux") {
        CompositeAlphaMode::PreMultiplied
    } else {
        CompositeAlphaMode::Auto
    }
}

/// Where the `assets/` folder is: next to the executable when shipped, the crate's own
/// `assets/` during development (`cargo run`, or running target/<profile>/muffin-pet directly).
pub(crate) fn assets_dir() -> String {
    let has_assets = |dir: &std::path::Path| dir.join("polyhaven").is_dir() || dir.join("muffin.glb").is_file();
    let mut candidates = Vec::new();
    if let Some(dir) = std::env::var_os("CARGO_MANIFEST_DIR") {
        candidates.push(std::path::PathBuf::from(dir).join("assets"));
    }
    if let Some(exe_dir) = std::env::current_exe().ok().and_then(|e| e.parent().map(|p| p.to_path_buf())) {
        for up in ["assets", "../assets", "../../assets"] {
            candidates.push(exe_dir.join(up));
        }
    }
    candidates.push(std::path::PathBuf::from("assets"));
    candidates
        .into_iter()
        .find(|d| has_assets(d))
        .and_then(|d| d.canonicalize().ok())
        .map(|d| d.to_string_lossy().into_owned())
        .unwrap_or_else(|| "assets".into())
}
