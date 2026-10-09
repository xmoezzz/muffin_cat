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

/// Scenery files baked into the binary by build.rs. Everything ships inside the executable.
pub(crate) mod scenery {
    include!(concat!(env!("OUT_DIR"), "/scenery.rs"));

    pub fn file(path: &str) -> &'static [u8] {
        SCENERY
            .iter()
            .find(|(p, _)| *p == path)
            .map(|(_, b)| *b)
            .unwrap_or_else(|| panic!("{path} is not embedded"))
    }
}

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
                }),
        )
        .insert_resource(cfg)
        .add_plugins((cat::CatPlugin, pet::PetPlugin, input::InputPlugin, game::GamePlugin, debug::DebugPlugin));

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
