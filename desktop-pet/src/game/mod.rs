//! Fullscreen night-walk game. Triple-click Muffin to enter, Esc to go back to the desktop.
//!
//! Three scenes built from primitives at real-world scale (Muffin is ~0.5 m long):
//! a shrine at night, Kyushu University's Ito campus, and a traditional shopping street.

mod kit;
mod scenes;
mod sky;

use bevy::animation::RepeatAnimation;
use bevy::camera::Exposure;
use bevy::core_pipeline::tonemapping::Tonemapping;
use bevy::input::mouse::{AccumulatedMouseMotion, AccumulatedMouseScroll};
use bevy::pbr::{DistanceFog, FogFalloff};
use bevy::post_process::bloom::Bloom;
use bevy::prelude::*;
use bevy::window::{CursorOptions, MonitorSelection, PrimaryWindow, WindowMode, WindowPosition};

use crate::cat::{CatAnims, CatPlayer, CatRoot, Clip, PetCamera, PetLight, ShadowBlob};
use crate::config::Config;
use crate::pet::{Pet, PetState, Placement};
use kit::{Firefly, Flicker, SignCam, Sway, SANS};

#[derive(States, Default, Clone, Copy, PartialEq, Eq, Hash, Debug)]
pub enum Mode {
    #[default]
    Pet,
    Game,
}

/// Everything spawned for the game; despawned when leaving it or switching scenes.
#[derive(Component)]
pub struct GameEntity;

#[derive(Clone, Debug)]
pub enum Obstacle {
    Circle(Vec2, f32),
    Rect(Vec2, Vec2),
    /// Oriented box in XZ centred at `center`, with local half-extents `half` rotated by `yaw` (Y-up).
    Obb { center: Vec2, half: Vec2, yaw: f32 },
}

#[derive(Clone, Debug, Default)]
pub struct SceneInfo {
    pub title: &'static str,
    pub spawn: Vec3,
    pub spawn_yaw: f32,
    pub bounds: (Vec2, Vec2),
    pub obstacles: Vec<Obstacle>,
    pub treats: Vec<Vec3>,
    pub sky: Color,
    pub fog: Color,
    pub fog_density: f32,
    pub ambient: (Color, f32),
    pub moon: (Vec3, Color, f32),
    pub moon_shadows: bool,
}

pub const SCENE_COUNT: usize = 3;

/// One optimised Poly Haven model (blender/scripts/10_game_props.py writes the manifest).
#[derive(serde::Deserialize, Clone, Debug)]
pub struct PropInfo {
    pub file: String,
    pub asset: String,
    /// width (x), height (y), depth (z) in metres
    pub size: [f32; 3],
    /// trunk / base radius used for circular collision
    pub foot: f32,
    /// local XZ centre of the ground-level trunk / base (important when canopy bbox is offset)
    #[serde(default)]
    pub foot_offset: [f32; 2],
    /// local XZ width and depth of the ground-level footprint for oriented box collision
    #[serde(default)]
    pub foot_box: [f32; 2],
    /// "circle" or "box"
    #[serde(default = "default_shape")]
    pub shape: String,
}

fn default_shape() -> String {
    "circle".into()
}

#[derive(Resource, Default)]
pub struct PropManifest {
    pub items: Vec<PropInfo>,
}

impl PropManifest {
    fn load() -> Self {
        let bytes = crate::scenery::file("polyhaven/props/manifest.json");
        Self { items: serde_json::from_slice(bytes).expect("embedded prop manifest is valid JSON") }
    }
}

#[derive(Resource)]
pub struct Game {
    pub scene: usize,
    info: SceneInfo,
    pos: Vec3,
    pub(crate) yaw: f32,
    vel: Vec2,
    vy: f32,
    sitting: bool,
    idle_for: f32,
    pub(crate) cam_yaw: f32,
    pub(crate) cam_pitch: f32,
    pub(crate) cam_dist: f32,
    found: usize,
    clip: Option<Clip>,
    lick: bool,
    toast: Option<(String, f32)>,
    rebuild: bool,
}

