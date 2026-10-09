//! Developer hooks, driven by environment variables:
//!
//! * `MUFFIN_STATE=idle|walk|sit|sleep|pet|dangle` - hold one behaviour (for checking a clip).
//! * `MUFFIN_SNAP=<dir>` - save a window screenshot every 2.5 s as `<dir>/snap_<n>.png`.
//! * `MUFFIN_TONGUE=lick|blep` - repeat that tongue clip back to back.
//! * `MUFFIN_FPS=1` - log frame rate / frame time once a second.
//! * `MUFFIN_GAME=0|1|2` - start straight in the night-walk game at that scene.
//! * `MUFFIN_EXIT_AFTER=<secs>` - leave the game after that long (checks the return to the pet).
//! * `MUFFIN_OFFSCREEN=1` - with MUFFIN_SNAP, render the pet camera into an offscreen image and
//!   capture that (works while the display sleeps or the window is hidden).
//! * `MUFFIN_BG=r,g,b` - opaque background (0-255) instead of a transparent window, for screenshots.
//! * `MUFFIN_PITCH=<rad>` - force the game camera elevation (e.g. -0.05 to look at the sky);
//!   with `MUFFIN_CAMYAW=<rad>` (orbit relative to the cat, PI = behind) and `MUFFIN_CAMDIST=<m>`.
//! * `MUFFIN_HOLD=w,shift,...` - hold keys down (w a s d shift space) to drive the cat hands-free.

use bevy::prelude::*;
use bevy::camera::RenderTarget;
use bevy::render::render_resource::TextureFormat;
use bevy::render::view::screenshot::{Screenshot, save_to_disk};

use crate::cat::Clip;
use crate::pet::{Pet, PetState};

pub struct DebugPlugin;

impl Plugin for DebugPlugin {
    fn build(&self, app: &mut App) {
        if let Ok(state) = std::env::var("MUFFIN_STATE") {
            let state = match state.as_str() {
                "idle" => PetState::Idle,
                "walk" => PetState::Walk,
                "sit" => PetState::Sit,
                "sleep" => PetState::Sleep,
                "pet" => PetState::Petted,
                "dangle" => PetState::Dragged,
                other => panic!("MUFFIN_STATE: unknown state {other}"),
            };
            app.insert_resource(ForcedState(state))
                .add_systems(Update, force_state);
        }
        if let Ok(t) = std::env::var("MUFFIN_TONGUE") {
            app.insert_resource(ForceTongue(if t == "lick" { Clip::Lick } else { Clip::Blep }));
        }
        if let Some(scene) = std::env::var("MUFFIN_GAME").ok().and_then(|s| s.parse::<usize>().ok()) {
            app.add_systems(Update, move |anims: Option<Res<crate::cat::CatAnims>>, mut game: ResMut<crate::game::Game>,
                                          mut next: ResMut<NextState<crate::game::Mode>>, mut done: Local<bool>| {
                if !*done && anims.is_some() {
                    *done = true;
                    game.scene = scene.min(crate::game::SCENE_COUNT - 1);
                    next.set(crate::game::Mode::Game);
                }
            });
        }
        if let Some(secs) = std::env::var("MUFFIN_EXIT_AFTER").ok().and_then(|s| s.parse::<f32>().ok()) {
            app.add_systems(Update, move |time: Res<Time>, state: Res<State<crate::game::Mode>>,
                                          mut next: ResMut<NextState<crate::game::Mode>>, mut t: Local<f32>, mut done: Local<bool>| {
                if *state.get() == crate::game::Mode::Game && !*done {
                    *t += time.delta_secs();
                    if *t > secs {
                        *done = true;
                        next.set(crate::game::Mode::Pet);
                    }
                }
            });
        }
        if let Ok(hold) = std::env::var("MUFFIN_HOLD") {
            let keys: Vec<KeyCode> = hold
                .split(',')
                .filter_map(|k| match k.trim() {
                    "w" => Some(KeyCode::KeyW),
                    "a" => Some(KeyCode::KeyA),
                    "s" => Some(KeyCode::KeyS),
                    "d" => Some(KeyCode::KeyD),
                    "shift" => Some(KeyCode::ShiftLeft),
                    "space" => Some(KeyCode::Space),
                    _ => None,
                })
                .collect();
            let hold = move |mut input: ResMut<ButtonInput<KeyCode>>| {
                for k in &keys {
                    input.press(*k);
                }
            };
            app.add_systems(PreUpdate, hold.after(bevy::input::InputSystems));
        }
        if let Some(p) = std::env::var("MUFFIN_PITCH").ok().and_then(|s| s.parse::<f32>().ok()) {
            // camera elevation override (radians; negative = low, looking up at the sky)
            let yaw_off = std::env::var("MUFFIN_CAMYAW").ok().and_then(|s| s.parse::<f32>().ok());
            let dist = std::env::var("MUFFIN_CAMDIST").ok().and_then(|s| s.parse::<f32>().ok()).unwrap_or(1.4);
            app.add_systems(Update, move |mut game: ResMut<crate::game::Game>| {
                game.cam_pitch = p;
                game.cam_dist = dist;
                if let Some(off) = yaw_off {
                    // orbit relative to where the cat faces (PI = straight behind her)
                    game.cam_yaw = game.yaw + off;
                }
            });
        }
        if let Ok(bg) = std::env::var("MUFFIN_BG") {
            let c: Vec<u8> = bg.split(',').filter_map(|v| v.trim().parse().ok()).collect();
            if c.len() == 3 {
                app.insert_resource(ClearColor(Color::srgb_u8(c[0], c[1], c[2])));
            }
        }
        if std::env::var_os("MUFFIN_FPS").is_some() {
            use bevy::diagnostic::{FrameTimeDiagnosticsPlugin, LogDiagnosticsPlugin};
            app.add_plugins((FrameTimeDiagnosticsPlugin::default(), LogDiagnosticsPlugin::default()));
        }
        if let Ok(dir) = std::env::var("MUFFIN_SNAP") {
            app.insert_resource(Snap { dir, timer: 4.0, n: 0 })
                .add_systems(Update, snap);
            if std::env::var_os("MUFFIN_OFFSCREEN").is_some() {
                app.add_systems(PostUpdate, offscreen_target);
            }
        }
    }
}

