//! The three night scenes. Units are metres; +Y up. Each builder returns the scene's
//! collision, bounds, spawn point, treats and atmosphere.

use std::f32::consts::{FRAC_PI_2, PI};

use bevy::prelude::*;
use rand::Rng;

use super::kit::{Kit, Sway};
use super::sky::{self, Sky};
use super::SceneInfo;

pub fn build(
    index: usize,
    cmd: &mut Commands,
    assets: &AssetServer,
    props: &super::PropManifest,
    meshes: &mut Assets<Mesh>,
    mats: &mut Assets<StandardMaterial>,
    images: &mut Assets<Image>,
) -> SceneInfo {
    let mut kit = Kit::new(cmd, assets, props, meshes, mats, images, SceneInfo::default(), 7 + index as u64);
    match index {
        0 => shrine(&mut kit),
        1 => campus(&mut kit),
        _ => shotengai(&mut kit),
    }
    kit.info
}

fn srgb(r: u8, g: u8, b: u8) -> Color {
    Color::srgb_u8(r, g, b)
}

// ============================================================================ shared props

fn torii(k: &mut Kit, z: f32, scale: f32, red: &Handle<StandardMaterial>, black: &Handle<StandardMaterial>) {
    let half = 1.35 * scale;
    let h = 3.4 * scale;
    for x in [-half, half] {
        k.pillar(Vec3::new(x, 0.0, z), 0.15 * scale, h, red);
        k.pillar(Vec3::new(x, 0.0, z), 0.2 * scale, 0.25 * scale, black); // kamaki (black foot)
        k.block_circle(x, z, 0.2 * scale);
    }
    k.cube(Vec3::new(0.0, h * 0.86, z), Vec3::new(half * 2.5, 0.17 * scale, 0.2 * scale), red); // nuki
    k.cube(Vec3::new(0.0, h + 0.05 * scale, z), Vec3::new(half * 2.85, 0.24 * scale, 0.36 * scale), red); // shimaki
    // kasagi: black top beam with upturned ends
    k.cube(Vec3::new(0.0, h + 0.24 * scale, z), Vec3::new(half * 2.6, 0.14 * scale, 0.42 * scale), black);
    for s in [-1.0, 1.0] {
        k.cube_rot(
            Vec3::new(s * half * 1.42, h + 0.29 * scale, z),
            Vec3::new(half * 0.5, 0.14 * scale, 0.42 * scale),
            Quat::from_rotation_z(s * 0.18),
            black,
        );
    }
    k.cube(Vec3::new(0.0, h * 0.93, z), Vec3::new(0.16 * scale, h * 0.12, 0.14 * scale), red); // gakuzuka
}

fn stone_lantern(k: &mut Kit, x: f32, z: f32, stone: &Handle<StandardMaterial>, fire: &Handle<StandardMaterial>) {
    k.cube(Vec3::new(x, 0.1, z), Vec3::new(0.7, 0.2, 0.7), stone);
    k.pillar(Vec3::new(x, 0.2, z), 0.12, 0.95, stone);
    k.cube(Vec3::new(x, 1.2, z), Vec3::new(0.55, 0.12, 0.55), stone);
    k.cube(Vec3::new(x, 1.45, z), Vec3::new(0.4, 0.38, 0.4), fire);
    k.cone(Vec3::new(x, 1.64, z), 0.52, 0.32, 6, stone);
    k.ball(Vec3::new(x, 2.02, z), 0.07, stone);
    k.light(Vec3::new(x, 1.45, z), srgb(255, 170, 90), 9_000.0, 7.0, true);
    k.block_rect(Vec3::new(x, 0.0, z), Vec3::new(0.7, 2.0, 0.7));
}

fn chochin(k: &mut Kit, pos: Vec3, radius: f32, color: Color, nits: f32, light: f32, sway: bool) {
    let m = k.glow(color, nits);
    let cap = k.mat(srgb(20, 16, 14), 0.6);
    let e = k.put(
        Sphere::new(1.0).mesh().uv(20, 14),
        &m,
        Transform::from_translation(pos).with_scale(Vec3::new(radius, radius * 1.35, radius)),
    );
    k.pillar(pos + Vec3::Y * radius * 1.25, radius * 0.6, radius * 0.18, &cap);
    k.pillar(pos - Vec3::Y * radius * 1.42, radius * 0.6, radius * 0.18, &cap);
    if sway {
        let phase = k.rng.random_range(0.0..10.0);
        k.cmd.entity(e).insert(Sway { base: Quat::IDENTITY, phase });
    }
    if light > 0.0 {
        k.light(pos, color, light, 6.0, true);
    }
}

fn vending_machine(k: &mut Kit, pos: Vec3, facing: f32) {
    let rows = 4;
    let tex = k.image(128, 256, |x, y| {
        let band = y / 40;
        if y < 30 || y > 200 {
            return [235, 238, 245, 255];
        }
        if (y % 40) < 26 && x > 8 && x < 120 {
            let slot = x / 14;
            let hue = [(200, 40, 40), (40, 90, 200), (240, 170, 30), (40, 160, 80), (220, 220, 220), (120, 60, 30)];
            let (r, g, b) = hue[((slot + band) % 6) as usize];
            if (x % 14) > 3 && (x % 14) < 12 { [r, g, b, 255] } else { [250, 250, 255, 255] }
        } else {
            [250, 252, 255, 255]
        }
    });
    let _ = rows;
    let face = k.textured(tex.clone(), Some((tex, 220.0)), 0.3);
    let body = k.mat(srgb(225, 60, 50), 0.4);
    let rot = Quat::from_rotation_y(facing);
    let e = k.cube_rot(pos + Vec3::Y * 0.9, Vec3::new(1.0, 1.8, 0.75), rot, &body);
    let _ = e;
    k.cube_unit_uv(pos + Vec3::Y * 1.0 + rot * Vec3::new(0.0, 0.0, 0.38), Vec3::new(0.86, 1.4, 0.02), rot, &face);
    k.block_obb(Vec2::new(pos.x, pos.z), Vec2::new(0.5, 0.375), facing);
}

fn near_any(p: Vec2, pts: &[Vec2], r: f32) -> bool {
    pts.iter().any(|&q| (p - q).length_squared() < r * r)
}

/// A random variant of a scanned CC0 model with a random heading.
fn scan(k: &mut Kit, asset: &str, pos: Vec3, scale: f32, collide: bool) {
    let pick = k.rng.random_range(0..16);
    let yaw = k.rng.random_range(0.0..std::f32::consts::TAU);
    k.model(asset, pick, pos, yaw, scale, collide);
}

/// Scatter `n` copies of `asset` in a rectangle, keeping a corridor |x| < keep_clear free.
#[allow(clippy::too_many_arguments)]
fn scatter(k: &mut Kit, asset: &str, n: usize, lo: Vec2, hi: Vec2, keep_clear: f32, scale: (f32, f32), collide: bool) {
    scatter_avoid(k, asset, n, lo, hi, keep_clear, scale, collide, &[], 0.0);
}

#[allow(clippy::too_many_arguments)]
fn scatter_avoid(
    k: &mut Kit,
    asset: &str,
    n: usize,
    lo: Vec2,
    hi: Vec2,
    keep_clear: f32,
    scale: (f32, f32),
    collide: bool,
    avoid: &[Vec2],
    avoid_r: f32,
) {
    for _ in 0..n {
        let x = k.rng.random_range(lo.x..hi.x);
        if x.abs() < keep_clear {
            continue;
        }
        let z = k.rng.random_range(lo.y..hi.y);
        let p = Vec2::new(x, z);
        if collide && (k.is_blocked(p, 0.9) || near_any(p, avoid, avoid_r)) {
            continue;
        }
        let s = k.rng.random_range(scale.0..scale.1);
        scan(k, asset, Vec3::new(x, 0.0, z), s, collide);
    }
}