impl Default for Game {
    fn default() -> Self {
        Self {
            scene: 0,
            info: SceneInfo::default(),
            pos: Vec3::ZERO,
            yaw: 0.0,
            vel: Vec2::ZERO,
            vy: 0.0,
            sitting: false,
            idle_for: 0.0,
            cam_yaw: 0.0,
            cam_pitch: 0.28,
            cam_dist: 1.9,
            found: 0,
            clip: None,
            lick: false,
            toast: None,
            rebuild: false,
        }
    }
}

/// Saved desktop-pet settings restored when the game ends.
#[derive(Resource)]
struct Saved {
    ambient: GlobalAmbientLight,
}

#[derive(Component)]
pub struct GameCamera;
#[derive(Component)]
struct Treat {
    base: Vec3,
}
#[derive(Component)]
struct HudTitle;
#[derive(Component)]
struct HudCount;
#[derive(Component)]
struct HudToast;

pub struct GamePlugin;

impl Plugin for GamePlugin {
    fn build(&self, app: &mut App) {
        app.init_state::<Mode>()
            .insert_resource(Game::default())
            .insert_resource(PropManifest::load())
            .add_systems(OnEnter(Mode::Game), enter_game)
            .add_systems(OnExit(Mode::Game), exit_game)
            .add_systems(
                Update,
                (
                    rebuild_scene,
                    keys,
                    control_cat,
                    animate_cat,
                    follow_camera,
                    collect_treats,
                    ambience,
                    hud,
                )
                    .chain()
                    .run_if(in_state(Mode::Game)),
            )
            .add_systems(Update, (retire_sign_cameras, foliage_alpha.run_if(in_state(Mode::Game))));
        if std::env::var_os("MUFFIN_DEBUG_COLLIDERS").is_some() {
            app.add_systems(Update, draw_debug_colliders.run_if(in_state(Mode::Game)));
        }
    }
}

// ---------------------------------------------------------------------------- enter / exit

#[allow(clippy::too_many_arguments)]
fn enter_game(
    mut commands: Commands,
    mut game: ResMut<Game>,
    mut window: Single<(&mut Window, &mut CursorOptions), With<PrimaryWindow>>,
    mut pet_cam: Query<&mut Camera, With<PetCamera>>,
    mut pet_lights: Query<(&mut DirectionalLight, &PetLight)>,
    ambient: Res<GlobalAmbientLight>,
    mut pet: ResMut<Pet>,
    mut images: ResMut<Assets<Image>>,
) {
    let (win, cursor) = &mut *window;
    win.mode = WindowMode::BorderlessFullscreen(MonitorSelection::Current);
    win.decorations = false;
    cursor.hit_test = true;
    for mut cam in &mut pet_cam {
        cam.is_active = false;
    }
    for (mut light, _) in &mut pet_lights {
        light.illuminance = 0.0;
    }
    commands.insert_resource(Saved { ambient: ambient.clone() });
    pet.reset_for_game();

    let night = crate::env::cubemap(&mut images, crate::env::Env::Night);
    let cam_id = commands.spawn((
        GameCamera,
        GameEntity,
        Camera3d::default(),
        Camera { clear_color: ClearColorConfig::Custom(Color::BLACK), order: 0, ..default() },
        Projection::Perspective(PerspectiveProjection { fov: 52f32.to_radians(), near: 0.03, far: 600.0, ..default() }),
        Tonemapping::TonyMcMapface,
        Exposure { ev100: 5.0 },
        Msaa::Sample4,
        DistanceFog::default(),
        bevy::light::GeneratedEnvironmentMapLight { environment_map: night, intensity: 25.0, ..default() },
        Transform::from_xyz(0.0, 1.0, 3.0),
    )).id();
    commands.entity(cam_id).insert(Bloom::NATURAL);
    game.found = 0;
    game.rebuild = true;
    game.toast = Some(("Muffin の夜さんぽ · Esc でデスクトップに戻る".into(), 4.0));
}