#[derive(Resource)]
struct ForcedState(PetState);

#[derive(Resource)]
pub struct ForceTongue(pub Clip);

fn force_state(forced: Res<ForcedState>, mut pet: ResMut<Pet>) {
    if pet.state != forced.0 {
        pet.set(forced.0, f32::INFINITY);
    }
}

#[derive(Resource)]
struct Snap {
    dir: String,
    timer: f32,
    n: u32,
}

#[derive(Resource)]
struct Offscreen(Handle<Image>);

fn offscreen_target(
    mut commands: Commands,
    mut images: ResMut<Assets<Image>>,
    cams: Query<(Entity, Has<crate::game::GameCamera>), Or<(Added<crate::cat::PetCamera>, Added<crate::game::GameCamera>)>>,
    window: Single<&Window>,
) {
    for (cam, is_game) in &cams {
        // the game camera renders a 1080p frame; the pet camera matches its window
        let size = if is_game { UVec2::new(1920, 1080) } else { window.physical_size() };
        let img = images.add(Image::new_target_texture(size.x.max(64), size.y.max(64), TextureFormat::Bgra8UnormSrgb, None));
        commands.entity(cam).insert(RenderTarget::Image(img.clone().into()));
        commands.insert_resource(Offscreen(img));
    }
}

fn snap(mut commands: Commands, time: Res<Time>, mut snap: ResMut<Snap>, off: Option<Res<Offscreen>>) {
    snap.timer -= time.delta_secs();
    if snap.timer > 0.0 {
        return;
    }
    snap.timer = 2.5;
    let path = format!("{}/snap_{}.png", snap.dir, snap.n);
    snap.n += 1;
    let shot = match &off {
        Some(o) => Screenshot::image(o.0.clone()),
        None => Screenshot::primary_window(),
    };
    commands.spawn(shot).observe(save_to_disk(path));
}