// ============================================================================ 1. shrine

fn shrine(k: &mut Kit) {
    k.info.title = "夜の神社 · 筥崎宮";
    k.info.spawn = Vec3::new(0.0, 0.0, 12.0);
    k.info.spawn_yaw = PI;
    k.info.bounds = (Vec2::new(-15.0, -32.0), Vec2::new(15.0, 15.0));
    k.info.sky = srgb(6, 9, 22);
    k.info.fog = srgb(10, 14, 28);
    k.info.fog_density = 0.035;
    k.info.ambient = (srgb(90, 110, 170), 35.0);
    // a bright full moon hanging low over the end of the approach
    k.info.moon = (Vec3::new(-0.16, 0.24, -0.96), srgb(150, 175, 255), 110.0);
    k.info.moon_shadows = true;

    // CC0 scanned surfaces (Poly Haven)
    let soil = k.pbr("leaf_scattered_gravel", 2.2, Color::WHITE, 1.0);
    let gravel = k.pbr("gravel_floor_02", 1.4, srgb(210, 208, 200), 1.0);
    let path = k.pbr("stone_pathway", 1.7, srgb(225, 220, 210), 1.0);
    let stone = k.pbr("mossy_rock", 0.9, srgb(175, 172, 165), 1.0);
    let red = k.pbr("hinoki_planks", 1.4, srgb(255, 62, 34), 0.55); // vermilion lacquer over grain
    let black = k.pbr("japanese_cedar_planks", 1.0, srgb(36, 30, 28), 0.6);
    let fire = k.glow(srgb(255, 170, 90), 140.0);
    let wood = red.clone();
    let dark_wood = k.pbr("hinoki_planks", 1.2, srgb(120, 88, 66), 0.7);
    let base = k.pbr("japanese_stone_wall", 1.6, srgb(200, 200, 195), 1.0);
    let roof = k.pbr("grey_roof_tiles", 1.2, srgb(150, 160, 160), 0.7);
    let white = k.mat(srgb(225, 220, 205), 0.8);
    let rope = k.mat(srgb(196, 170, 110), 0.9);

    k.ground(Vec3::ZERO, Vec2::new(120.0, 120.0), &soil);
    k.ground(Vec3::new(0.0, 0.003, -9.0), Vec2::new(12.0, 48.0), &gravel);
    // stone sando up the middle
    k.ground(Vec3::new(0.0, 0.008, -6.5), Vec2::new(1.9, 42.0), &path);
    // senbon torii corridor, a big one at the entrance
    torii(k, 9.0, 1.45, &red, &black);
    let mut z = 5.5;
    while z > -12.5 {
        torii(k, z, 0.95, &red, &black);
        z -= 1.5;
    }
    let plaque = k.sign("筥崎宮", UVec2::new(256, 512), srgb(25, 22, 20), srgb(230, 190, 90), 150.0, true, true, 35.0);
    k.panel(Vec3::new(0.0, 4.1, 9.13), Vec2::new(0.55, 1.0), 0.0, &plaque);
    // stone lanterns lining the approach
    let mut z = 7.0;
    while z > -22.0 {
        for x in [-3.3, 3.3] {
            stone_lantern(k, x, z, &stone, &fire);
        }
        z -= 5.5;
    }
    // komainu guardians
    for s in [-1.0f32, 1.0] {
        let x = s * 2.2;
        k.cube(Vec3::new(x, 0.45, -16.5), Vec3::new(0.9, 0.9, 0.9), &stone);
        k.put(Sphere::new(0.4).mesh().uv(16, 12), &stone, Transform::from_xyz(x, 1.2, -16.5).with_scale(Vec3::new(0.9, 1.1, 1.3)));
        k.ball(Vec3::new(x, 1.75, -16.75), 0.3, &stone);
        k.block_rect(Vec3::new(x, 0.0, -16.5), Vec3::new(0.9, 1.8, 0.9));
    }

    // haiden (worship hall)
    let hz = -24.0;
    k.cube(Vec3::new(0.0, 0.45, hz), Vec3::new(11.0, 0.9, 7.0), &base);
    k.block_rect(Vec3::new(0.0, 0.45, hz), Vec3::new(11.0, 0.9, 7.0));
    for i in 0..5 {
        k.cube(Vec3::new(0.0, 0.09 + i as f32 * 0.18, hz + 3.5 + 0.3 * (5 - i) as f32), Vec3::new(4.0, 0.18, 0.3), &dark_wood);
    }
    k.block_rect(Vec3::new(0.0, 0.0, hz + 4.325), Vec3::new(4.0, 0.9, 1.65));
    for x in [-5.0f32, -2.5, 0.0, 2.5, 5.0] {
        for zz in [hz + 3.1, hz - 3.1] {
            if x == 0.0 && zz > hz {
                continue;
            }
            k.pillar(Vec3::new(x, 0.9, zz), 0.2, 3.4, &wood);
        }
    }
    k.cube(Vec3::new(0.0, 2.6, hz - 2.9), Vec3::new(10.4, 3.4, 0.2), &white);
    k.cube(Vec3::new(-5.1, 2.6, hz), Vec3::new(0.2, 3.4, 6.0), &white);
    k.cube(Vec3::new(5.1, 2.6, hz), Vec3::new(0.2, 3.4, 6.0), &white);
    k.cube(Vec3::new(0.0, 4.3, hz), Vec3::new(11.0, 0.25, 7.0), &wood);
    // hip roof: two pitched slabs, ridge and gable ends
    for s in [-1.0f32, 1.0] {
        k.cube_rot(Vec3::new(0.0, 5.45, hz + s * 2.15), Vec3::new(13.5, 0.28, 5.4), Quat::from_rotation_x(s * 0.5), &roof);
    }
    k.cube(Vec3::new(0.0, 6.6, hz), Vec3::new(12.6, 0.38, 0.5), &black);
    k.cube(Vec3::new(0.0, 4.45, hz + 3.7), Vec3::new(13.0, 0.12, 0.4), &black);
    // shimenawa rope with shide, offering box, bell
    k.put(
        Torus::new(0.14, 0.32).mesh(),
        &rope,
        Transform::from_xyz(0.0, 3.9, hz + 3.35).with_rotation(Quat::from_rotation_x(FRAC_PI_2)).with_scale(Vec3::new(9.0, 1.0, 0.6)),
    );
    for i in 0..6 {
        let x = -3.0 + i as f32 * 1.2;
        k.cube_rot(Vec3::new(x, 3.55, hz + 3.4), Vec3::new(0.12, 0.45, 0.01), Quat::from_rotation_z(0.15), &white);
    }
    k.cube(Vec3::new(0.0, 1.3, hz + 3.6), Vec3::new(1.6, 0.8, 0.7), &dark_wood);
    let bell = k.mat(srgb(176, 140, 60), 0.3);
    k.ball(Vec3::new(0.0, 3.6, hz + 3.25), 0.18, &bell);
    k.pillar(Vec3::new(0.0, 1.6, hz + 3.25), 0.05, 1.85, &rope);
    let sign = k.sign("拝殿", UVec2::new(512, 256), srgb(30, 20, 15), srgb(230, 200, 120), 150.0, false, true, 25.0);
    k.panel(Vec3::new(0.0, 4.7, hz + 3.56), Vec2::new(1.6, 0.6), 0.0, &sign);
    // paper lanterns under the eaves
    for x in [-4.0f32, -2.0, 2.0, 4.0] {
        chochin(k, Vec3::new(x, 3.6, hz + 3.6), 0.28, srgb(255, 236, 200), 140.0, 7_000.0, true);
    }
    // lantern rows on both sides of the approach (kento)
    for z in [-6.0f32, -12.0] {
        for x in [-5.5f32, 5.5] {
            chochin(k, Vec3::new(x, 2.3, z), 0.25, srgb(255, 120, 60), 220.0, 5_000.0, false);
            k.pillar(Vec3::new(x, 0.0, z), 0.05, 2.0, &dark_wood);
            k.block_circle(x, z, 0.07);
        }
    }
    let shrine_treats = [
        Vec2::new(-1.0, 6.3), Vec2::new(2.0, 0.7), Vec2::new(-2.4, -4.5), Vec2::new(0.6, -10.0),
        Vec2::new(-4.5, -13.5), Vec2::new(4.4, -19.5), Vec2::new(-1.5, -18.1), Vec2::new(6.5, 2.0),
    ];
    // sacred forest: scanned firs standing in for sugi
    let mut spots = Vec::new();
    for _ in 0..30 {
        let side = if k.rng.random::<bool>() { 1.0 } else { -1.0 };
        spots.push(Vec2::new(side * k.rng.random_range(8.0..28.0), k.rng.random_range(-42.0..18.0)));
    }
    for i in 0..10 {
        spots.push(Vec2::new(-22.0 + i as f32 * 4.0 + k.rng.random_range(-1.0..1.0), -36.0 - (i % 2) as f32 * 3.5));
    }
    for p in spots {
        if near_any(p, &shrine_treats, 1.8) {
            continue;
        }
        let s = k.rng.random_range(0.75..1.05);
        // variants: a = 226k tris, b = 133k, c = 44k (see manifest) -> mostly c
        let r: f32 = k.rng.random();
        let variant = if r < 0.06 { 0 } else if r < 0.3 { 1 } else { 2 };
        let yaw = k.rng.random_range(0.0..std::f32::consts::TAU);
        k.model("fir_tree_01", variant, Vec3::new(p.x, 0.0, p.y), yaw, s, true);
    }
    // undergrowth along the approach and under the trees (plants have no collision)
    scatter(k, "fern_02", 70, Vec2::new(-14.0, -30.0), Vec2::new(14.0, 14.0), 4.2, (0.8, 1.4), false);
    scatter(k, "grass_medium_01", 140, Vec2::new(-12.0, -30.0), Vec2::new(12.0, 14.0), 2.0, (1.0, 1.8), false);
    scatter(k, "shrub_02", 18, Vec2::new(-14.0, -30.0), Vec2::new(14.0, 12.0), 6.5, (0.7, 1.1), false);
    scatter_avoid(k, "rock_moss_set_02", 14, Vec2::new(-14.0, -30.0), Vec2::new(14.0, 12.0), 7.0, (0.5, 0.9), true, &shrine_treats, 1.8);
    scatter_avoid(k, "rock_moss_set_01", 6, Vec2::new(-24.0, -38.0), Vec2::new(24.0, 16.0), 9.0, (0.6, 1.0), true, &shrine_treats, 2.2);
    scatter_avoid(k, "tree_stump_01", 4, Vec2::new(-20.0, -34.0), Vec2::new(20.0, 14.0), 8.0, (0.8, 1.1), true, &shrine_treats, 1.8);
    scatter_avoid(k, "dead_tree_trunk", 3, Vec2::new(-20.0, -34.0), Vec2::new(20.0, 14.0), 8.5, (0.9, 1.1), true, &shrine_treats, 2.2);
    sky::build(k, Sky::Moon, Vec3::new(-0.16, 0.24, -0.96));
    k.fireflies(60, Vec2::new(-9.0, -30.0), Vec2::new(9.0, 12.0));
    for p in shrine_treats {
        k.treat(Vec3::new(p.x, 0.0, p.y));
    }
}