#[allow(clippy::too_many_arguments)]
fn exit_game(
    mut commands: Commands,
    entities: Query<Entity, With<GameEntity>>,
    mut window: Single<(&mut Window, &mut CursorOptions), With<PrimaryWindow>>,
    mut pet_cam: Query<&mut Camera, With<PetCamera>>,
    mut pet_lights: Query<(&mut DirectionalLight, &PetLight)>,
    saved: Option<Res<Saved>>,
    mut root: Single<&mut Transform, (With<CatRoot>, Without<ShadowBlob>)>,
    mut blob: Single<&mut Transform, (With<ShadowBlob>, Without<CatRoot>)>,
    cfg: Res<Config>,
    placement: Res<Placement>,
    mut pet: ResMut<Pet>,
    mut game: ResMut<Game>,
) {
    for e in &entities {
        commands.entity(e).despawn();
    }
    let (win, _) = &mut *window;
    win.mode = WindowMode::Windowed;
    let size = cfg.window_size();
    win.resolution.set(size.x, size.y);
    win.position = WindowPosition::At(placement.pos.round().as_ivec2());
    for mut cam in &mut pet_cam {
        cam.is_active = true;
    }
    for (mut light, saved) in &mut pet_lights {
        light.illuminance = saved.0;
    }
    if let Some(saved) = saved {
        commands.insert_resource(saved.ambient.clone());
    }
    **root = Transform::default();
    blob.translation = Vec3::new(0.0, 0.002, 0.0);
    pet.set(PetState::Sit, 6.0);
    game.clip = None;
}

// ---------------------------------------------------------------------------- scenes

#[allow(clippy::too_many_arguments)]
fn rebuild_scene(
    mut commands: Commands,
    mut game: ResMut<Game>,
    old: Query<Entity, (With<GameEntity>, Without<GameCamera>)>,
    mut camera: Single<(Entity, &mut Camera, &mut DistanceFog), With<GameCamera>>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut mats: ResMut<Assets<StandardMaterial>>,
    mut images: ResMut<Assets<Image>>,
    assets: Res<AssetServer>,
    props: Res<PropManifest>,
) {
    if !game.rebuild {
        return;
    }
    game.rebuild = false;
    for e in &old {
        commands.entity(e).despawn();
    }
    let info = scenes::build(game.scene, &mut commands, &assets, &props, &mut meshes, &mut mats, &mut images);

    let (cam_entity, cam, fog) = &mut *camera;
    let cam_entity = *cam_entity;
    cam.clear_color = ClearColorConfig::Custom(info.sky);
    fog.color = info.fog;
    fog.falloff = FogFalloff::ExponentialSquared { density: info.fog_density };
    commands.insert_resource(GlobalAmbientLight { color: info.ambient.0, brightness: info.ambient.1, ..default() });
    commands.spawn((
        DirectionalLight { color: info.moon.1, illuminance: info.moon.2, shadow_maps_enabled: info.moon_shadows, ..default() },
        // short shadow range around the cat: two cascades are plenty for a night walk
        bevy::light::CascadeShadowConfigBuilder {
            num_cascades: 2,
            first_cascade_far_bound: 7.0,
            maximum_distance: 28.0,
            ..default()
        }
        .build(),
        Transform::from_translation(info.moon.0.normalize() * 30.0).looking_at(Vec3::ZERO, Vec3::Y),
        GameEntity,
    ));

    // treats: little dried fish
    let fish_mesh = meshes.add(Capsule3d::new(0.025, 0.09).mesh().longitudes(16).latitudes(8));
    let tail_mesh = meshes.add(Cone::new(0.03, 0.045).mesh().resolution(10));
    let fish_mat = mats.add(StandardMaterial {
        base_color: Color::srgb(0.75, 0.62, 0.42),
        emissive: LinearRgba::rgb(3.0, 2.2, 1.0),
        metallic: 0.3,
        perceptual_roughness: 0.35,
        ..default()
    });
    for &p in &info.treats {
        commands
            .spawn((
                Treat { base: p },
                Transform::from_translation(p),
                Visibility::default(),
                GameEntity,
            ))
            .with_children(|c| {
                c.spawn((
                    Mesh3d(fish_mesh.clone()),
                    MeshMaterial3d(fish_mat.clone()),
                    Transform::from_rotation(Quat::from_rotation_z(std::f32::consts::FRAC_PI_2)),
                ));
                c.spawn((
                    Mesh3d(tail_mesh.clone()),
                    MeshMaterial3d(fish_mat.clone()),
                    Transform::from_xyz(0.085, 0.0, 0.0).with_rotation(Quat::from_rotation_z(std::f32::consts::FRAC_PI_2)),
                ));
            });
    }

    spawn_hud(&mut commands, &info, 0, cam_entity);
    game.pos = info.spawn;
    game.yaw = info.spawn_yaw;
    game.cam_yaw = info.spawn_yaw + std::f32::consts::PI; // camera behind the cat
    game.vel = Vec2::ZERO;
    game.vy = 0.0;
    game.sitting = false;
    game.found = 0;
    game.toast = Some((info.title.to_string(), 3.5));
    game.info = info;
}

