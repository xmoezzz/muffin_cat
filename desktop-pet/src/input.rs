//! Mouse handling: click-through outside the cat, petting, dragging, right-click to rest.
//!
//! On macOS and Windows the global cursor is polled every frame so the window can stay
//! click-through (`hit_test = false`) everywhere except over the cat itself. X11 cannot toggle
//! hit-testing, so on Linux the whole (small) window captures the mouse instead.

use bevy::prelude::*;
use bevy::window::{CursorOptions, PrimaryWindow};

use crate::cat::{HitSphere, PetCamera};
use crate::game::Mode;
use crate::pet::{Pet, PetState, Placement};

pub struct InputPlugin;

impl Plugin for InputPlugin {
    fn build(&self, app: &mut App) {
        app.insert_resource(CursorInfo::default())
            .insert_resource(Press::default())
            .add_systems(PreUpdate, track_cursor.run_if(in_state(Mode::Pet)))
            .add_systems(Update, (mouse_actions, quit_keys).run_if(in_state(Mode::Pet)))
            .add_systems(PostUpdate, update_hit_test.run_if(in_state(Mode::Pet)));
    }
}

/// Cursor relative to the window, in logical px (may lie outside the window).
#[derive(Resource, Default)]
pub struct CursorInfo {
    pub local: Option<Vec2>,
    /// Global cursor in physical px, when the platform can tell us.
    pub global: Option<Vec2>,
    pub over_cat: bool,
}

#[derive(Resource, Default)]
struct Press {
    active: bool,
    dragging: bool,
    /// Global cursor at press (physical px).
    start: Vec2,
    /// Cursor minus window top-left at press (physical px).
    grab: Vec2,
}

#[cfg(any(target_os = "macos", target_os = "windows"))]
fn global_cursor(scale: f32) -> Option<Vec2> {
    use mouse_position::mouse_position::Mouse;
    match Mouse::get_mouse_position() {
        // macOS reports points (logical), Windows reports physical pixels.
        Mouse::Position { x, y } => {
            let p = Vec2::new(x as f32, y as f32);
            Some(if cfg!(target_os = "macos") { p * scale } else { p })
        }
        Mouse::Error => None,
    }
}

#[cfg(not(any(target_os = "macos", target_os = "windows")))]
fn global_cursor(_scale: f32) -> Option<Vec2> {
    None
}

fn track_cursor(
    mut info: ResMut<CursorInfo>,
    placement: Res<Placement>,
    window: Single<&Window, With<PrimaryWindow>>,
    camera: Single<(&Camera, &GlobalTransform), With<PetCamera>>,
    spheres: Query<(&GlobalTransform, &HitSphere)>,
) {
    if !placement.ready {
        return;
    }
    let scale = placement.scale;
    info.global = global_cursor(scale);
    info.local = match info.global {
        Some(g) => Some((g - placement.pos) / scale),
        None => window.cursor_position(),
    };

    let (cam, cam_gt) = *camera;
    let cam_up = cam_gt.up();
    info.over_cat = info.local.is_some_and(|p| {
        let inside = p.x >= 0.0 && p.y >= 0.0 && p.x <= window.width() && p.y <= window.height();
        inside
            && spheres.iter().any(|(gt, sphere)| {
                let c = gt.translation();
                let (Ok(sc), Ok(edge)) = (
                    cam.world_to_viewport(cam_gt, c),
                    cam.world_to_viewport(cam_gt, c + cam_up * sphere.0),
                ) else {
                    return false;
                };
                sc.distance(p) <= sc.distance(edge)
            })
    });
}

fn mouse_actions(
    buttons: Res<ButtonInput<MouseButton>>,
    info: Res<CursorInfo>,
    window: Single<&Window, With<PrimaryWindow>>,
    mut press: ResMut<Press>,
    mut pet: ResMut<Pet>,
    mut placement: ResMut<Placement>,
    time: Res<Time>,
    mut clicks: Local<Vec<f32>>,
    mut next: ResMut<NextState<Mode>>,
) {
    if !placement.ready {
        return;
    }
    let scale = placement.scale;
    // Global position if available, else reconstruct it from the window-local cursor.
    let cursor_global = info
        .global
        .or_else(|| window.cursor_position().map(|p| placement.pos + p * scale));

    if buttons.just_pressed(MouseButton::Left) && info.over_cat {
        if let Some(g) = cursor_global {
            *press = Press { active: true, dragging: false, start: g, grab: g - placement.pos };
        }
    }

    if press.active {
        if let Some(g) = cursor_global {
            if !press.dragging && g.distance(press.start) > 6.0 * scale {
                press.dragging = true;
                pet.start_drag();
            }
            if press.dragging {
                // Hold Muffin by the scruff: the grab point follows the cursor.
                placement.pos = g - press.grab;
            }
        }
        if buttons.just_released(MouseButton::Left) {
            if press.dragging {
                pet.drop();
            } else {
                pet.pat();
                // three quick clicks on Muffin: off to the fullscreen night walk
                let now = time.elapsed_secs();
                clicks.retain(|t| now - *t < 0.9);
                clicks.push(now);
                if clicks.len() >= 3 {
                    clicks.clear();
                    next.set(Mode::Game);
                }
            }
            press.active = false;
            press.dragging = false;
        }
    }

    if buttons.just_pressed(MouseButton::Right) && info.over_cat {
        pet.toggle_rest();
    }
}

fn update_hit_test(
    info: Res<CursorInfo>,
    press: Res<Press>,
    pet: Res<Pet>,
    mut cursor: Single<&mut CursorOptions, With<PrimaryWindow>>,
) {
    if cfg!(not(any(target_os = "macos", target_os = "windows"))) {
        return;
    }
    let want = info.over_cat || press.active || pet.state == PetState::Dragged;
    if cursor.hit_test != want {
        cursor.hit_test = want;
    }
}

fn quit_keys(keys: Res<ButtonInput<KeyCode>>, mut exit: MessageWriter<AppExit>) {
    if keys.any_just_pressed([KeyCode::Escape, KeyCode::KeyQ]) {
        exit.write(AppExit::Success);
    }
}
