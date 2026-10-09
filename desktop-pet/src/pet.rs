//! Behaviour: what Muffin is doing, where the window is, and which clip plays.

use bevy::animation::RepeatAnimation;
use bevy::prelude::*;
use bevy::window::{Monitor, PrimaryMonitor, PrimaryWindow, WindowPosition};
use rand::Rng;

use crate::cat::{CatAnims, CatPlayer, CatRoot, Clip, ShadowBlob, VIEW_HEIGHT};
use crate::config::Config;

pub struct PetPlugin;

impl Plugin for PetPlugin {
    fn build(&self, app: &mut App) {
        app.insert_resource(Pet::default())
            .insert_resource(Placement::default())
            .add_systems(
                Update,
                (
                    place_window,
                    think,
                    walk.run_if(in_state_walk),
                    fall,
                    face_direction,
                    play_clip,
                    tongue_layer,
                    apply_window_position,
                )
                    .chain()
                    .run_if(in_state(crate::game::Mode::Pet)),
            );
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum PetState {
    Idle,
    Walk,
    Sit,
    Sleep,
    /// Enjoying a pat; returns to `resume` afterwards.
    Petted,
    Dragged,
    Falling,
}

#[derive(Resource)]
pub struct Pet {
    pub state: PetState,
    /// Seconds left in the current state (for timed states).
    timer: f32,
    /// +1 walking/looking right, -1 left.
    pub facing: f32,
    target_x: f32,
    fall_speed: f32,
    resume: PetState,
    /// Seconds since anyone interacted with the cat; long quiet periods make her sleepy.
    pub lonely: f32,
    clip: Option<Clip>,
    /// Set when a pat ends: she licks her lips afterwards.
    lick_soon: bool,
}

impl Default for Pet {
    fn default() -> Self {
        Self {
            state: PetState::Idle,
            timer: 3.0,
            facing: 1.0,
            target_x: 0.0,
            fall_speed: 0.0,
            resume: PetState::Idle,
            lonely: 0.0,
            clip: None,
            lick_soon: false,
        }
    }
}

impl Pet {
    pub fn set(&mut self, state: PetState, secs: f32) {
        self.state = state;
        self.timer = secs;
    }

    /// Left click on the cat.
    pub fn pat(&mut self) {
        self.lonely = 0.0;
        match self.state {
            PetState::Sleep => self.set(PetState::Sit, 6.0), // woken up, a bit groggy
            PetState::Dragged | PetState::Falling | PetState::Petted => {}
            s => {
                self.resume = if s == PetState::Walk { PetState::Idle } else { s };
                self.set(PetState::Petted, 2.0);
            }
        }
    }

    /// Right click: settle down (sit -> nap) or get up again.
    pub fn toggle_rest(&mut self) {
        self.lonely = 0.0;
        match self.state {
            PetState::Idle | PetState::Walk | PetState::Petted => self.set(PetState::Sit, 20.0),
            PetState::Sit => self.set(PetState::Sleep, 60.0),
            PetState::Sleep => self.set(PetState::Idle, 4.0),
            _ => {}
        }
    }

    /// Forget the current clip so the pet re-applies its animation after the game.
    pub fn reset_for_game(&mut self) {
        self.clip = None;
        self.lick_soon = false;
        self.lonely = 0.0;
    }

    pub fn start_drag(&mut self) {
        self.lonely = 0.0;
        self.set(PetState::Dragged, 0.0);
    }

    pub fn drop(&mut self) {
        self.fall_speed = 0.0;
        self.set(PetState::Falling, 0.0);
    }
}

/// Window placement in physical pixels.
#[derive(Resource, Default)]
pub struct Placement {
    pub ready: bool,
    /// Top-left of the window.
    pub pos: Vec2,
    pub size: Vec2,
    pub scale: f32,
    /// y of the window top when the cat stands on the floor.
    pub floor_y: f32,
    pub min_x: f32,
    pub max_x: f32,
    /// Physical pixels per metre at the cat.
    pub px_per_m: f32,
}

fn place_window(
    mut placement: ResMut<Placement>,
    mut pet: ResMut<Pet>,
    cfg: Res<Config>,
    monitors: Query<&Monitor, With<PrimaryMonitor>>,
    any_monitor: Query<&Monitor>,
    mut window: Single<&mut Window, With<PrimaryWindow>>,
) {
    if placement.ready {
        return;
    }
    let Some(monitor) = monitors.iter().next().or_else(|| any_monitor.iter().next()) else {
        return;
    };
    let scale = monitor.scale_factor as f32;
    let size = cfg.window_size() * scale;
    let origin = monitor.physical_position.as_vec2();
    let screen = Vec2::new(monitor.physical_width as f32, monitor.physical_height as f32);

    placement.scale = scale;
    placement.size = size;
    placement.floor_y = origin.y + screen.y - size.y - cfg.bottom_margin * scale;
    placement.min_x = origin.x - size.x * 0.15;
    placement.max_x = origin.x + screen.x - size.x * 0.85;
    placement.pos = Vec2::new(origin.x + screen.x * 0.7 - size.x * 0.5, placement.floor_y);
    placement.px_per_m = size.y / VIEW_HEIGHT;
    placement.ready = true;
    pet.target_x = placement.pos.x;

    window.position = WindowPosition::At(placement.pos.as_ivec2());
    window.visible = true;
}

fn in_state_walk(pet: Res<Pet>) -> bool {
    pet.state == PetState::Walk
}

/// Pick the next activity when the current one runs out.
fn think(time: Res<Time>, mut pet: ResMut<Pet>, placement: Res<Placement>) {
    if !placement.ready {
        return;
    }
    let dt = time.delta_secs();
    pet.lonely += dt;
    if matches!(pet.state, PetState::Dragged | PetState::Falling | PetState::Walk) {
        return;
    }
    pet.timer -= dt;
    if pet.timer > 0.0 {
        return;
    }

    let mut rng = rand::rng();
    let sleepy = (pet.lonely / 240.0).clamp(0.0, 0.6);
    match pet.state {
        PetState::Petted => {
            pet.lick_soon = true;
            let resume = pet.resume;
            let secs = match resume {
                PetState::Sit => rng.random_range(6.0..12.0),
                _ => rng.random_range(2.0..5.0),
            };
            pet.set(resume, secs);
        }
        PetState::Sleep => pet.set(PetState::Sit, rng.random_range(4.0..8.0)),
        PetState::Sit if rng.random::<f32>() < 0.25 + sleepy => {
            pet.set(PetState::Sleep, rng.random_range(30.0..90.0));
        }
        _ => {
            let roll: f32 = rng.random();
            if roll < 0.5 {
                // Wander somewhere along the floor.
                let span = placement.max_x - placement.min_x;
                let mut tx = rng.random_range(placement.min_x..placement.max_x);
                if (tx - placement.pos.x).abs() < span * 0.08 {
                    tx = placement.min_x + (tx - placement.min_x + span * 0.5) % span;
                }
                pet.target_x = tx;
                pet.facing = (tx - placement.pos.x).signum();
                pet.set(PetState::Walk, 0.0);
            } else if roll < 0.8 {
                pet.set(PetState::Sit, rng.random_range(8.0..18.0));
            } else {
                pet.set(PetState::Idle, rng.random_range(3.0..7.0));
            }
        }
    }
}

const WALK_SPEED_M: f32 = 0.24;

fn walk(time: Res<Time>, cfg: Res<Config>, mut pet: ResMut<Pet>, mut placement: ResMut<Placement>) {
    let step = WALK_SPEED_M * cfg.speed * placement.px_per_m * time.delta_secs();
    let dx = pet.target_x - placement.pos.x;
    if dx.abs() <= step {
        placement.pos.x = pet.target_x;
        let secs = rand::rng().random_range(2.0..5.0);
        pet.set(PetState::Idle, secs);
    } else {
        pet.facing = dx.signum();
        placement.pos.x += step * dx.signum();
    }
}

fn fall(time: Res<Time>, mut pet: ResMut<Pet>, mut placement: ResMut<Placement>) {
    if pet.state != PetState::Falling {
        return;
    }
    let g = 9.0 * placement.px_per_m;
    pet.fall_speed += g * time.delta_secs();
    placement.pos.y += pet.fall_speed * time.delta_secs();
    if placement.pos.y >= placement.floor_y {
        placement.pos.y = placement.floor_y;
        pet.fall_speed = 0.0;
        pet.set(PetState::Sit, 3.0);
    }
}

/// Turn the cat: profile toward the walking direction, mostly toward the viewer otherwise.
fn face_direction(
    time: Res<Time>,
    pet: Res<Pet>,
    mut root: Single<&mut Transform, With<CatRoot>>,
    mut blob: Single<&mut Visibility, With<ShadowBlob>>,
) {
    let yaw_deg = match pet.state {
        PetState::Walk => 68.0,
        PetState::Sleep => 35.0,
        PetState::Dragged | PetState::Falling => 15.0,
        _ => 22.0,
    } * pet.facing;
    let target = Quat::from_rotation_y(yaw_deg.to_radians());
    let k = 1.0 - (-5.0 * time.delta_secs()).exp();
    root.rotation = root.rotation.slerp(target, k);

    **blob = if matches!(pet.state, PetState::Dragged | PetState::Falling) {
        Visibility::Hidden
    } else {
        Visibility::Inherited
    };
}

fn play_clip(
    mut pet: ResMut<Pet>,
    anims: Option<Res<CatAnims>>,
    mut players: Query<(&mut AnimationPlayer, &mut AnimationTransitions), With<CatPlayer>>,
) {
    let Some(anims) = anims else { return };
    let want = match pet.state {
        PetState::Idle => Clip::Idle,
        PetState::Walk => Clip::Walk,
        PetState::Sit => Clip::Sit,
        PetState::Sleep => Clip::Sleep,
        PetState::Petted => Clip::Pet,
        PetState::Dragged | PetState::Falling => Clip::Dangle,
    };
    if pet.clip == Some(want) {
        return;
    }
    let Some(&node) = anims.nodes.get(&want) else { return };
    for (mut player, mut transitions) in &mut players {
        let active = transitions.play(&mut player, node, want.blend());
        if want.looping() {
            active.repeat();
        } else {
            active.set_repeat(RepeatAnimation::Never);
        }
        pet.clip = Some(want);
    }
}

/// Every so often (and right after being petted) Muffin licks her lips or does a "blep".
/// The tongue clips only animate the tongue bones, so they layer over the body clip.
fn tongue_layer(
    time: Res<Time>,
    mut pet: ResMut<Pet>,
    anims: Option<Res<CatAnims>>,
    mut players: Query<&mut AnimationPlayer, With<CatPlayer>>,
    mut next_in: Local<Option<f32>>,
    mut playing: Local<Option<AnimationNodeIndex>>,
    forced: Option<Res<crate::debug::ForceTongue>>,
) {
    let Some(anims) = anims else { return };
    let mut rng = rand::rng();
    let wait = next_in.unwrap_or_else(|| rng.random_range(6.0..14.0)) - time.delta_secs();
    *next_in = Some(wait);
    let calm = matches!(pet.state, PetState::Idle | PetState::Sit);

    for mut player in &mut players {
        if let Some(node) = *playing {
            if player.animation(node).is_none_or(|a| a.is_finished()) {
                player.stop(node);
                *playing = None;
            }
            continue;
        }
        let want = if let Some(f) = &forced {
            Some(f.0)
        } else if pet.lick_soon && calm {
            Some(Clip::Lick)
        } else if calm && wait <= 0.0 {
            Some(if rng.random::<f32>() < 0.6 { Clip::Lick } else { Clip::Blep })
        } else {
            None
        };
        if let Some(clip) = want {
            if let Some(&node) = anims.nodes.get(&clip) {
                player.start(node).set_repeat(RepeatAnimation::Never);
                *playing = Some(node);
            }
            pet.lick_soon = false;
            *next_in = Some(rng.random_range(8.0..20.0));
        }
    }
}

fn apply_window_position(
    placement: Res<Placement>,
    mut window: Single<&mut Window, With<PrimaryWindow>>,
) {
    if !placement.ready {
        return;
    }
    let want = placement.pos.round().as_ivec2();
    if window.position != WindowPosition::At(want) {
        window.position = WindowPosition::At(want);
    }
}
