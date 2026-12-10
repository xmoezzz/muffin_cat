//! Loading Muffin, the camera/lights, and per-bone hooks (head look-at, hit-test anchors).

use std::collections::HashMap;
use std::time::Duration;

use bevy::app::AnimationSystems;
use bevy::asset::RenderAssetUsages;
use bevy::camera::visibility::NoFrustumCulling;
use bevy::gltf::{Gltf, GltfMaterialName};
use bevy::light::NotShadowCaster;
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};
use bevy::transform::TransformSystems;
use bevy::world_serialization::WorldInstanceReady;

use crate::config::Config;
use crate::input::CursorInfo;
use crate::pet::{Pet, PetState};

pub const EMBEDDED_MODEL: &str = "embedded://muffin.glb";

/// Camera framing: the view spans `VIEW_HEIGHT` metres vertically at the cat.
pub const VIEW_HEIGHT: f32 = 0.74;
pub const CAMERA_FOV: f32 = 24.0_f32.to_radians();
/// Bottom of the view sits this far below the cat's floor (y = 0).
const FLOOR_MARGIN: f32 = 0.05;

pub struct CatPlugin;

impl Plugin for CatPlugin {
    fn build(&self, app: &mut App) {
        app.insert_resource(GlobalAmbientLight {
            color: Color::srgb(1.0, 0.96, 0.92),
            brightness: 300.0,
            ..default()
        })
        .add_systems(Startup, setup)
        .add_systems(Update, spawn_cat_when_loaded.run_if(not(resource_exists::<CatAnims>)))
        .add_systems(Update, pupils)
        .add_systems(
            PostUpdate,
            look_at_cursor
                .run_if(in_state(crate::game::Mode::Pet))
                .after(AnimationSystems)
                .before(TransformSystems::Propagate),
        );
    }
}

pub fn embed_model(app: &mut App) {
    use bevy::asset::io::embedded::EmbeddedAssetRegistry;
    use std::path::{Path, PathBuf};
    app.world_mut()
        .resource_mut::<EmbeddedAssetRegistry>()
        .insert_asset(
            PathBuf::from("muffin.glb"),
            Path::new("muffin.glb"),
            include_bytes!("../assets/muffin.glb").as_slice(),
        );
    // night-walk scenery (Poly Haven textures + optimised props), see build.rs
    let registry = app.world_mut().resource_mut::<EmbeddedAssetRegistry>();
    for (path, bytes) in crate::scenery::SCENERY {
        registry.insert_asset(PathBuf::from(path), Path::new(path), *bytes);
    }
}

/// Every clip exported from Blender (`blender/scripts/07_anim.py`).
#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
pub enum Clip {
    Idle,
    Walk,
    Sit,
    Sleep,
    Pet,
    Dangle,
    /// Tongue-only layers, played on top of whatever the body is doing.
    Lick,
    Blep,
}

impl Clip {
    pub const ALL: [Clip; 8] = [
        Clip::Idle, Clip::Walk, Clip::Sit, Clip::Sleep, Clip::Pet, Clip::Dangle, Clip::Lick, Clip::Blep,
    ];

    fn gltf_name(self) -> &'static str {
        match self {
            Clip::Idle => "idle",
            Clip::Walk => "walk",
            Clip::Sit => "sit",
            Clip::Sleep => "sleep",
            Clip::Pet => "pet",
            Clip::Dangle => "dangle",
            Clip::Lick => "lick",
            Clip::Blep => "blep",
        }
    }

    pub fn looping(self) -> bool {
        !matches!(self, Clip::Pet | Clip::Lick | Clip::Blep)
    }

    pub fn blend(self) -> Duration {
        Duration::from_millis(match self {
            Clip::Walk => 250,
            Clip::Dangle => 180,
            Clip::Sleep | Clip::Sit => 600,
            _ => 400,
        })
    }
}

#[derive(Resource)]
struct CatGltf(Handle<Gltf>);

#[derive(Resource)]
pub struct CatAnims {
    pub graph: Handle<AnimationGraph>,
    pub nodes: HashMap<Clip, AnimationNodeIndex>,
}

/// The entity we yaw to face left/right; the glTF scene hangs below it.
#[derive(Component)]
pub struct CatRoot;

#[derive(Component)]
pub struct PetCamera;

#[derive(Component)]
pub struct ShadowBlob;

/// Desktop-pet light with its normal illuminance (the game dims these while it runs).
#[derive(Component)]
pub struct PetLight(pub f32);

#[derive(Component)]
pub struct HeadBone;