// ============================================================================ 2. Kyushu University

fn campus(k: &mut Kit) {
    k.info.title = "九州大学 · 伊都キャンパス";
    k.info.spawn = Vec3::new(0.0, 0.0, 18.0);
    k.info.spawn_yaw = PI;
    k.info.bounds = (Vec2::new(-34.0, -38.0), Vec2::new(34.0, 26.0));
    k.info.sky = srgb(10, 14, 30);
    k.info.fog = srgb(16, 20, 36);
    k.info.fog_density = 0.018;
    k.info.ambient = (srgb(110, 120, 170), 30.0);
    k.info.moon = (Vec3::new(0.5, 0.55, -0.6), srgb(160, 180, 255), 55.0);
    k.info.moon_shadows = true;

    let asphalt = k.pbr("worn_asphalt", 3.0, srgb(160, 160, 160), 0.9);
    let paving = k.pbr("granite_tile", 2.0, srgb(170, 170, 175), 1.0);
    let lawn = k.pbr("leafy_grass", 2.5, srgb(160, 180, 150), 1.0);
    let concrete = k.pbr("concrete_wall_008", 2.0, Color::WHITE, 0.9);

    k.ground(Vec3::ZERO, Vec2::new(160.0, 160.0), &asphalt);
    k.ground(Vec3::new(0.0, 0.004, -4.0), Vec2::new(16.0, 52.0), &paving);
    for (x, z, w, d) in [(-16.0, 4.0, 14.0, 26.0), (16.0, 4.0, 14.0, 26.0)] {
        k.ground(Vec3::new(x, 0.006, z), Vec2::new(w, d), &lawn);
    }

    // lab blocks with lit windows on both sides of the mall
    let blocks = [(-27.0, -6.0, 14.0, 12.0, 42.0), (27.0, -6.0, 14.0, 15.0, 42.0), (-24.0, 20.0, 10.0, 9.0, 12.0), (24.0, 20.0, 10.0, 9.0, 12.0)];
    for (x, z, w, h, d) in blocks {
        let (base, em) = k.facade((d / 3.0) as u32, (h / 3.2) as u32, [176, 170, 160], 0.35, false);
        let mat = k.textured(base, Some((em, 60.0)), 0.7);
        k.cube_unit_uv(Vec3::new(x, h * 0.5, z), Vec3::new(w, h, d), Quat::IDENTITY, &mat);
        k.cube(Vec3::new(x, h + 0.3, z), Vec3::new(w + 0.4, 0.6, d + 0.4), &concrete);
        k.block_rect(Vec3::new(x, 0.0, z), Vec3::new(w, h, d));
    }
    // 椎木講堂 (Shiiki Hall), after the photo in Fukuoka City's guide: a round brick drum about
    // four storeys tall with a ledge at every floor and rows of small windows, a wide thin
    // dark roof disc cantilevered far past the walls, and a tall stone-framed entrance portal
    // at ground level. It sits solidly on the ground; only the roof brim "floats".
    let hz = -32.0;
    let r = 12.0;
    let h = 13.0;
    let brick = k.pbr("red_brick", 1.6, srgb(150, 105, 85), 0.9);
    let ledge = k.pbr("concrete_wall_008", 2.0, srgb(150, 120, 100), 0.85);
    let roof = k.mat(srgb(40, 42, 46), 0.55);
    let stone = k.pbr("granite_tile", 1.5, srgb(175, 172, 165), 0.85);
    let portal_dark = k.mat(srgb(14, 14, 18), 0.4);
    k.pillar(Vec3::new(0.0, 0.0, hz), r, h, &brick);
    for y in [3.6f32, 6.9, 10.2] {
        k.pillar(Vec3::new(0.0, y - 0.18, hz), r + 0.45, 0.36, &ledge); // floor ledges
    }
    // roof brim: thin disc, slightly domed, reaching ~3.5 m past the wall
    k.pillar(Vec3::new(0.0, h, hz), r + 3.6, 0.45, &roof);
    k.put(Cone::new(r + 3.0, 1.4).mesh().resolution(64), &roof, Transform::from_xyz(0.0, h + 0.45 + 0.7, hz));
    // window rows: lit or dark, following the curve (skip the entrance side at ground level)
    let warm = k.glow(srgb(255, 210, 150), 3.0);
    let dark = k.mat(srgb(20, 22, 28), 0.2);
    for (row, y) in [(0, 2.2f32), (1, 5.3), (2, 8.6), (3, 11.6)] {
        let n = 30;
        for i in 0..n {
            let a = i as f32 / n as f32 * std::f32::consts::TAU;
            if row == 0 && (a < 0.55 || a > std::f32::consts::TAU - 0.55) {
                continue; // portal
            }
            let dir = Vec3::new(a.sin(), 0.0, a.cos());
            let lit = k.rng.random::<f32>() < 0.45;
            k.panel(Vec3::new(0.0, y, hz) + dir * (r + 0.12), Vec2::new(1.2, 1.4), a, if lit { &warm } else { &dark });
        }
    }
    // entrance portal facing the mall (+Z): recessed dark opening, stone jambs, square pillars
    let front = hz + r;
    k.cube(Vec3::new(0.0, 2.7, front - 0.6), Vec3::new(9.0, 5.4, 1.4), &portal_dark);
    k.block_rect(Vec3::new(0.0, 0.0, front - 0.6), Vec3::new(9.0, 5.4, 1.4));
    for x in [-4.8f32, 4.8] {
        k.cube(Vec3::new(x, 2.8, front + 0.1), Vec3::new(1.0, 5.6, 1.2), &stone);
        k.block_rect(Vec3::new(x, 0.0, front + 0.1), Vec3::new(1.0, 5.6, 1.2));
    }
    k.cube(Vec3::new(0.0, 5.75, front + 0.1), Vec3::new(10.6, 0.5, 1.2), &stone);
    for x in [-2.4f32, 0.0, 2.4] {
        k.cube(Vec3::new(x, 2.7, front + 0.05), Vec3::new(0.6, 5.4, 0.6), &stone);
        k.block_rect(Vec3::new(x, 0.0, front + 0.05), Vec3::new(0.6, 5.4, 0.6));
    }
    let lobby = k.glow(srgb(255, 220, 170), 2.0);
    k.panel(Vec3::new(0.0, 2.3, front - 1.25), Vec2::new(8.6, 4.4), 0.0, &lobby);
    k.light(Vec3::new(0.0, 4.5, front + 1.5), srgb(255, 225, 180), 20_000.0, 10.0, false);
    k.info.obstacles.push(super::Obstacle::Circle(Vec2::new(0.0, hz), r + 0.05));
    let hall_sign = k.sign("椎木講堂", UVec2::new(1024, 256), srgb(60, 40, 32), srgb(235, 225, 210), 150.0, false, true, 4.0);
    k.panel(Vec3::new(0.0, 6.6, front + 0.72), Vec2::new(3.2, 0.8), 0.0, &hall_sign);

    // red-brick hall (homage to the old Hakozaki engineering building)
    let bm = k.pbr("red_brick", 1.4, Color::WHITE, 0.9);
    k.cube(Vec3::new(-24.0, 5.0, -26.0), Vec3::new(10.0, 10.0, 6.0), &bm);
    k.cube(Vec3::new(-24.0, 7.5, -26.0), Vec3::new(3.0, 15.0, 6.6), &bm);
    // tall window bays, some lit
    let lit = k.glow(srgb(255, 205, 140), 40.0);
    let dark = k.mat(srgb(20, 22, 30), 0.2);
    for floor in 0..3 {
        for col in 0..5 {
            let x = -27.6 + col as f32 * 1.8;
            if (x + 24.0).abs() < 1.6 {
                continue;
            }
            let y = 1.8 + floor as f32 * 3.1;
            let m = if (col + floor) % 3 == 0 { lit.clone() } else { dark.clone() };
            k.panel(Vec3::new(x, y, -22.99), Vec2::new(0.9, 1.7), 0.0, &m);
        }
    }
    k.cube(Vec3::new(-24.0, 15.3, -26.0), Vec3::new(3.4, 0.6, 7.0), &concrete);
    k.block_rect(Vec3::new(-24.0, 0.0, -26.0), Vec3::new(10.0, 10.0, 6.0));
    k.block_rect(Vec3::new(-24.0, 0.0, -26.0), Vec3::new(3.0, 15.0, 6.6));

    // campus sign at the entrance
    k.cube(Vec3::new(-5.0, 0.6, 14.0), Vec3::new(4.6, 1.2, 0.8), &concrete);
    k.block_rect(Vec3::new(-5.0, 0.0, 14.0), Vec3::new(4.6, 1.2, 0.8));
    let name = k.sign("九州大学\nKYUSHU UNIVERSITY", UVec2::new(1024, 320), srgb(30, 30, 34), srgb(245, 245, 240), 110.0, false, true, 40.0);
    k.panel(Vec3::new(-5.0, 0.62, 14.41), Vec2::new(4.2, 1.0), 0.0, &name);
    k.light(Vec3::new(-5.0, 0.2, 16.0), srgb(255, 245, 230), 4_000.0, 4.0, false);

    // street lamps along the mall and trees on the lawns
    let mut z = 20.0;
    while z > -22.0 {
        for x in [-8.6f32, 8.6] {
            let yaw = if x < 0.0 { 0.0 } else { PI };
            let size = k.model("street_lamp_01", 0, Vec3::new(x, 0.0, z), yaw, 1.15, true);
            k.light(Vec3::new(x, size.y - 0.35, z), srgb(235, 240, 255), 40_000.0, 16.0, false);
        }
        z -= 9.0;
    }
    let campus_treats = [
        Vec2::new(2.0, 10.0), Vec2::new(-12.0, 8.0), Vec2::new(13.0, -2.0), Vec2::new(-3.5, -6.0),
        Vec2::new(6.0, -18.0), Vec2::new(-9.0, -20.0), Vec2::new(18.0, 15.0), Vec2::new(-16.0, -6.0),
    ];
    for _ in 0..22 {
        let side = if k.rng.random::<bool>() { 1.0 } else { -1.0 };
        let x = side * k.rng.random_range(11.5..17.6);
        let z = k.rng.random_range(-7.5..15.0);
        let p = Vec2::new(x, z);
        if near_any(p, &campus_treats, 2.4) {
            continue;
        }
        let s = k.rng.random_range(1.5..2.1);
        scan(k, "island_tree_02", Vec3::new(x, 0.0, z), s, true);
    }
    // shrubs and grass have no collision
    scatter(k, "shrub_02", 16, Vec2::new(-21.0, -8.0), Vec2::new(21.0, 16.0), 10.2, (0.6, 0.9), false);
    scatter(k, "grass_medium_02", 120, Vec2::new(-22.0, -8.0), Vec2::new(22.0, 16.0), 9.5, (1.2, 2.0), false);
    // benches and planters along the mall
    for z in [12.0f32, 3.0, -6.0, -15.0] {
        for (x, yaw) in [(-7.3f32, FRAC_PI_2), (7.3, -FRAC_PI_2)] {
            k.model("painted_wooden_bench", 0, Vec3::new(x, 0.0, z + 2.5), yaw, 1.0, true);
            k.model("planter_box_02", 0, Vec3::new(x, 0.0, z - 1.5), yaw, 1.2, true);
            scan(k, "shrub_04", Vec3::new(x, 0.45, z - 1.5), 1.0, false);
        }
    }
    // bicycles by the lab block
    let metal = k.mat(srgb(150, 155, 165), 0.3);
    let tyre = k.mat(srgb(20, 20, 22), 0.8);
    for i in 0..8 {
        let z = 6.0 - i as f32 * 0.7;
        for dx in [-0.5f32, 0.5] {
            k.put(Torus::new(0.03, 0.33).mesh(), &tyre, Transform::from_xyz(-19.6 + dx, 0.36, z).with_rotation(Quat::from_rotation_z(FRAC_PI_2)));
        }
        k.cube(Vec3::new(-19.6, 0.62, z), Vec3::new(1.0, 0.05, 0.05), &metal);
        k.block_rect(Vec3::new(-19.6, 0.0, z), Vec3::new(1.12, 1.0, 0.72));
    }
    vending_machine(k, Vec3::new(9.0, 0.0, 22.5), PI);
    vending_machine(k, Vec3::new(10.2, 0.0, 22.5), PI);
    sky::build(k, Sky::MilkyWay, Vec3::new(0.5, 0.55, -0.6));
    for p in campus_treats {
        k.treat(Vec3::new(p.x, 0.0, p.y));
    }
}