fn spawn_hud(commands: &mut Commands, info: &SceneInfo, found: usize, camera: Entity) {
    let font = |px: f32| TextFont { font: FontSource::Families(SANS.into()), font_size: FontSize::Px(px), ..default() };
    commands
        .spawn((
            Node { width: percent(100), height: percent(100), flex_direction: FlexDirection::Column, justify_content: JustifyContent::SpaceBetween, padding: UiRect::all(px(22)), ..default() },
            UiTargetCamera(camera),
            GameEntity,
        ))
        .with_children(|root| {
            root.spawn(Node { justify_content: JustifyContent::SpaceBetween, ..default() }).with_children(|top| {
                top.spawn((Text::new(info.title), font(26.0), TextColor(Color::srgb(1.0, 0.93, 0.8)), HudTitle));
                top.spawn((
                    Text::new(format!("煮干し {found} / {}", info.treats.len())),
                    font(24.0),
                    TextColor(Color::srgb(1.0, 0.85, 0.55)),
                    HudCount,
                ));
            });
            root.spawn((
                Node { align_self: AlignSelf::Center, ..default() },
                Text::new(""),
                font(34.0),
                TextColor(Color::srgba(1.0, 0.97, 0.9, 0.0)),
                HudToast,
            ));
            root.spawn((
                Text::new("WASD・矢印 移動 · Shift ダッシュ · Space ジャンプ · E おすわり · L ぺろぺろ · ドラッグ 視点 · ホイール ズーム · 1/2/3・Tab シーン切替 · Esc 戻る"),
                font(16.0),
                TextColor(Color::srgba(1.0, 1.0, 1.0, 0.7)),
            ));
        });
}

// ---------------------------------------------------------------------------- input / movement

fn keys(keys: Res<ButtonInput<KeyCode>>, mut game: ResMut<Game>, mut next: ResMut<NextState<Mode>>) {
    if keys.just_pressed(KeyCode::Escape) {
        next.set(Mode::Pet);
        return;
    }
    let pick = [(KeyCode::Digit1, 0), (KeyCode::Digit2, 1), (KeyCode::Digit3, 2)]
        .into_iter()
        .find(|(k, _)| keys.just_pressed(*k))
        .map(|(_, i)| i)
        .or_else(|| keys.just_pressed(KeyCode::Tab).then(|| (game.scene + 1) % SCENE_COUNT));
    if let Some(i) = pick {
        game.scene = i;
        game.rebuild = true;
    }
    if keys.just_pressed(KeyCode::KeyE) {
        game.sitting = !game.sitting;
        game.idle_for = 0.0;
    }
    if keys.just_pressed(KeyCode::KeyL) {
        game.lick = true;
    }
}