/// Bones used as hit-test spheres: (radius in metres).
#[derive(Component)]
pub struct HitSphere(pub f32);

/// Pupil disc: squeezed into a vertical slit in bright light, opened wide at night / when curious.
#[derive(Component)]
pub struct Pupil;

/// Marks the entity carrying the AnimationPlayer once the scene is ready.
#[derive(Component)]
pub struct CatPlayer;

fn setup(
    mut commands: Commands,
    asset_server: Res<AssetServer>,
    cfg: Res<Config>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut images: ResMut<Assets<Image>>,
) {
    let path = cfg.model.clone().unwrap_or_else(|| {
        EMBEDDED_MODEL.into()
    });
    commands.insert_resource(CatGltf(asset_server.load(path)));

    // Camera: slightly above, looking a little down at the cat; floor near the window bottom.
    let dist = (VIEW_HEIGHT * 0.5) / (CAMERA_FOV * 0.5).tan();
    let centre_y = VIEW_HEIGHT * 0.5 - FLOOR_MARGIN;
    let tilt = 8.0_f32.to_radians();
    let eye = Vec3::new(0.0, centre_y + dist * tilt.sin(), dist * tilt.cos());
    let room = crate::env::cubemap(&mut images, crate::env::Env::Room);
    commands.spawn((
        PetCamera,
        Camera3d::default(),
        Projection::Perspective(PerspectiveProjection {
            fov: CAMERA_FOV,
            near: 0.05,
            far: 20.0,
            ..default()
        }),
        Msaa::Sample4,
        // image-based reflections: the corneas pick up a window catch-light from this room
        bevy::light::GeneratedEnvironmentMapLight { environment_map: room, intensity: 450.0, ..default() },
        Transform::from_translation(eye).looking_at(Vec3::new(0.0, centre_y, 0.0), Vec3::Y),
    ));

    // Soft three-point lighting. Shadows stay off: 24 alpha-tested fur shells would make
    // shadow maps expensive and speckled.
    commands.spawn((
        DirectionalLight {
            color: Color::srgb(1.0, 0.95, 0.88),
            illuminance: 9_000.0,
            shadow_maps_enabled: false,
            ..default()
        },
        PetLight(9_000.0),
        Transform::from_xyz(-1.2, 1.6, 1.4).looking_at(Vec3::new(0.0, 0.2, 0.0), Vec3::Y),
    ));
    commands.spawn((
        DirectionalLight {
            color: Color::srgb(0.85, 0.9, 1.0),
            illuminance: 2_500.0,
            ..default()
        },
        PetLight(2_500.0),
        Transform::from_xyz(1.5, 0.6, 1.0).looking_at(Vec3::new(0.0, 0.2, 0.0), Vec3::Y),
    ));
    commands.spawn((
        DirectionalLight {
            color: Color::srgb(1.0, 0.97, 0.92),
            illuminance: 6_000.0,
            ..default()
        },
        PetLight(6_000.0),
        Transform::from_xyz(0.3, 1.2, -1.5).looking_at(Vec3::new(0.0, 0.2, 0.0), Vec3::Y),
    ));

    commands.spawn((CatRoot, Transform::default(), Visibility::default()));

    // Contact shadow: a soft radial blob on the floor.
    let blob = images.add(radial_blob(128));
    commands.spawn((
        ShadowBlob,
        Mesh3d(meshes.add(Plane3d::default().mesh().size(0.62, 0.42))),
        MeshMaterial3d(materials.add(StandardMaterial {
            base_color: Color::srgba(0.12, 0.08, 0.05, 0.42),
            base_color_texture: Some(blob),
            alpha_mode: AlphaMode::Blend,
            unlit: true,
            ..default()
        })),
        Transform::from_xyz(0.0, 0.002, 0.0),
        NotShadowCaster,
    ));
}

fn radial_blob(size: u32) -> Image {
    let mut data = Vec::with_capacity((size * size * 4) as usize);
    for y in 0..size {
        for x in 0..size {
            let u = (x as f32 + 0.5) / size as f32 * 2.0 - 1.0;
            let v = (y as f32 + 0.5) / size as f32 * 2.0 - 1.0;
            let r = (u * u + v * v).sqrt();
            let a = (1.0 - r).clamp(0.0, 1.0).powf(1.6);
            data.extend_from_slice(&[255, 255, 255, (a * 255.0) as u8]);
        }
    }
    Image::new(
        Extent3d { width: size, height: size, depth_or_array_layers: 1 },
        TextureDimension::D2,
        data,
        TextureFormat::Rgba8UnormSrgb,
        RenderAssetUsages::RENDER_WORLD,
    )
}

