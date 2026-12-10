//! Small toolkit for building the night scenes out of primitives: materials, props, lights,
//! procedural textures and kanji signboards rendered to textures.

use bevy::asset::RenderAssetUsages;
use bevy::image::{ImageAddressMode, ImageLoaderSettings, ImageSampler, ImageSamplerDescriptor};
use bevy::math::Affine2;
use bevy::mesh::VertexAttributeValues;
use bevy::world_serialization::{WorldAssetRoot, WorldInstanceReady};
use bevy::camera::RenderTarget;
use bevy::light::NotShadowCaster;
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};
use rand::{Rng, SeedableRng, rngs::StdRng};

use super::{GameEntity, Obstacle, SceneInfo};

pub const SANS: &str = "Hiragino Sans, PingFang SC, Hiragino Kaku Gothic ProN, Yu Gothic, \
                        Microsoft YaHei, Noto Sans CJK JP, Noto Sans CJK SC, sans-serif";
pub const MINCHO: &str = "Hiragino Mincho ProN, Yu Mincho, Songti SC, Noto Serif CJK JP, \
                          Noto Serif CJK SC, serif";

/// Flickering light (paper lanterns, candles in stone lanterns).
#[derive(Component)]
pub struct Flicker {
    pub base: f32,
    pub phase: f32,
}

/// Drifting firefly.
#[derive(Component)]
pub struct Firefly {
    pub origin: Vec3,
    pub phase: f32,
}

/// Swaying lantern on a string.
#[derive(Component)]
pub struct Sway {
    pub base: Quat,
    pub phase: f32,
}

/// Render-to-texture camera that only needs to draw its sign a few times.
#[derive(Component)]
pub struct SignCam(pub u32);

pub struct Kit<'a, 'w, 's> {
    pub cmd: &'a mut Commands<'w, 's>,
    pub assets: &'a AssetServer,
    pub props: &'a super::PropManifest,
    pub meshes: &'a mut Assets<Mesh>,
    pub mats: &'a mut Assets<StandardMaterial>,
    pub images: &'a mut Assets<Image>,
    pub info: SceneInfo,
    pub rng: StdRng,
    atlas: Option<SignAtlas>,
}

/// All signboards of a scene are UI cells in one texture drawn by one 2D camera: dozens of
/// separate render-to-texture cameras overflowed the renderer (the frame went black).
struct SignAtlas {
    image: Handle<Image>,
    root: Entity,
    cursor: UVec2,
    row_h: u32,
}

const ATLAS: u32 = 4096;
const PAD: u32 = 6;