const WALK: f32 = 0.75;
const RUN: f32 = 2.3;
const CAT_R: f32 = 0.2;

fn control_cat(
    time: Res<Time>,
    keys: Res<ButtonInput<KeyCode>>,
    mut game: ResMut<Game>,
    mut root: Single<&mut Transform, (With<CatRoot>, Without<ShadowBlob>)>,
    mut blob: Single<&mut Transform, (With<ShadowBlob>, Without<CatRoot>)>,
) {
    let dt = time.delta_secs().min(0.05);
    let mut input = Vec2::ZERO;
    if keys.any_pressed([KeyCode::KeyW, KeyCode::ArrowUp]) { input.y += 1.0; }
    if keys.any_pressed([KeyCode::KeyS, KeyCode::ArrowDown]) { input.y -= 1.0; }
    if keys.any_pressed([KeyCode::KeyA, KeyCode::ArrowLeft]) { input.x -= 1.0; }
    if keys.any_pressed([KeyCode::KeyD, KeyCode::ArrowRight]) { input.x += 1.0; }
    let run = keys.any_pressed([KeyCode::ShiftLeft, KeyCode::ShiftRight]);

    // camera-relative: camera looks along -forward(yaw)
    let fwd = Vec2::new(-game.cam_yaw.sin(), -game.cam_yaw.cos());
    let right = Vec2::new(-fwd.y, fwd.x);
    let dir = (fwd * input.y + right * input.x).normalize_or_zero();
    let target = dir * if run { RUN } else { WALK };
    let k = 1.0 - (-8.0 * dt).exp();
    game.vel = game.vel.lerp(target, k);
    if dir != Vec2::ZERO {
        game.sitting = false;
        game.idle_for = 0.0;
        let want = dir.x.atan2(dir.y);
        let d = (want - game.yaw + std::f32::consts::PI).rem_euclid(std::f32::consts::TAU) - std::f32::consts::PI;
        game.yaw += d * (1.0 - (-10.0 * dt).exp());
    } else {
        game.idle_for += dt;
    }

    let p = resolve_obstacles(Vec2::new(game.pos.x, game.pos.z) + game.vel * dt, &game.info.obstacles, game.info.bounds);

    if keys.just_pressed(KeyCode::Space) && game.pos.y <= 0.001 {
        game.vy = 2.6;
        game.sitting = false;
    }
    game.vy -= 9.8 * dt;
    let y = (game.pos.y + game.vy * dt).max(0.0);
    if y == 0.0 {
        game.vy = 0.0;
    }
    game.pos = Vec3::new(p.x, y, p.y);

    root.translation = game.pos;
    root.rotation = Quat::from_rotation_y(game.yaw);
    blob.translation = Vec3::new(p.x, 0.01, p.y);
    blob.scale = Vec3::splat((1.0 - game.pos.y * 1.5).clamp(0.4, 1.0));
}

fn animate_cat(
    mut game: ResMut<Game>,
    anims: Option<Res<CatAnims>>,
    mut players: Query<(&mut AnimationPlayer, &mut AnimationTransitions), With<CatPlayer>>,
    mut lick_node: Local<Option<AnimationNodeIndex>>,
) {
    let Some(anims) = anims else { return };
    let speed = game.vel.length();
    let want = if game.pos.y > 0.02 {
        Clip::Walk
    } else if speed > 0.08 {
        Clip::Walk
    } else if game.sitting || game.idle_for > 12.0 {
        if game.idle_for > 45.0 { Clip::Sleep } else { Clip::Sit }
    } else {
        Clip::Idle
    };
    for (mut player, mut transitions) in &mut players {
        if game.clip != Some(want) {
            if let Some(&node) = anims.nodes.get(&want) {
                transitions.play(&mut player, node, want.blend()).repeat();
            }
            game.clip = Some(want);
        }
        if want == Clip::Walk {
            if let Some(node) = anims.nodes.get(&Clip::Walk) {
                if let Some(a) = player.animation_mut(*node) {
                    // walk cycle covers ~0.45 m per second at speed 1
                    a.set_speed((speed / 0.45).clamp(0.6, 3.2));
                }
            }
        }
        if let Some(node) = *lick_node {
            if player.animation(node).is_none_or(|a| a.is_finished()) {
                player.stop(node);
                *lick_node = None;
            }
        } else if game.lick {
            if let Some(&node) = anims.nodes.get(&Clip::Lick) {
                player.start(node).set_repeat(RepeatAnimation::Never);
                *lick_node = Some(node);
            }
        }
    }
    game.lick = false;
}