// ============================================================================ 3. shopping street

fn shotengai(k: &mut Kit) {
    k.info.title = "夜の商店街";
    k.info.spawn = Vec3::new(0.0, 0.0, 32.0);
    k.info.spawn_yaw = PI;
    // flush with the shop facades (±4.4 minus CAT_R) and aligned with the far end of the street (-28.0)
    k.info.bounds = (Vec2::new(-4.2, -27.6), Vec2::new(4.2, 34.0));
    k.info.sky = srgb(30, 16, 22);
    k.info.fog = srgb(46, 26, 30);
    k.info.fog_density = 0.028;
    k.info.ambient = (srgb(170, 120, 120), 26.0);
    k.info.moon = (Vec3::new(0.3, 0.7, 0.4), srgb(150, 170, 255), 40.0);
    k.info.moon_shadows = false;

    // rain-wet asphalt: scanned albedo/normal with the roughness pushed way down
    let wet = k.pbr("asphalt_02", 3.0, srgb(110, 110, 118), 0.28);
    let curb = k.pbr("granite_tile", 1.0, srgb(170, 170, 170), 0.8);
    let pole = k.mat(srgb(110, 108, 100), 0.8);
    let wire = k.mat(srgb(15, 15, 15), 0.6);
    k.ground(Vec3::ZERO, Vec2::new(14.0, 80.0), &wet);
    // low flush granite edge strip tucked neatly against the shopfronts (no 12 cm step clipping props/paws)
    k.cube(Vec3::new(-4.22, 0.015, -1.0), Vec3::new(0.34, 0.03, 66.0), &curb);
    k.cube(Vec3::new(4.22, 0.015, -1.0), Vec3::new(0.34, 0.03, 66.0), &curb);

    let street_treats = [
        Vec2::new(1.5, 20.0), Vec2::new(-2.5, 13.0), Vec2::new(2.8, 6.0), Vec2::new(-1.0, -1.0),
        Vec2::new(2.0, -8.0), Vec2::new(-2.8, -14.0), Vec2::new(0.5, -20.0), Vec2::new(-1.8, -25.0),
    ];
    let pole_zs = [18.0f32, 2.0, -14.0];

    let m = ShopMats::new(k);
    let kinds = [
        ShopKind::Izakaya, ShopKind::Konbini, ShopKind::Ramen, ShopKind::Wagashi, ShopKind::Snack,
        ShopKind::Books, ShopKind::Sushi, ShopKind::GameCenter, ShopKind::Shutter, ShopKind::Takoyaki,
        ShopKind::Kimono, ShopKind::Drugstore, ShopKind::Laundry, ShopKind::Cafe, ShopKind::Tobacco,
    ];
    let mut n = 0usize;
    let street_end = -28.0f32;
    for side in [-1.0f32, 1.0] {
        let mut z = 26.0;
        while z > street_end + 0.05 {
            let kind = kinds[(n * 7 + if side > 0.0 { 3 } else { 0 }) % kinds.len()];
            n += 1;
            let mut w = match kind {
                ShopKind::Tobacco | ShopKind::Snack => k.rng.random_range(3.2..3.8),
                ShopKind::Konbini | ShopKind::GameCenter | ShopKind::Drugstore => k.rng.random_range(6.0..7.2),
                _ => k.rng.random_range(4.2..5.4),
            };
            // finish both sides symmetrically at street_end with no tiny sliver shop
            if z - street_end < w + 3.2 {
                w = z - street_end;
            }
            shop(k, &m, kind, side, z - w / 2.0, w, &pole_zs, &street_treats);
            z -= w;
        }
    }

    // festival lantern strings across the street (glow only; a few real lights)
    let lantern_glow = k.sky_glow(srgb(255, 150, 70), 260.0);
    let lantern_mesh = k.meshes.add(Sphere::new(0.13).mesh().uv(12, 8));
    let mut z = 22.0;
    let mut j = 0;
    while z > -24.0 {
        for t in 1..12 {
            let t = t as f32 / 12.0;
            let x = -4.3 + 8.6 * t;
            let y = 5.6 - 0.7 * (1.0 - (2.0 * t - 1.0).powi(2));
            k.cmd.spawn((
                Mesh3d(lantern_mesh.clone()),
                MeshMaterial3d(lantern_glow.clone()),
                Transform::from_xyz(x, y - 0.18, z).with_scale(Vec3::new(1.0, 1.3, 1.0)),
                super::GameEntity,
            ));
        }
        k.cube(Vec3::new(0.0, 5.3, z), Vec3::new(8.6, 0.015, 0.015), &wire);
        if j % 2 == 0 {
            k.light(Vec3::new(0.0, 5.0, z), srgb(255, 150, 80), 9_000.0, 6.0, false);
        }
        j += 1;
        z -= 6.0;
    }
    // utility poles + sagging wires
    for z in pole_zs {
        for x in [-3.7f32, 3.7] {
            k.pillar(Vec3::new(x, 0.0, z), 0.13, 9.0, &pole);
            k.cube(Vec3::new(x, 8.2, z), Vec3::new(1.2, 0.1, 0.1), &pole);
            k.block_circle(x, z, 0.14);
        }
    }
    for y in [8.25f32, 7.9] {
        for x in [-3.7f32, 3.7] {
            k.cube(Vec3::new(x, y, 2.0), Vec3::new(0.02, 0.02, 32.0), &wire);
        }
    }
    // gateway arch with the street's name
    let arch = k.mat(srgb(60, 40, 30), 0.6);
    for x in [-3.9f32, 3.9] {
        k.pillar(Vec3::new(x, 0.0, 28.5), 0.2, 6.5, &arch);
        k.block_circle(x, 28.5, 0.21);
    }
    let gate = k.sign("夜市 商店街", UVec2::new(1024, 200), srgb(120, 20, 18), srgb(250, 225, 160), 130.0, false, true, 70.0);
    k.cube(Vec3::new(0.0, 6.2, 28.5), Vec3::new(8.4, 1.3, 0.25), &arch);
    k.panel(Vec3::new(0.0, 6.2, 28.64), Vec2::new(8.2, 1.2), 0.0, &gate);
    sky::build(k, Sky::CityGlow, Vec3::new(0.3, 0.7, 0.4));
    for p in street_treats {
        k.treat(Vec3::new(p.x, 0.0, p.y));
    }
}

