//! Procedural night skies painted into an equirectangular texture on a sky dome.
//!
//! * `Moon`       - shrine: a big bright full moon with a soft halo and moonlit cloud wisps
//! * `MilkyWay`   - campus: a dense star field crossed by the galactic band and its dust lanes
//! * `CityGlow`   - shopping street: light pollution, sodium-orange horizon fading to violet

use std::f32::consts::{PI, TAU};

use bevy::asset::RenderAssetUsages;
use bevy::light::NotShadowCaster;
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};

use super::kit::Kit;
use super::GameEntity;

#[derive(Clone, Copy)]
pub enum Sky {
    Moon,
    MilkyWay,
    CityGlow,
}

/// Turns to face the camera every frame (moon halo).
#[derive(Component)]
pub struct Billboard;

// ---------------------------------------------------------------------------- noise
fn hash(x: i32, y: i32, z: i32) -> f32 {
    let mut h = (x as u32).wrapping_mul(374_761_393)
        ^ (y as u32).wrapping_mul(668_265_263)
        ^ (z as u32).wrapping_mul(2_147_483_647);
    h = (h ^ (h >> 13)).wrapping_mul(1_274_126_177);
    ((h ^ (h >> 16)) & 0xffff) as f32 / 65535.0
}

fn value_noise(p: Vec3) -> f32 {
    let i = p.floor();
    let f = p - i;
    let u = f * f * (Vec3::splat(3.0) - 2.0 * f);
    let (x, y, z) = (i.x as i32, i.y as i32, i.z as i32);
    let mut acc = 0.0;
    for dz in 0..2 {
        for dy in 0..2 {
            for dx in 0..2 {
                let w = (if dx == 1 { u.x } else { 1.0 - u.x })
                    * (if dy == 1 { u.y } else { 1.0 - u.y })
                    * (if dz == 1 { u.z } else { 1.0 - u.z });
                acc += w * hash(x + dx, y + dy, z + dz);
            }
        }
    }
    acc
}

fn fbm(p: Vec3, octaves: u32) -> f32 {
    let (mut a, mut f, mut sum, mut norm) = (1.0, 1.0, 0.0, 0.0);
    for _ in 0..octaves {
        sum += a * value_noise(p * f);
        norm += a;
        a *= 0.5;
        f *= 2.03;
    }
    sum / norm
}

fn smoothstep(e0: f32, e1: f32, x: f32) -> f32 {
    let t = ((x - e0) / (e1 - e0)).clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}

/// World direction of an equirect texel, matching the dome's orientation (see `spawn_dome`).
fn texel_dir(u: f32, v: f32) -> Vec3 {
    let a = u * TAU;
    let e = PI / 2.0 - v * PI;
    Vec3::new(e.cos() * a.cos(), e.sin(), -e.cos() * a.sin())
}

fn paint(w: u32, h: u32, f: impl Fn(Vec3) -> Vec3 + Sync) -> Vec<u8> {
    let mut data = vec![0u8; (w * h * 4) as usize];
    data.chunks_mut((w * 4) as usize).enumerate().for_each(|(y, row)| {
        let v = (y as f32 + 0.5) / h as f32;
        for x in 0..w as usize {
            let u = (x as f32 + 0.5) / w as f32;
            let c = f(texel_dir(u, v));
            // values above 1 are clamped; the material's emissive scale sets the brightness
            let to8 = |c: f32| (c.clamp(0.0, 1.0).powf(1.0 / 2.2) * 255.0) as u8;
            row[x * 4..x * 4 + 4].copy_from_slice(&[to8(c.x), to8(c.y), to8(c.z), 255]);
        }
    });
    data
}

fn stars(d: Vec3, density: f32, seed: i32) -> f32 {
    // sharp points from a high-frequency lattice, a few bright, most faint
    let p = d * 420.0;
    let cell = p.floor();
    let r = hash(cell.x as i32 + seed, cell.y as i32, cell.z as i32);
    if r > 1.0 - density {
        let centre = cell + Vec3::new(
            hash(cell.x as i32, cell.y as i32 + 7, cell.z as i32),
            hash(cell.x as i32 + 3, cell.y as i32, cell.z as i32),
            hash(cell.x as i32, cell.y as i32, cell.z as i32 + 11),
        );
        let dist = (p - centre).length();
        let bright = ((r - (1.0 - density)) / density).powf(3.0) * 1.6 + 0.25;
        bright * (1.0 - dist / 0.55).max(0.0).powf(2.0)
    } else {
        0.0
    }
}