impl<'a, 'w, 's> Kit<'a, 'w, 's> {
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        cmd: &'a mut Commands<'w, 's>,
        assets: &'a AssetServer,
        props: &'a super::PropManifest,
        meshes: &'a mut Assets<Mesh>,
        mats: &'a mut Assets<StandardMaterial>,
        images: &'a mut Assets<Image>,
        info: SceneInfo,
        seed: u64,
    ) -> Self {
        Self { cmd, assets, props, meshes, mats, images, info, rng: StdRng::seed_from_u64(seed), atlas: None }
    }

    // ------------------------------------------------------------------ materials
    pub fn mat(&mut self, color: Color, roughness: f32) -> Handle<StandardMaterial> {
        self.mats.add(StandardMaterial { base_color: color, perceptual_roughness: roughness, ..default() })
    }

    /// Self-lit surface; `nits` is its luminance (night exposure: ~50 reads as a soft glow,
    /// several hundred blooms).
    pub fn glow(&mut self, color: Color, nits: f32) -> Handle<StandardMaterial> {
        let c = color.to_linear();
        self.mats.add(StandardMaterial {
            base_color: color,
            emissive: LinearRgba::rgb(c.red * nits, c.green * nits, c.blue * nits),
            ..default()
        })
    }

    /// Glow that ignores fog (moon, stars, far-away signs).
    pub fn sky_glow(&mut self, color: Color, nits: f32) -> Handle<StandardMaterial> {
        let c = color.to_linear();
        self.mats.add(StandardMaterial {
            base_color: Color::BLACK,
            emissive: LinearRgba::rgb(c.red * nits, c.green * nits, c.blue * nits),
            fog_enabled: false,
            ..default()
        })
    }

    pub fn textured(&mut self, base: Handle<Image>, emissive: Option<(Handle<Image>, f32)>, roughness: f32) -> Handle<StandardMaterial> {
        let mut m = StandardMaterial {
            base_color_texture: Some(base),
            perceptual_roughness: roughness,
            ..default()
        };
        if let Some((img, nits)) = emissive {
            m.emissive = LinearRgba::rgb(nits, nits, nits);
            m.emissive_texture = Some(img);
        }
        self.mats.add(m)
    }

    // ------------------------------------------------------------------ PBR textures (Poly Haven, CC0)
    fn tex(&self, id: &str, kind: &str, srgb: bool) -> Handle<Image> {
        self.assets
            .load_builder()
            .with_settings(move |s: &mut ImageLoaderSettings| {
                s.is_srgb = srgb;
                let mut d = ImageSamplerDescriptor::linear();
                d.set_address_mode(ImageAddressMode::Repeat);
                d.set_anisotropic_filter(8);
                s.sampler = ImageSampler::Descriptor(d);
            })
            .load(format!("embedded://polyhaven/textures/{id}/{kind}.jpg"))
    }

    /// Scanned PBR surface. `tile_m` is how many metres one texture repeat covers (kit meshes
    /// carry UVs in metres); `tint` multiplies the albedo (e.g. to paint wood vermilion).
    pub fn pbr(&mut self, id: &str, tile_m: f32, tint: Color, roughness: f32) -> Handle<StandardMaterial> {
        let m = StandardMaterial {
            base_color: tint,
            base_color_texture: Some(self.tex(id, "diff", true)),
            normal_map_texture: Some(self.tex(id, "nor_gl", false)),
            metallic_roughness_texture: Some(self.tex(id, "rough", false)),
            metallic: 0.0,
            perceptual_roughness: roughness,
            uv_transform: Affine2::from_scale(Vec2::splat(1.0 / tile_m)),
            ..default()
        };
        self.mats.add(m)
    }

    // ------------------------------------------------------------------ props
    fn finish(mesh: impl Into<Mesh>, uv_scale: Option<&dyn Fn(Vec3, [f32; 2]) -> [f32; 2]>) -> Mesh {
        let mut mesh: Mesh = mesh.into();
        if let Some(f) = uv_scale {
            let normals: Vec<Vec3> = match mesh.attribute(Mesh::ATTRIBUTE_NORMAL) {
                Some(VertexAttributeValues::Float32x3(n)) => n.iter().map(|v| Vec3::from(*v)).collect(),
                _ => Vec::new(),
            };
            if let Some(VertexAttributeValues::Float32x2(uvs)) = mesh.attribute_mut(Mesh::ATTRIBUTE_UV_0) {
                for (i, uv) in uvs.iter_mut().enumerate() {
                    *uv = f(normals.get(i).copied().unwrap_or(Vec3::Y), *uv);
                }
            }
        }
        if mesh.contains_attribute(Mesh::ATTRIBUTE_UV_0) {
            let _ = mesh.generate_tangents();
        }
        mesh
    }

    fn spawn_mesh(&mut self, mesh: Mesh, mat: &Handle<StandardMaterial>, tf: Transform) -> Entity {
        let mesh = self.meshes.add(mesh);
        self.cmd.spawn((Mesh3d(mesh), MeshMaterial3d(mat.clone()), tf, GameEntity)).id()
    }

    pub fn put(&mut self, mesh: impl Into<Mesh>, mat: &Handle<StandardMaterial>, tf: Transform) -> Entity {
        let mesh = Self::finish(mesh, None);
        self.spawn_mesh(mesh, mat, tf)
    }

    /// Axis-aligned box from its centre and full size (UVs in metres on every face).
    pub fn cube(&mut self, center: Vec3, size: Vec3, mat: &Handle<StandardMaterial>) -> Entity {
        self.cube_rot(center, size, Quat::IDENTITY, mat)
    }

    pub fn cube_rot(&mut self, center: Vec3, size: Vec3, rot: Quat, mat: &Handle<StandardMaterial>) -> Entity {
        let f = move |n: Vec3, uv: [f32; 2]| {
            let dims = if n.x.abs() > 0.5 {
                Vec2::new(size.z, size.y)
            } else if n.y.abs() > 0.5 {
                Vec2::new(size.x, size.z)
            } else {
                Vec2::new(size.x, size.y)
            };
            [uv[0] * dims.x, uv[1] * dims.y]
        };
        let mesh = Self::finish(Cuboid::new(size.x, size.y, size.z), Some(&f));
        self.spawn_mesh(mesh, mat, Transform::from_translation(center).with_rotation(rot))
    }

    /// Box whose faces each show the whole texture once (procedural facades, machine fronts).
    pub fn cube_unit_uv(&mut self, center: Vec3, size: Vec3, rot: Quat, mat: &Handle<StandardMaterial>) -> Entity {
        self.put(Cuboid::new(size.x, size.y, size.z), mat, Transform::from_translation(center).with_rotation(rot))
    }

    /// Vertical cylinder standing on `base` (UVs in metres).
    pub fn pillar(&mut self, base: Vec3, radius: f32, height: f32, mat: &Handle<StandardMaterial>) -> Entity {
        let circ = std::f32::consts::TAU * radius;
        let f = move |_: Vec3, uv: [f32; 2]| [uv[0] * circ, uv[1] * height];
        let mesh = Self::finish(Cylinder::new(radius, height), Some(&f));
        self.spawn_mesh(mesh, mat, Transform::from_translation(base + Vec3::Y * height * 0.5))
    }

    /// A Poly Haven model by asset name (from the embedded props manifest). `pick`
    /// chooses among the asset's variants; `collide` adds a trunk-sized collision circle.
    pub fn model(&mut self, asset: &str, pick: usize, pos: Vec3, yaw: f32, scale: f32, collide: bool) -> Vec3 {
        let variants: Vec<&super::PropInfo> = self.props.items.iter().filter(|p| p.asset == asset).collect();
        assert!(!variants.is_empty(), "prop '{asset}' is not in the embedded manifest");
        let p = variants[pick % variants.len()];
        let mut e = self.cmd.spawn((
            WorldAssetRoot(self.assets.load(GltfAssetLabel::Scene(0).from_asset(format!("embedded://{}", p.file)))),
            Transform::from_translation(pos).with_rotation(Quat::from_rotation_y(yaw)).with_scale(Vec3::splat(scale)),
            GameEntity,
        ));
        // only big things (trees, lamps) cast moon shadows; grass, ferns and clutter don't
        if p.size[1] * scale < 2.5 {
            e.observe(|ready: On<WorldInstanceReady>, children: Query<&Children>, mut commands: Commands| {
                for child in children.iter_descendants(ready.entity) {
                    commands.entity(child).insert(NotShadowCaster);
                }
            });
        }
        if collide {
            let rot = Quat::from_rotation_y(yaw);
            let off = rot * Vec3::new(p.foot_offset[0], 0.0, p.foot_offset[1]) * scale;
            let c = Vec2::new(pos.x + off.x, pos.z + off.z);
            if p.shape == "box" && p.foot_box[0] > 0.0 && p.foot_box[1] > 0.0 {
                let half = Vec2::new(p.foot_box[0], p.foot_box[1]) * 0.5 * scale;
                self.block_obb(c, half, yaw);
            } else {
                self.block_circle(c.x, c.y, (p.foot * scale).max(0.08));
            }
        }
        Vec3::from(p.size) * scale
    }

    pub fn ball(&mut self, center: Vec3, radius: f32, mat: &Handle<StandardMaterial>) -> Entity {
        self.put(Sphere::new(radius).mesh().uv(24, 16), mat, Transform::from_translation(center))
    }

    pub fn cone(&mut self, base: Vec3, radius: f32, height: f32, sides: u32, mat: &Handle<StandardMaterial>) -> Entity {
        self.put(
            Cone::new(radius, height).mesh().resolution(sides),
            mat,
            Transform::from_translation(base + Vec3::Y * height * 0.5),
        )
    }

    /// Flat sign panel facing +Z rotated by `yaw` (texture reads correctly, double-sided).
    pub fn panel(&mut self, center: Vec3, size: Vec2, yaw: f32, mat: &Handle<StandardMaterial>) -> Entity {
        self.put(
            Plane3d::new(Vec3::Y, size * 0.5).mesh(),
            mat,
            Transform::from_translation(center)
                .with_rotation(Quat::from_rotation_y(yaw) * Quat::from_rotation_x(std::f32::consts::FRAC_PI_2)),
        )
    }

    pub fn ground(&mut self, center: Vec3, size: Vec2, mat: &Handle<StandardMaterial>) -> Entity {
        let f = move |_: Vec3, uv: [f32; 2]| [uv[0] * size.x, uv[1] * size.y];
        let mesh = Self::finish(Plane3d::default().mesh().size(size.x, size.y), Some(&f));
        self.spawn_mesh(mesh, mat, Transform::from_translation(center))
    }

    pub fn light(&mut self, pos: Vec3, color: Color, lumens: f32, range: f32, flicker: bool) -> Entity {
        let mut e = self.cmd.spawn((
            PointLight { color, intensity: lumens, range, radius: 0.05, shadow_maps_enabled: false, ..default() },
            Transform::from_translation(pos),
            GameEntity,
        ));
        if flicker {
            let phase = self.rng.random_range(0.0..100.0);
            e.insert(Flicker { base: lumens, phase });
        }
        e.id()
    }

    // ------------------------------------------------------------------ collision / gameplay
    pub fn block_circle(&mut self, x: f32, z: f32, r: f32) {
        self.info.obstacles.push(Obstacle::Circle(Vec2::new(x, z), r));
    }

    pub fn block_rect(&mut self, center: Vec3, size: Vec3) {
        let h = Vec2::new(size.x, size.z) * 0.5;
        let c = Vec2::new(center.x, center.z);
        self.info.obstacles.push(Obstacle::Rect(c - h, c + h));
    }

    pub fn block_obb(&mut self, center: Vec2, half: Vec2, yaw: f32) {
        self.info.obstacles.push(Obstacle::Obb { center, half, yaw });
    }

    pub fn is_blocked(&self, pos: Vec2, margin: f32) -> bool {
        self.info.obstacles.iter().any(|ob| super::point_hits_obstacle(pos, ob, margin))
    }

    pub fn treat(&mut self, pos: Vec3) {
        self.info.treats.push(pos);
    }

    // ------------------------------------------------------------------ sky
    pub fn fireflies(&mut self, n: usize, area_min: Vec2, area_max: Vec2) {
        let m = self.sky_glow(Color::srgb(0.75, 1.0, 0.35), 380.0);
        let mesh = self.meshes.add(Sphere::new(0.018).mesh().ico(1).unwrap());
        for _ in 0..n {
            let origin = Vec3::new(
                self.rng.random_range(area_min.x..area_max.x),
                self.rng.random_range(0.3..1.8),
                self.rng.random_range(area_min.y..area_max.y),
            );
            let phase = self.rng.random_range(0.0..100.0);
            self.cmd.spawn((
                Mesh3d(mesh.clone()),
                MeshMaterial3d(m.clone()),
                Transform::from_translation(origin),
                Firefly { origin, phase },
                NotShadowCaster,
                GameEntity,
            ));
        }
    }

    // ------------------------------------------------------------------ textures
    pub fn image(&mut self, w: u32, h: u32, f: impl Fn(u32, u32) -> [u8; 4]) -> Handle<Image> {
        let mut data = Vec::with_capacity((w * h * 4) as usize);
        for y in 0..h {
            for x in 0..w {
                data.extend_from_slice(&f(x, y));
            }
        }
        self.images.add(Image::new(
            Extent3d { width: w, height: h, depth_or_array_layers: 1 },
            TextureDimension::D2,
            data,
            TextureFormat::Rgba8UnormSrgb,
            RenderAssetUsages::RENDER_WORLD,
        ))
    }

    /// Building facade: a grid of windows, some of them lit. Returns (base, emissive).
    pub fn facade(&mut self, cols: u32, rows: u32, wall: [u8; 3], lit_ratio: f32, warm: bool) -> (Handle<Image>, Handle<Image>) {
        let cell = 32u32;
        let (w, h) = (cols * cell, rows * cell);
        let lit: Vec<u8> = (0..cols * rows)
            .map(|_| {
                let r: f32 = self.rng.random();
                if r < lit_ratio { if warm || r < lit_ratio * 0.4 { 2 } else { 1 } } else { 0 }
            })
            .collect();
        let win = |x: u32, y: u32| -> Option<u32> {
            let (cx, cy) = (x % cell, y % cell);
            ((4..cell - 4).contains(&cx) && (6..cell - 7).contains(&cy)).then(|| (y / cell) * cols + x / cell)
        };
        let base = self.image(w, h, |x, y| match win(x, y) {
            Some(i) => match lit[i as usize] {
                0 => [22, 26, 34, 255],
                1 => [200, 215, 230, 255],
                _ => [240, 210, 160, 255],
            },
            None => {
                let line = if y % cell < 2 { 0.8 } else { 1.0 };
                [(wall[0] as f32 * line) as u8, (wall[1] as f32 * line) as u8, (wall[2] as f32 * line) as u8, 255]
            }
        });
        let emissive = self.image(w, h, |x, y| match win(x, y) {
            Some(i) => match lit[i as usize] {
                0 => [0, 0, 0, 255],
                1 => [170, 195, 230, 255],
                _ => [255, 196, 120, 255],
            },
            None => [0, 0, 0, 255],
        });
        (base, emissive)
    }

    // ------------------------------------------------------------------ signs
    /// Renders `text` once into a texture with a 2D UI camera (system CJK font) and returns a
    /// material for a signboard. `vertical` stacks the characters top to bottom.
    fn atlas(&mut self) -> &mut SignAtlas {
        if self.atlas.is_none() {
            let image = self.images.add(Image::new_target_texture(ATLAS, ATLAS, TextureFormat::Bgra8UnormSrgb, None));
            let cam = self
                .cmd
                .spawn((
                    Camera2d,
                    Camera { order: -10, clear_color: ClearColorConfig::Custom(Color::BLACK), ..default() },
                    RenderTarget::Image(image.clone().into()),
                    SignCam(30),
                    GameEntity,
                ))
                .id();
            let root = self
                .cmd
                .spawn((Node { width: px(ATLAS as f32), height: px(ATLAS as f32), ..default() }, UiTargetCamera(cam), GameEntity))
                .id();
            self.atlas = Some(SignAtlas { image, root, cursor: UVec2::ZERO, row_h: 0 });
        }
        self.atlas.as_mut().unwrap()
    }

    /// Renders `text` (system CJK font) into a cell of the scene's sign atlas and returns a
    /// material showing just that cell on a `panel`. `vertical` stacks characters top-down.
    #[allow(clippy::too_many_arguments)]
    pub fn sign(&mut self, text: &str, size: UVec2, bg: Color, fg: Color, font_px: f32, vertical: bool, serif: bool, nits: f32) -> Handle<StandardMaterial> {
        let cell = size + UVec2::splat(PAD * 2);
        let (image, root, pos) = {
            let a = self.atlas();
            if a.cursor.x + cell.x > ATLAS {
                a.cursor = UVec2::new(0, a.cursor.y + a.row_h);
                a.row_h = 0;
            }
            let pos = a.cursor;
            a.cursor.x += cell.x;
            a.row_h = a.row_h.max(cell.y);
            (a.image.clone(), a.root, pos)
        };
        if pos.y + cell.y > ATLAS {
            warn!("sign atlas full; '{text}' left blank");
        }
        let body: String = if vertical {
            text.chars().map(|c| c.to_string()).collect::<Vec<_>>().join("\n")
        } else {
            text.to_string()
        };
        let family = if serif { MINCHO } else { SANS };
        let node = self
            .cmd
            .spawn((
                Node {
                    position_type: PositionType::Absolute,
                    left: px(pos.x as f32),
                    top: px(pos.y as f32),
                    width: px(cell.x as f32),
                    height: px(cell.y as f32),
                    justify_content: JustifyContent::Center,
                    align_items: AlignItems::Center,
                    ..default()
                },
                BackgroundColor(bg),
                ChildOf(root),
            ))
            .id();
        self.cmd.spawn((
            Text::new(body),
            TextFont { font: FontSource::Families(family.into()), font_size: FontSize::Px(font_px), ..default() },
            TextColor(fg),
            TextLayout::justify(Justify::Center),
            ChildOf(node),
        ));
        let inner = (pos + UVec2::splat(PAD)).as_vec2() / ATLAS as f32;
        let scale = size.as_vec2() / ATLAS as f32;
        self.mats.add(StandardMaterial {
            base_color_texture: Some(image.clone()),
            emissive: LinearRgba::rgb(nits, nits, nits),
            emissive_texture: (nits > 0.0).then_some(image),
            uv_transform: Affine2::from_scale_angle_translation(scale, 0.0, inner),
            perceptual_roughness: 0.7,
            double_sided: true,
            cull_mode: None,
            ..default()
        })
    }
}