fn spawn_cat_when_loaded(
    mut commands: Commands,
    handle: Res<CatGltf>,
    asset_server: Res<AssetServer>,
    gltfs: Res<Assets<Gltf>>,
    mut graphs: ResMut<Assets<AnimationGraph>>,
    root: Single<Entity, With<CatRoot>>,
) {
    if !asset_server.is_loaded_with_dependencies(&handle.0) {
        if let Some(bevy::asset::LoadState::Failed(err)) = asset_server.get_load_state(&handle.0) {
            error!("could not load the cat model: {err}");
            std::process::exit(1);
        }
        return;
    }
    let gltf = gltfs.get(&handle.0).expect("loaded glTF");

    let mut graph = AnimationGraph::new();
    let mut nodes = HashMap::new();
    for clip in Clip::ALL {
        match gltf.named_animations.get(clip.gltf_name()) {
            Some(h) => {
                nodes.insert(clip, graph.add_clip(h.clone(), 1.0, graph.root));
            }
            None => warn!("model has no '{}' animation", clip.gltf_name()),
        }
    }
    commands.insert_resource(CatAnims { graph: graphs.add(graph), nodes });

    let scene = gltf
        .default_scene
        .clone()
        .or_else(|| gltf.scenes.first().cloned())
        .expect("the model has a scene");
    commands
        .spawn((WorldAssetRoot(scene), Transform::default(), ChildOf(*root)))
        .observe(on_cat_ready);
}

fn on_cat_ready(
    ready: On<WorldInstanceReady>,
    mut commands: Commands,
    anims: Res<CatAnims>,
    children: Query<&Children>,
    names: Query<&Name>,
    mut players: Query<&mut AnimationPlayer>,
    meshes: Query<(), With<Mesh3d>>,
    hair: Query<(&GltfMaterialName, &MeshMaterial3d<StandardMaterial>)>,
    mut materials: ResMut<Assets<StandardMaterial>>,
) {
    for e in children.iter_descendants(ready.entity) {
        if let Ok(mut player) = players.get_mut(e) {
            let mut transitions = AnimationTransitions::new();
            if let Some(&idle) = anims.nodes.get(&Clip::Idle) {
                transitions.play(&mut player, idle, Duration::ZERO).repeat();
            }
            commands
                .entity(e)
                .insert((AnimationGraphHandle(anims.graph.clone()), transitions, CatPlayer));
        }
        if let Ok(name) = names.get(e) {
            match name.as_str() {
                "Pupil_L" | "Pupil_R" => {
                    commands.entity(e).insert(Pupil);
                }
                "head" => {
                    commands.entity(e).insert((HeadBone, HitSphere(0.11)));
                }
                "chest" => {
                    commands.entity(e).insert(HitSphere(0.13));
                }
                "spine_02" | "hips" => {
                    commands.entity(e).insert(HitSphere(0.13));
                }
                "tail_03" | "tail_06" => {
                    commands.entity(e).insert(HitSphere(0.07));
                }
                "hand.L" | "hand.R" | "foot.L" | "foot.R" => {
                    commands.entity(e).insert(HitSphere(0.05));
                }
                _ => {}
            }
        }
        // Skinned meshes are bounded by their bind pose; the sit/sleep poses move far enough
        // that culling against stale bounds could clip the cat.
        if meshes.contains(e) {
            commands.entity(e).insert((NotShadowCaster, NoFrustumCulling));
        }
        // Hair cards: alpha-to-coverage (with MSAA) gives soft, feathered strand edges
        // instead of the hard cut-outs of an alpha mask.
        if let Ok((name, mat)) = hair.get(e) {
            if let Some(mut m) = materials.get_mut(&mat.0) {
                match name.0.as_str() {
                    "HairCard" => {
                        m.alpha_mode = AlphaMode::AlphaToCoverage;
                        m.reflectance = 0.15;
                        m.perceptual_roughness = 0.72;
                    }
                    // the cornea only adds reflections (window catch-light, lantern glints) on
                    // top of the iris; blending it would scale those reflections to nothing
                    "Cornea" => {
                        m.alpha_mode = AlphaMode::Add;
                        m.base_color = Color::BLACK;
                        m.perceptual_roughness = 0.03;
                        m.reflectance = 0.45; // crisp wet catch-light on the big round eyes
                        m.metallic = 0.0;
                    }
                    // the eyeball under the cornea: matte, no reflection of its own (the cornea
                    // carries the gloss); otherwise its top caught the bright ceiling and showed
                    // as a pale crescent under the upper lid
                    "Eye" => {
                        m.reflectance = 0.0;
                        m.perceptual_roughness = 1.0;
                    }
                    // eyelid rim and blink caps stay soft and matte so they blend into fur
                    "Eyelid" | "LidSkin" | "LidSeam" => {
                        m.reflectance = 0.0;
                        m.perceptual_roughness = 0.96;
                    }
                    // a pupil is a hole: pure black, no reflections or lighting
                    "Pupil" => {
                        m.unlit = true;
                        m.base_color = Color::BLACK;
                    }
                    _ => {
                        if name.0.starts_with("Fur_") {
                            m.reflectance = 0.15;
                            m.perceptual_roughness = 0.74;
                        }
                    }
                }
            }
        }
    }
}