// ---------------------------------------------------------------------------- skies
pub fn build(k: &mut Kit, sky: Sky, moon_dir: Vec3) {
    let moon_dir = moon_dir.normalize();
    let (w, h) = (1536u32, 768u32);
    let data = match sky {
        Sky::Moon => paint(w, h, |d| {
            let up = d.y.max(0.0);
            let base = Vec3::new(0.010, 0.016, 0.045).lerp(Vec3::new(0.035, 0.05, 0.10), (1.0 - up).powf(3.0));
            let m = d.dot(moon_dir).max(0.0);
            let halo = Vec3::new(0.55, 0.62, 0.8) * (m.powf(900.0) * 0.9 + m.powf(60.0) * 0.18 + m.powf(8.0) * 0.05);
            // thin wispy clouds, lit silver near the moon
            let c = fbm(d * Vec3::new(3.0, 9.0, 3.0) + Vec3::splat(4.0), 5);
            let cloud = smoothstep(0.52, 0.78, c) * smoothstep(0.05, 0.35, d.y) * (1.0 - smoothstep(0.75, 0.95, d.y));
            let cloud_col = Vec3::new(0.09, 0.10, 0.14) + Vec3::new(0.5, 0.55, 0.65) * m.powf(6.0);
            let s = stars(d, 0.0016, 1) * (1.0 - cloud) * (1.0 - m.powf(30.0)) * smoothstep(0.0, 0.2, d.y);
            base * (1.0 - cloud) + cloud_col * cloud + halo + Vec3::splat(s)
        }),
        Sky::MilkyWay => paint(w, h, |d| {
            let up = d.y.max(0.0);
            let base = Vec3::new(0.006, 0.009, 0.025).lerp(Vec3::new(0.03, 0.035, 0.07), (1.0 - up).powf(4.0));
            // galactic plane tilted across the sky
            // plane through the horizon straight ahead (-Z) rising diagonally overhead
            let n = Vec3::new(0.5, -1.0, -0.2).normalize();
            let dist = d.dot(n).abs();
            let band = (-(dist / 0.11).powi(2)).exp();
            let core = (-(dist / 0.06).powi(2)).exp() * (0.4 + 0.6 * d.dot(Vec3::new(0.0, 0.15, -1.0).normalize()).max(0.0));
            let glow = fbm(d * 7.0, 6);
            let dust = smoothstep(0.45, 0.7, fbm(d * 11.0 + Vec3::splat(9.0), 6)) * (-(dist / 0.05).powi(2)).exp();
            let milky = Vec3::new(0.30, 0.32, 0.42) * band * (0.15 + 0.7 * glow * glow)
                + Vec3::new(0.62, 0.52, 0.40) * core * 0.45;
            let milky = milky * (1.0 - 0.85 * dust);
            let s = stars(d, 0.004 + 0.012 * band, 2) * smoothstep(-0.02, 0.15, d.y);
            base + milky * smoothstep(-0.05, 0.25, d.y) + Vec3::splat(s)
        }),
        Sky::CityGlow => paint(w, h, |d| {
            let up = d.y.max(0.0);
            let zenith = Vec3::new(0.035, 0.022, 0.06);
            let mid = Vec3::new(0.16, 0.07, 0.10);
            let horizon = Vec3::new(0.55, 0.26, 0.12);
            let t = up.powf(0.45);
            let mut c = if t < 0.4 { horizon.lerp(mid, t / 0.4) } else { mid.lerp(zenith, (t - 0.4) / 0.6) };
            // drifting low haze lit from below
            let haze = fbm(d * Vec3::new(4.0, 10.0, 4.0) + Vec3::splat(2.0), 4);
            c += Vec3::new(0.18, 0.08, 0.05) * smoothstep(0.45, 0.8, haze) * (1.0 - smoothstep(0.1, 0.5, up));
            let s = stars(d, 0.0004, 3) * smoothstep(0.35, 0.7, up) * 0.6;
            c + Vec3::splat(s)
        }),
    };
    let image = k.images.add(Image::new(
        Extent3d { width: w, height: h, depth_or_array_layers: 1 },
        TextureDimension::D2,
        data,
        TextureFormat::Rgba8UnormSrgb,
        RenderAssetUsages::RENDER_WORLD,
    ));
    // emissive here is in display-referred units (not scaled down by the night exposure)
    let nits = match sky {
        Sky::Moon => 1.3,
        Sky::MilkyWay => 1.1,
        Sky::CityGlow => 1.1,
    };
    spawn_dome(k, image, nits);

    if let Sky::Moon = sky {
        moon(k, moon_dir);
    }
}