fn follow_camera(
    time: Res<Time>,
    buttons: Res<ButtonInput<MouseButton>>,
    motion: Res<AccumulatedMouseMotion>,
    scroll: Res<AccumulatedMouseScroll>,
    mut game: ResMut<Game>,
    mut cam: Single<&mut Transform, With<GameCamera>>,
) {
    if buttons.pressed(MouseButton::Left) || buttons.pressed(MouseButton::Right) {
        game.cam_yaw -= motion.delta.x * 0.005;
        game.cam_pitch = (game.cam_pitch + motion.delta.y * 0.004).clamp(-0.05, 1.2);
    }
    game.cam_dist = (game.cam_dist * (1.0 - scroll.delta.y * 0.08)).clamp(0.8, 6.0);
    let target = game.pos + Vec3::Y * 0.28;
    let offset = Vec3::new(
        game.cam_yaw.sin() * game.cam_pitch.cos(),
        game.cam_pitch.sin(),
        game.cam_yaw.cos() * game.cam_pitch.cos(),
    ) * game.cam_dist;
    let eye = target + offset;
    let eye = Vec3::new(eye.x, eye.y.max(0.12), eye.z);
    let k = 1.0 - (-10.0 * time.delta_secs()).exp();
    cam.translation = cam.translation.lerp(eye, k);
    cam.look_at(target, Vec3::Y);
}

fn collect_treats(
    mut commands: Commands,
    time: Res<Time>,
    mut game: ResMut<Game>,
    mut treats: Query<(Entity, &Treat, &mut Transform)>,
) {
    let t = time.elapsed_secs();
    for (e, treat, mut tf) in &mut treats {
        tf.translation = treat.base + Vec3::Y * (0.06 + 0.04 * (t * 2.0 + treat.base.x).sin());
        tf.rotation = Quat::from_rotation_y(t * 1.5 + treat.base.z);
        let d = Vec2::new(treat.base.x - game.pos.x, treat.base.z - game.pos.z).length();
        if d < 0.35 && game.pos.y < 0.3 {
            commands.entity(e).despawn();
            game.found += 1;
            game.lick = true;
            let total = game.info.treats.len();
            game.toast = Some(if game.found == total {
                ("煮干しを全部見つけた！Muffin はおなかいっぱい ♪".into(), 4.0)
            } else {
                (format!("煮干しを見つけた！({}/{})", game.found, total), 1.6)
            });
        }
    }
}