// ---------------------------------------------------------------------------- shops

#[derive(Clone, Copy, PartialEq, Eq)]
enum ShopKind {
    Izakaya, Ramen, Konbini, Wagashi, Sushi, Snack, Books, Drugstore, GameCenter, Kimono,
    Shutter, Takoyaki, Tobacco, Laundry, Cafe,
}

struct ShopMats {
    cedar: Handle<StandardMaterial>,
    dark_cedar: Handle<StandardMaterial>,
    hinoki: Handle<StandardMaterial>,
    plaster: Handle<StandardMaterial>,
    tiles_modern: Handle<StandardMaterial>,
    roof: Handle<StandardMaterial>,
    koshi: Handle<StandardMaterial>,
    shutter: Handle<StandardMaterial>,
    window_warm: Handle<StandardMaterial>,
    window_dark: Handle<StandardMaterial>,
    window_cool: Handle<StandardMaterial>,
    ac: Handle<StandardMaterial>,
    black: Handle<StandardMaterial>,
}

impl ShopMats {
    fn new(k: &mut Kit) -> Self {
        let lattice = k.image(128, 128, |x, _| if x % 16 < 5 { [70, 44, 26, 255] } else { [120, 92, 64, 255] });
        let lattice_em = k.image(128, 128, |x, _| if x % 16 < 5 { [0, 0, 0, 255] } else { [255, 190, 120, 255] });
        let shutter_tex = k.image(64, 64, |_, y| {
            let v = 150 + ((y % 8) as i32 - 4).unsigned_abs() as u8 * 9;
            [v, v, (v as f32 * 1.03) as u8, 255]
        });
        Self {
            cedar: k.pbr("japanese_cedar_planks", 1.2, srgb(140, 100, 82), 0.7),
            dark_cedar: k.pbr("japanese_cedar_planks", 1.2, srgb(45, 35, 32), 0.7),
            hinoki: k.pbr("hinoki_planks", 1.2, srgb(220, 200, 175), 0.7),
            plaster: k.pbr("concrete_wall_008", 2.0, srgb(235, 228, 214), 0.9),
            tiles_modern: k.pbr("concrete_wall_008", 1.5, srgb(170, 180, 190), 0.6),
            roof: k.pbr("grey_roof_tiles_02", 1.0, srgb(110, 115, 125), 0.6),
            koshi: k.textured(lattice, Some((lattice_em, 2.0)), 0.7),
            shutter: k.textured(shutter_tex, None, 0.6),
            window_warm: k.glow(srgb(255, 214, 160), 3.0),
            window_dark: k.mat(srgb(18, 20, 28), 0.15),
            window_cool: k.glow(srgb(225, 240, 255), 5.0),
            ac: k.mat(srgb(200, 200, 195), 0.6),
            black: k.mat(srgb(15, 13, 12), 0.6),
        }
    }
}