fn spawn_dome(k: &mut Kit, image: Handle<Image>, nits: f32) {
    let mat = k.mats.add(StandardMaterial {
        base_color: Color::BLACK,
        emissive: LinearRgba::rgb(nits, nits, nits),
        emissive_texture: Some(image),
        fog_enabled: false,
        cull_mode: None,
        double_sided: true,
        ..default()
    });
    let mesh = k.meshes.add(Sphere::new(400.0).mesh().uv(96, 48));
    k.cmd.spawn((
        Mesh3d(mesh),
        MeshMaterial3d(mat),
        // the UV sphere's poles sit on ±Z; tip it so the zenith is +Y
        Transform::from_rotation(Quat::from_rotation_x(-PI / 2.0)),
        NotShadowCaster,
        GameEntity,
    ));
}

fn moon(k: &mut Kit, dir: Vec3) {
    // lunar disc with maria
    let tex = k.image(256, 128, |x, y| {
        let d = texel_dir((x as f32 + 0.5) / 256.0, (y as f32 + 0.5) / 128.0);
        let maria = smoothstep(0.5, 0.68, fbm(d * 3.0 + Vec3::splat(1.5), 5));
        let craters = fbm(d * 18.0, 3);
        let v = (0.95 - 0.32 * maria) * (0.92 + 0.12 * craters);
        let c = (v * 255.0) as u8;
        [c, c, (v * 245.0) as u8, 255]
    });
    let disc = k.mats.add(StandardMaterial {
        base_color: Color::BLACK,
        emissive: LinearRgba::rgb(9.0, 8.8, 8.2),
        emissive_texture: Some(tex),
        fog_enabled: false,
        ..default()
    });
    let pos = dir * 300.0;
    let disc_mesh = k.meshes.add(Sphere::new(11.0).mesh().uv(48, 24));
    k.cmd.spawn((
        Mesh3d(disc_mesh),
        MeshMaterial3d(disc),
        Transform::from_translation(pos).looking_at(Vec3::ZERO, Vec3::Y),
        NotShadowCaster,
        GameEntity,
    ));
    // soft halo: an additive camera-facing quad behind the disc
    let halo_tex = k.image(256, 256, |x, y| {
        let u = (x as f32 + 0.5) / 128.0 - 1.0;
        let v = (y as f32 + 0.5) / 128.0 - 1.0;
        let r = (u * u + v * v).sqrt();
        let a = ((1.0 - r).max(0.0)).powf(2.6) * 0.9 + ((1.0 - r).max(0.0)).powf(10.0) * 0.6;
        let c = (a.min(1.0) * 255.0) as u8;
        [c, c, c, 255]
    });
    let halo = k.mats.add(StandardMaterial {
        base_color: Color::BLACK,
        emissive: LinearRgba::rgb(0.9, 1.0, 1.25),
        emissive_texture: Some(halo_tex),
        alpha_mode: AlphaMode::Add,
        fog_enabled: false,
        cull_mode: None,
        double_sided: true,
        ..default()
    });
    let quad = k.meshes.add(Rectangle::new(150.0, 150.0));
    k.cmd.spawn((
        Mesh3d(quad),
        MeshMaterial3d(halo),
        Transform::from_translation(dir * 310.0),
        Billboard,
        NotShadowCaster,
        GameEntity,
    ));
}