fn ambience(
    time: Res<Time>,
    mut lights: Query<(&mut PointLight, &Flicker)>,
    mut flies: Query<(&mut Transform, &Firefly), Without<Sway>>,
    mut sway: Query<(&mut Transform, &Sway), Without<Firefly>>,
    mut boards: Query<&mut Transform, (With<sky::Billboard>, Without<Firefly>, Without<Sway>, Without<GameCamera>)>,
    cam: Single<&Transform, (With<GameCamera>, Without<Firefly>, Without<Sway>)>,
) {
    for mut tf in &mut boards {
        let eye = cam.translation;
        tf.look_at(eye, Vec3::Y);
    }
    let t = time.elapsed_secs();
    for (mut l, f) in &mut lights {
        // slow, gentle candle breathing (fast modulation read as flashing)
        let n = (t * 1.3 + f.phase).sin() * 0.6 + (t * 2.7 + f.phase * 1.7).sin() * 0.4;
        l.intensity = f.base * (1.0 + 0.05 * n);
    }
    for (mut tf, f) in &mut flies {
        let p = f.phase;
        tf.translation = f.origin + Vec3::new((t * 0.4 + p).sin() * 0.8, (t * 0.7 + p * 2.0).sin() * 0.25, (t * 0.33 + p * 3.0).cos() * 0.8);
        let blink = ((t * 1.3 + p).sin() * 0.5 + 0.5).powf(3.0);
        tf.scale = Vec3::splat(0.3 + 1.2 * blink);
    }
    for (mut tf, s) in &mut sway {
        tf.rotation = s.base * Quat::from_rotation_z(0.05 * (t * 1.1 + s.phase).sin());
    }
}

fn hud(
    time: Res<Time>,
    mut game: ResMut<Game>,
    mut count: Query<&mut Text, (With<HudCount>, Without<HudToast>)>,
    mut toast: Query<(&mut Text, &mut TextColor), (With<HudToast>, Without<HudCount>)>,
) {
    for mut t in &mut count {
        let s = format!("煮干し {} / {}", game.found, game.info.treats.len());
        if t.0 != s {
            t.0 = s;
        }
    }
    let dt = time.delta_secs();
    let mut done = false;
    if let Some((msg, left)) = game.toast.as_mut() {
        *left -= dt;
        for (mut t, mut c) in &mut toast {
            if t.0 != *msg {
                t.0 = msg.clone();
            }
            c.0 = c.0.with_alpha((*left).clamp(0.0, 1.0));
        }
        done = *left <= 0.0;
    }
    if done {
        game.toast = None;
    }
}

/// Scanned foliage comes in alpha-blended; alpha-testing sorts correctly and keeps leaves crisp.
fn foliage_alpha(
    added: Query<&MeshMaterial3d<StandardMaterial>, Added<MeshMaterial3d<StandardMaterial>>>,
    mut mats: ResMut<Assets<StandardMaterial>>,
) {
    for handle in &added {
        if let Some(mut m) = mats.get_mut(&handle.0) {
            if matches!(m.alpha_mode, AlphaMode::Blend) && m.base_color_texture.is_some() {
                m.alpha_mode = AlphaMode::Mask(0.45);
                m.double_sided = true;
                m.cull_mode = None;
            }
        }
    }
}

/// Sign textures only need a handful of frames to render; then their cameras go idle.
fn retire_sign_cameras(mut cams: Query<(&mut Camera, &mut SignCam)>) {
    for (mut cam, mut left) in &mut cams {
        if left.0 == 0 {
            if cam.is_active {
                cam.is_active = false;
            }
        } else {
            left.0 -= 1;
        }
    }
}

fn push_out_box(local: Vec2, half: Vec2, r: f32) -> Vec2 {
    let clamped = local.clamp(-half, half);
    let d = local - clamped;
    let d2 = d.length_squared();
    if d2 > 0.0 {
        if d2 < r * r {
            return clamped + d * (r / d2.sqrt());
        }
        return local;
    }
    let dx = half.x - local.x.abs();
    let dz = half.y - local.y.abs();
    if dx < dz {
        Vec2::new(if local.x >= 0.0 { half.x + r } else { -half.x - r }, local.y)
    } else {
        Vec2::new(local.x, if local.y >= 0.0 { half.y + r } else { -half.y - r })
    }
}

pub(crate) fn point_hits_obstacle(p: Vec2, ob: &Obstacle, r: f32) -> bool {
    match *ob {
        Obstacle::Circle(c, rad) => (p - c).length_squared() < (rad + r) * (rad + r),
        Obstacle::Rect(lo, hi) => {
            let center = (lo + hi) * 0.5;
            let half = (hi - lo) * 0.5;
            let local = p - center;
            let d = local - local.clamp(-half, half);
            d.length_squared() < r * r
        }
        Obstacle::Obb { center, half, yaw } => {
            let rel = p - center;
            let (s, c) = yaw.sin_cos();
            let local = Vec2::new(rel.x * c - rel.y * s, rel.x * s + rel.y * c);
            let d = local - local.clamp(-half, half);
            d.length_squared() < r * r
        }
    }
}