/// One shop on either side of the street. `side` = -1 (left, facing +X) or +1 (right).
#[allow(clippy::too_many_arguments)]
fn shop(k: &mut Kit, m: &ShopMats, kind: ShopKind, side: f32, zc: f32, w: f32, pole_zs: &[f32], treats: &[Vec2]) {
    let face = side * 4.4;                      // facade plane x
    let out = -side;                            // direction toward the street
    let yaw = if side < 0.0 { FRAC_PI_2 } else { -FRAC_PI_2 }; // panels facing the street
    let depth = 6.0;
    let modern = matches!(kind, ShopKind::Konbini | ShopKind::Drugstore | ShopKind::GameCenter | ShopKind::Laundry);
    let floors = match kind {
        ShopKind::Konbini | ShopKind::Takoyaki | ShopKind::Tobacco => 1,
        ShopKind::GameCenter | ShopKind::Drugstore => 3,
        _ => if k.rng.random::<f32>() < 0.3 { 3 } else { 2 },
    };
    let height = 3.4 + (floors - 1) as f32 * 2.9;
    let body = if modern { &m.tiles_modern } else if matches!(kind, ShopKind::Wagashi | ShopKind::Kimono) { &m.plaster } else { &m.cedar };
    k.cube(Vec3::new(face + side * depth / 2.0, height / 2.0, zc), Vec3::new(depth, height, w - 0.08), body);
    k.block_rect(Vec3::new(face + side * depth / 2.0, 0.0, zc), Vec3::new(depth, 1.0, w));
    // dx = distance in front of the wall. Shop fronts stand >= 8 cm proud of the wall and
    // panels >= 6 cm in front of those: coplanar faces z-fought and flickered at a distance.
    let at = |dx: f32, y: f32, dz: f32| Vec3::new(face + out * dx, y, zc + dz);

    // upper floors: windows, AC units, the odd balcony
    for f in 1..floors {
        let y = 3.4 + (f - 1) as f32 * 2.9 + 1.4;
        let n = ((w - 0.8) / 1.5).floor().max(1.0) as i32;
        for i in 0..n {
            let dz = -((n - 1) as f32) * 0.75 + i as f32 * 1.5;
            let r: f32 = k.rng.random();
            let mat = if r < 0.45 { &m.window_warm } else if r < 0.6 { &m.window_cool } else { &m.window_dark };
            k.panel(at(0.15, y, dz), Vec2::new(1.1, 1.2), yaw, mat);
        }
        if modern || k.rng.random::<f32>() < 0.5 {
            k.cube(at(0.25, y - 0.45, w / 2.0 - 0.6), Vec3::new(0.45, 0.5, 0.7), &m.ac);
        }
    }
    // roofline: tiled eave for old shops, flat parapet + rooftop sign frame for modern ones
    if modern {
        k.cube(Vec3::new(face + side * depth / 2.0, height + 0.25, zc), Vec3::new(depth + 0.1, 0.5, w), &m.tiles_modern);
    } else {
        k.cube_rot(Vec3::new(face + out * 0.55, 3.35, zc), Vec3::new(1.4, 0.12, w + 0.2), Quat::from_rotation_z(side * 0.35), &m.roof);
        k.cube_rot(Vec3::new(face + side * 1.2, height + 0.4, zc), Vec3::new(3.6, 0.16, w + 0.3), Quat::from_rotation_z(side * 0.45), &m.roof);
    }

    let gw = w - 0.5; // ground-floor frontage width
    // light budget: lots of overlapping point lights made the renderer drop frames (flashing),
    // so only about half the shops get a real light; the rest glow with emissive surfaces only
    let lit = k.rng.random::<f32>() < 0.5 || matches!(kind, ShopKind::Konbini | ShopKind::Izakaya);
    match kind {
        ShopKind::Izakaya => {
            k.cube(at(0.03, 1.5, 0.0), Vec3::new(0.1, 3.0, gw), &m.koshi);
            let noren = k.sign("酒", UVec2::new(256, 256), srgb(28, 40, 92), srgb(245, 240, 230), 180.0, false, true, 4.0);
            k.panel(at(0.24, 2.45, 0.0), Vec2::new(1.6, 0.9), yaw, &noren);
            for dz in [-gw / 2.0 + 0.4, gw / 2.0 - 0.4] {
                chochin(k, at(0.5, 2.6, dz), 0.3, srgb(255, 60, 35), 260.0, 0.0, true);
            }
            if lit { k.light(at(0.8, 2.4, 0.0), srgb(255, 110, 60), 7_000.0, 4.5, false); }
            let leaf = k.mat(srgb(60, 85, 40), 0.9);
            k.ball(at(0.5, 3.0, 0.0), 0.32, &leaf); // sugidama: brewery cedar ball
            let kan = k.sign("居酒屋 たぬき", UVec2::new(160, 640), srgb(250, 245, 230), srgb(30, 20, 20), 100.0, true, true, 5.8);
            k.panel(at(0.6, 4.6, w / 2.0 - 0.5), Vec2::new(0.5, 2.0), 0.0, &kan);
        }
        ShopKind::Ramen => {
            k.panel(at(0.14, 1.5, 0.0), Vec2::new(gw, 2.6), yaw, &m.window_warm);
            let sign = k.sign("ラーメン", UVec2::new(768, 192), srgb(250, 200, 40), srgb(200, 20, 20), 150.0, false, false, 10.0);
            k.panel(at(0.22, 3.0, 0.0), Vec2::new(gw * 0.9, 0.75), yaw, &sign);
            let noren = k.sign("らぁめん", UVec2::new(512, 192), srgb(170, 25, 25), srgb(250, 240, 230), 110.0, false, true, 4.0);
            k.panel(at(0.27, 2.3, 0.0), Vec2::new(2.2, 0.7), yaw, &noren);
            if lit { k.light(at(0.9, 2.2, 0.0), srgb(255, 200, 140), 8_000.0, 4.5, false); }
        }
        ShopKind::Konbini => {
            k.panel(at(0.14, 1.4, 0.0), Vec2::new(gw, 2.6), yaw, &m.window_cool);
            for (y, c) in [(2.95, srgb(20, 140, 70)), (3.15, srgb(30, 90, 200)), (3.35, srgb(240, 140, 30))] {
                let band = k.glow(c, 6.0);
                k.cube(at(0.13, y, 0.0), Vec3::new(0.06, 0.18, w - 0.1), &band);
            }
            let sign = k.sign("まいにちマート", UVec2::new(1024, 192), srgb(250, 250, 250), srgb(20, 110, 60), 120.0, false, false, 10.0);
            k.panel(at(0.22, 3.85, 0.0), Vec2::new(gw * 0.85, 0.5), yaw, &sign);
            if lit { k.light(at(1.2, 2.5, 0.0), srgb(225, 240, 255), 22_000.0, 4.5, false); }
        }
        ShopKind::Wagashi => {
            k.cube(at(0.05, 0.6, 0.0), Vec3::new(0.06, 1.2, gw), &m.black);
            k.panel(at(0.14, 1.9, 0.0), Vec2::new(gw * 0.6, 1.2), yaw, &m.window_warm);
            let noren = k.sign("甘", UVec2::new(256, 256), srgb(210, 120, 140), srgb(255, 250, 245), 180.0, false, true, 4.0);
            k.panel(at(0.24, 2.5, gw * 0.32), Vec2::new(1.2, 0.8), yaw, &noren);
            let kan = k.sign("和菓子", UVec2::new(512, 160), srgb(40, 30, 25), srgb(240, 220, 170), 110.0, false, true, 5.0);
            k.panel(at(0.17, 3.0, 0.0), Vec2::new(1.8, 0.5), yaw, &kan);
            if lit { k.light(at(0.8, 2.0, 0.0), srgb(255, 210, 160), 4_000.0, 4.5, false); }
        }
        ShopKind::Sushi => {
            k.cube(at(0.05, 1.5, 0.0), Vec3::new(0.06, 3.0, gw), &m.hinoki);
            k.panel(at(0.14, 1.6, -gw * 0.25), Vec2::new(gw * 0.4, 1.5), yaw, &m.window_warm);
            let noren = k.sign("寿司", UVec2::new(512, 256), srgb(245, 245, 240), srgb(20, 20, 30), 170.0, false, true, 6.0);
            k.panel(at(0.24, 2.35, gw * 0.2), Vec2::new(1.6, 0.85), yaw, &noren);
            chochin(k, at(0.5, 2.7, gw / 2.0 - 0.3), 0.28, srgb(255, 240, 210), 200.0, 4_500.0, false);
        }
        ShopKind::Snack => {
            k.cube(at(0.05, 1.5, 0.0), Vec3::new(0.06, 3.0, gw), &m.dark_cedar);
            let neon = k.sign("スナック 夢", UVec2::new(640, 160), srgb(10, 5, 20), srgb(255, 90, 220), 110.0, false, false, 21.7);
            k.panel(at(0.22, 2.9, 0.0), Vec2::new(2.0, 0.5), yaw, &neon);
            let door = k.glow(srgb(170, 80, 220), 3.0);
            k.panel(at(0.14, 1.1, 0.0), Vec2::new(0.9, 2.1), yaw, &door);
            if lit { k.light(at(0.6, 2.6, 0.0), srgb(220, 90, 255), 4_000.0, 4.5, false); }
        }
        ShopKind::Books => {
            let spines = k.image(256, 128, |x, y| {
                let shelf = y % 32 < 3;
                let book = (x / 7) as u32;
                let h = book.wrapping_mul(2_654_435_761u32) >> 24;
                if shelf { [60, 40, 25, 255] } else { [(80 + h % 150) as u8, (50 + (h * 7) % 120) as u8, (40 + (h * 13) % 100) as u8, 255] }
            });
            let shelf = k.textured(spines.clone(), Some((spines, 1.6)), 0.6);
            k.cube_unit_uv(at(0.06, 1.4, 0.0), Vec3::new(0.04, 2.4, gw), Quat::IDENTITY, &shelf);
            let kan = k.sign("古書 ふくろう堂", UVec2::new(768, 160), srgb(30, 45, 35), srgb(230, 220, 180), 100.0, false, true, 5.0);
            k.panel(at(0.17, 3.0, 0.0), Vec2::new(gw * 0.8, 0.5), yaw, &kan);
            if lit { k.light(at(0.8, 2.2, 0.0), srgb(255, 205, 150), 4_500.0, 4.5, false); }
        }
        ShopKind::Drugstore => {
            k.panel(at(0.14, 1.4, 0.0), Vec2::new(gw, 2.6), yaw, &m.window_cool);
            let sign = k.sign("くすり", UVec2::new(512, 192), srgb(250, 220, 30), srgb(20, 40, 160), 150.0, false, false, 12.5);
            k.panel(at(0.22, 3.4, 0.0), Vec2::new(2.6, 0.9), yaw, &sign);
            let tall = k.sign("ドラッグ", UVec2::new(160, 512), srgb(20, 60, 170), srgb(255, 255, 255), 110.0, true, false, 12.5);
            k.panel(at(0.6, 6.0, w / 2.0 - 0.4), Vec2::new(0.6, 2.4), 0.0, &tall);
            if lit { k.light(at(1.2, 2.5, 0.0), srgb(235, 245, 255), 14_000.0, 4.5, false); }
        }
        ShopKind::GameCenter => {
            let wall = k.image(128, 128, |x, y| {
                let c = ((x / 16 + y / 16) % 4) as usize;
                [[255, 40, 160], [40, 220, 255], [255, 220, 40], [120, 60, 255]][c].map(|v: u8| v).into_iter().chain([255]).collect::<Vec<u8>>().try_into().unwrap()
            });
            let neon_wall = k.textured(wall.clone(), Some((wall, 3.5)), 0.4);
            k.cube_unit_uv(at(0.06, 1.4, 0.0), Vec3::new(0.04, 2.6, gw), Quat::IDENTITY, &neon_wall);
            let sign = k.sign("ゲームセンター", UVec2::new(1024, 192), srgb(15, 5, 30), srgb(80, 255, 240), 130.0, false, false, 25.0);
            k.panel(at(0.22, 3.6, 0.0), Vec2::new(gw * 0.9, 0.7), yaw, &sign);
            // crane games out front (skip any slot that would intersect a utility pole)
            let glass = k.glow(srgb(200, 230, 255), 2.0);
            for dz in [-1.2f32, 1.2] {
                let cz = zc + dz;
                if pole_zs.iter().any(|&pz| (cz - pz).abs() < 0.85) {
                    continue;
                }
                k.cube(at(0.6, 0.9, dz), Vec3::new(0.8, 1.8, 0.8), &glass);
                k.block_rect(at(0.6, 0.0, dz), Vec3::new(0.8, 1.0, 0.8));
            }
            if lit { k.light(at(1.2, 2.5, 0.0), srgb(255, 100, 230), 12_000.0, 4.5, false); }
        }
        ShopKind::Kimono => {
            k.cube(at(0.05, 1.5, 0.0), Vec3::new(0.06, 3.0, gw), &m.dark_cedar);
            for (i, c) in [srgb(170, 30, 60), srgb(40, 70, 140), srgb(220, 170, 60)].into_iter().enumerate() {
                let cloth = k.glow(c, 1.2);
                k.panel(at(0.14, 1.6, -gw * 0.3 + i as f32 * gw * 0.3), Vec2::new(gw * 0.25, 1.8), yaw, &cloth);
            }
            let kan = k.sign("呉服", UVec2::new(512, 192), srgb(20, 15, 12), srgb(230, 200, 120), 140.0, false, true, 4.2);
            k.panel(at(0.17, 3.0, 0.0), Vec2::new(1.6, 0.55), yaw, &kan);
            if lit { k.light(at(0.8, 2.2, 0.0), srgb(255, 220, 180), 3_500.0, 4.5, false); }
        }
        ShopKind::Shutter => {
            k.cube_unit_uv(at(0.06, 1.5, 0.0), Vec3::new(0.05, 3.0, gw), Quat::IDENTITY, &m.shutter);
            let note = k.sign("貸店舗", UVec2::new(256, 128), srgb(250, 250, 240), srgb(200, 30, 30), 70.0, false, false, 6.0);
            k.panel(at(0.17, 1.6, 0.0), Vec2::new(0.6, 0.3), yaw, &note);
        }
        ShopKind::Takoyaki => {
            // open stall with a striped awning
            let stripes = k.image(64, 8, |x, _| if (x / 8) % 2 == 0 { [220, 40, 40, 255] } else { [245, 240, 230, 255] });
            let awning = k.textured(stripes, None, 0.8);
            k.cube_rot(at(0.7, 2.6, 0.0), Vec3::new(1.6, 0.06, gw), Quat::from_rotation_z(-side * 0.3), &awning);
            k.cube(at(0.26, 0.5, 0.0), Vec3::new(0.52, 1.0, gw * 0.8), &m.cedar);
            k.block_rect(at(0.26, 0.0, 0.0), Vec3::new(0.52, 1.0, gw * 0.8));
            k.panel(at(0.10, 1.7, 0.0), Vec2::new(gw, 1.6), yaw, &m.window_warm);
            let sign = k.sign("たこ焼き", UVec2::new(512, 160), srgb(250, 240, 220), srgb(200, 60, 20), 120.0, false, true, 5.0);
            k.panel(at(0.54, 1.02, 0.0), Vec2::new(1.6, 0.4), yaw, &sign);
            if lit { k.light(at(0.8, 2.2, 0.0), srgb(255, 190, 120), 6_000.0, 4.5, false); }
        }
        ShopKind::Tobacco => {
            k.cube(at(0.05, 1.5, 0.0), Vec3::new(0.06, 3.0, gw), &m.plaster);
            k.panel(at(0.14, 1.3, 0.0), Vec2::new(1.4, 0.9), yaw, &m.window_warm);
            let sign = k.sign("たばこ", UVec2::new(512, 160), srgb(200, 20, 20), srgb(255, 255, 255), 120.0, false, false, 7.5);
            k.panel(at(0.20, 2.3, 0.0), Vec2::new(1.4, 0.45), yaw, &sign);
        }
        ShopKind::Laundry => {
            let washers = k.image(256, 64, |x, y| {
                let cx = (x % 64) as f32 - 32.0;
                let cy = y as f32 - 32.0;
                let r = (cx * cx + cy * cy).sqrt();
                if r < 18.0 { [40, 50, 70, 255] } else if r < 22.0 { [150, 160, 170, 255] } else { [240, 242, 245, 255] }
            });
            let wall = k.textured(washers.clone(), Some((washers, 3.5)), 0.3);
            k.cube_unit_uv(at(0.06, 1.0, 0.0), Vec3::new(0.04, 1.2, gw), Quat::IDENTITY, &wall);
            k.panel(at(0.14, 2.2, 0.0), Vec2::new(gw, 1.0), yaw, &m.window_cool);
            let sign = k.sign("コインランドリー", UVec2::new(1024, 160), srgb(30, 120, 200), srgb(255, 255, 255), 110.0, false, false, 10.0);
            k.panel(at(0.22, 3.05, 0.0), Vec2::new(gw * 0.9, 0.45), yaw, &sign);
            if lit { k.light(at(1.0, 2.4, 0.0), srgb(230, 240, 255), 10_000.0, 4.5, false); }
        }
        ShopKind::Cafe => {
            k.cube(at(0.05, 1.5, 0.0), Vec3::new(0.06, 3.0, gw), &m.hinoki);
            k.panel(at(0.14, 1.5, 0.0), Vec2::new(gw * 0.7, 1.9), yaw, &m.window_warm);
            let green = k.mat(srgb(30, 80, 50), 0.8);
            k.cube_rot(at(0.6, 2.7, 0.0), Vec3::new(1.3, 0.05, gw * 0.8), Quat::from_rotation_z(-side * 0.3), &green);
            let sign = k.sign("喫茶 ひだまり", UVec2::new(768, 160), srgb(40, 25, 18), srgb(240, 220, 170), 110.0, false, true, 5.8);
            k.panel(at(0.17, 3.15, 0.0), Vec2::new(gw * 0.8, 0.45), yaw, &sign);
            let board = k.sign("本日の\nケーキ", UVec2::new(256, 320), srgb(25, 35, 30), srgb(240, 240, 230), 60.0, false, false, 4.0);
            let bz = gw / 2.0 - 0.4;
            k.cube(at(0.85, 0.36, bz), Vec3::new(0.12, 0.72, 0.52), &m.dark_cedar);
            k.panel(at(0.92, 0.38, bz), Vec2::new(0.48, 0.62), yaw, &board);
            k.block_rect(at(0.85, 0.0, bz), Vec3::new(0.18, 0.72, 0.52));
            if lit { k.light(at(0.8, 2.2, 0.0), srgb(255, 200, 140), 5_000.0, 4.5, false); }
        }
    }

    // street clutter in front of some shops (skip shops that already have protruding front furniture,
    // keep clear of utility poles & treats, and leave plants non-colliding)
    let front = face + out * 0.6;
    let roll = k.rng.random_range(0..6);
    if matches!(kind, ShopKind::Takoyaki | ShopKind::GameCenter) {
        return;
    }
    let z_hi = zc + w / 2.0 - 0.65;
    let z_lo = zc - w / 2.0 + 0.65;
    let clear_for = |x: f32, z: f32| {
        !pole_zs.iter().any(|&pz| (z - pz).abs() < 1.15)
            && !near_any(Vec2::new(x, z), treats, 1.0)
            && !(kind == ShopKind::Cafe && (z - (zc + gw / 2.0 - 0.4)).abs() < 0.9)
    };
    match roll {
        0 if clear_for(front, z_hi) => {
            scan(k, "wine_barrel_01", Vec3::new(front, 0.0, z_hi), 0.9, true);
        }
        1 if clear_for(front, z_lo) => {
            scan(k, "potted_plant_02", Vec3::new(front, 0.0, z_lo), 0.9, false);
        }
        2 => {
            if clear_for(front, z_hi) {
                k.model("wooden_crate_01", 0, Vec3::new(face + out * 0.32, 0.0, z_hi), yaw, 1.0, true);
            }
            if clear_for(front, z_lo) {
                scan(k, "planter_pot_clay", Vec3::new(front, 0.0, z_lo), 1.2, false);
            }
        }
        3 if !modern && clear_for(face + out * 0.42, z_hi) => {
            vending_machine(k, Vec3::new(face + out * 0.42, 0.0, z_hi), yaw);
        }
        _ => {}
    }
}