/// Additive head turn toward the mouse pointer, applied after the animation pose.
fn look_at_cursor(
    time: Res<Time>,
    cursor: Res<CursorInfo>,
    pet: Res<Pet>,
    camera: Single<(&Camera, &GlobalTransform), With<PetCamera>>,
    cat_root: Single<&GlobalTransform, With<CatRoot>>,
    mut heads: Query<(Entity, &mut Transform, &ChildOf), With<HeadBone>>,
    globals: Query<&GlobalTransform>,
    mut look: Local<Vec2>,
) {
    let (cam, cam_gt) = *camera;
    let weight = match pet.state {
        PetState::Idle | PetState::Sit => 1.0,
        PetState::Walk => 0.35,
        PetState::Petted => 0.2,
        _ => 0.0,
    };

    for (head, mut tf, child_of) in &mut heads {
        let (Ok(head_gt), Ok(parent_gt)) = (globals.get(head), globals.get(child_of.parent())) else {
            continue;
        };
        let cat_rot = cat_root.rotation();
        let mut target = Vec2::ZERO;
        if let Some(local) = cursor.local {
            if let Ok(ray) = cam.viewport_to_world(cam_gt, local) {
                // Point on a plane facing the camera, a little in front of the cat.
                let plane_z = head_gt.translation().z + 0.45;
                if ray.direction.z.abs() > 1e-4 {
                    let t = (plane_z - ray.origin.z) / ray.direction.z;
                    let p = ray.origin + ray.direction * t;
                    let d = cat_rot.inverse() * (p - head_gt.translation());
                    let yaw = d.x.atan2(d.z).clamp(-0.8, 0.8);
                    let pitch = d.y.atan2(Vec2::new(d.x, d.z).length()).clamp(-0.3, 0.3);
                    // Lose interest in a pointer that is far away (> ~3 cat lengths).
                    let far = (p - head_gt.translation()).length();
                    let interest = (1.0 - (far - 0.8) / 1.6).clamp(0.0, 1.0);
                    target = Vec2::new(yaw, pitch) * weight * interest;
                }
            }
        }
        let k = 1.0 - (-6.0 * time.delta_secs()).exp();
        *look = look.lerp(target, k);

        let up = Vec3::Y;
        let right = cat_rot * Vec3::X;
        let delta = Quat::from_axis_angle(up, look.x) * Quat::from_axis_angle(right, -look.y);
        let parent_rot = parent_gt.rotation();
        tf.rotation = (parent_rot.inverse() * delta * parent_rot * tf.rotation).normalize();
    }
}

/// Pupil size follows the light and the cat's mood: a thin slit on the bright desktop, opening
/// up when she watches the pointer, half-open while petted, wide and round in the night game.
fn pupils(
    time: Res<Time>,
    pet: Res<Pet>,
    cursor: Res<CursorInfo>,
    mode: Res<State<crate::game::Mode>>,
    mut q: Query<&mut Transform, With<Pupil>>,
    mut open: Local<f32>,
) {
    let t = time.elapsed_secs();
    let target = if *mode.get() == crate::game::Mode::Game {
        0.96
    } else {
        match pet.state {
            PetState::Petted => 0.65,
            PetState::Sleep => 0.72,
            PetState::Dragged | PetState::Falling => 0.94, // startled
            _ if cursor.over_cat => 0.90,                  // curious about the pointer
            _ => 0.80 + 0.05 * (t * 0.37).sin(),           // lush round soulful indoor pupils
        }
    };
    *open += (target - *open) * (1.0 - (-3.0 * time.delta_secs()).exp());
    let o = open.clamp(0.0, 1.0);
    // disc local X = horizontal, local Y (glTF) = vertical: stays plump & expressive, never clips lids
    let scale = Vec3::new(0.45 + 0.55 * o, 1.10 - 0.10 * o, 1.0);
    for mut tf in &mut q {
        tf.scale = scale;
    }
}