fn resolve_obstacles(mut p: Vec2, obstacles: &[Obstacle], bounds: (Vec2, Vec2)) -> Vec2 {
    let (blo, bhi) = bounds;
    for _ in 0..3 {
        for ob in obstacles {
            match *ob {
                Obstacle::Circle(c, r) => {
                    let d = p - c;
                    let min = r + CAT_R;
                    if d.length_squared() < min * min {
                        p = c + d.normalize_or(Vec2::X) * min;
                    }
                }
                Obstacle::Rect(lo, hi) => {
                    let center = (lo + hi) * 0.5;
                    let half = (hi - lo) * 0.5;
                    p = center + push_out_box(p - center, half, CAT_R);
                }
                Obstacle::Obb { center, half, yaw } => {
                    let rel = p - center;
                    let (s, c) = yaw.sin_cos();
                    // R_y(-yaw) * (rel.x, 0, rel.y)
                    let local = Vec2::new(rel.x * c - rel.y * s, rel.x * s + rel.y * c);
                    let pushed = push_out_box(local, half, CAT_R);
                    // R_y(+yaw) * (pushed.x, 0, pushed.y)
                    p = center + Vec2::new(pushed.x * c + pushed.y * s, -pushed.x * s + pushed.y * c);
                }
            }
        }
        p = p.clamp(blo, bhi);
    }
    p
}

fn draw_debug_colliders(mut gizmos: Gizmos, game: Res<Game>) {
    let y = 0.08;
    let col_circle = Color::srgb(0.1, 1.0, 0.35);
    let col_rect = Color::srgb(0.15, 0.85, 1.0);
    let col_obb = Color::srgb(1.0, 0.75, 0.15);
    let col_bounds = Color::srgb(1.0, 0.25, 0.4);
    for ob in &game.info.obstacles {
        match *ob {
            Obstacle::Circle(c, r) => {
                gizmos.circle(
                    Isometry3d::new(Vec3::new(c.x, y, c.y), Quat::from_rotation_x(std::f32::consts::FRAC_PI_2)),
                    r,
                    col_circle,
                );
            }
            Obstacle::Rect(lo, hi) => {
                let pts = [
                    Vec3::new(lo.x, y, lo.y),
                    Vec3::new(hi.x, y, lo.y),
                    Vec3::new(hi.x, y, hi.y),
                    Vec3::new(lo.x, y, hi.y),
                    Vec3::new(lo.x, y, lo.y),
                ];
                gizmos.linestrip(pts, col_rect);
            }
            Obstacle::Obb { center, half, yaw } => {
                let (s, c) = yaw.sin_cos();
                let to_w = |lx: f32, lz: f32| {
                    Vec3::new(center.x + lx * c + lz * s, y, center.y - lx * s + lz * c)
                };
                let pts = [
                    to_w(-half.x, -half.y),
                    to_w(half.x, -half.y),
                    to_w(half.x, half.y),
                    to_w(-half.x, half.y),
                    to_w(-half.x, -half.y),
                ];
                gizmos.linestrip(pts, col_obb);
            }
        }
    }
    let (blo, bhi) = game.info.bounds;
    gizmos.linestrip(
        [
            Vec3::new(blo.x, y + 0.03, blo.y),
            Vec3::new(bhi.x, y + 0.03, blo.y),
            Vec3::new(bhi.x, y + 0.03, bhi.y),
            Vec3::new(blo.x, y + 0.03, bhi.y),
            Vec3::new(blo.x, y + 0.03, blo.y),
        ],
        col_bounds,
    );
}

