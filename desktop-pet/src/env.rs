//! Procedural environment cubemaps for image-based reflections. The cat's corneas are glossy
//! and additive, so what they reflect is what makes the eyes look wet and alive: a bright
//! window catch-light on the desktop, warm lantern glints at night.

use bevy::asset::RenderAssetUsages;
use bevy::prelude::*;
use bevy::render::render_resource::{
    Extent3d, TextureDimension, TextureFormat, TextureViewDescriptor, TextureViewDimension,
};

#[derive(Clone, Copy)]
pub enum Env {
    /// Softly lit room with a window up and to the left of the viewer.
    Room,
    /// Night: dark sky, warm glows near the horizon.
    Night,
}

/// IEEE 754 half from f32 (values here are finite and small; no NaN handling needed).
fn f16_bits(v: f32) -> u16 {
    let x = v.to_bits();
    let sign = ((x >> 16) & 0x8000) as u16;
    let exp = ((x >> 23) & 0xff) as i32 - 127 + 15;
    let mant = x & 0x7f_ffff;
    if exp <= 0 {
        return sign;
    }
    if exp >= 31 {
        return sign | 0x7bff;
    }
    sign | ((exp as u16) << 10) | ((mant >> 13) as u16)
}

/// Direction for a texel of cube face `f` (wgpu order +X,-X,+Y,-Y,+Z,-Z).
fn face_dir(f: usize, u: f32, v: f32) -> Vec3 {
    let (a, b) = (2.0 * u - 1.0, 2.0 * v - 1.0);
    match f {
        0 => Vec3::new(1.0, -b, -a),
        1 => Vec3::new(-1.0, -b, a),
        2 => Vec3::new(a, 1.0, b),
        3 => Vec3::new(a, -1.0, -b),
        4 => Vec3::new(a, -b, 1.0),
        _ => Vec3::new(-a, -b, -1.0),
    }
    .normalize()
}

fn radiance(env: Env, d: Vec3) -> Vec3 {
    match env {
        Env::Room => {
            let up = d.y;
            let mut c = if up > 0.0 {
                Vec3::new(0.20, 0.19, 0.18).lerp(Vec3::new(0.30, 0.29, 0.27), up)
            } else {
                Vec3::new(0.20, 0.19, 0.18).lerp(Vec3::new(0.08, 0.06, 0.05), -up)
            };
            // window: a bright rectangle with a cross mullion, toward the viewer, up-left
            let w = Vec3::new(-0.45, 0.35, 0.82).normalize();
            let right = Vec3::Y.cross(w).normalize();
            let wup = w.cross(right);
            if d.dot(w) > 0.0 {
                let p = d / d.dot(w);
                let (x, y) = (p.dot(right), p.dot(wup));
                if x.abs() < 0.34 && y.abs() < 0.26 {
                    let bar = x.abs() < 0.015 || y.abs() < 0.015;
                    c = if bar { Vec3::splat(0.3) } else { Vec3::new(60.0, 62.0, 66.0) };
                }
            }
            // soft fill from the right
            let f = Vec3::new(0.7, 0.15, 0.7).normalize();
            c += Vec3::new(1.4, 1.3, 1.2) * d.dot(f).max(0.0).powf(24.0);
            c
        }
        Env::Night => {
            let up = d.y;
            let mut c = Vec3::new(0.05, 0.035, 0.03).lerp(Vec3::new(0.012, 0.016, 0.04), up.clamp(0.0, 1.0));
            if up < 0.0 {
                c = c.lerp(Vec3::new(0.01, 0.01, 0.012), (-up).min(1.0));
            }
            // warm lantern glints scattered just above the horizon
            for (az, el, s) in [(0.3f32, 0.12f32, 1.0f32), (1.4, 0.2, 0.8), (2.6, 0.08, 1.2), (3.6, 0.16, 0.9), (4.7, 0.1, 1.1), (5.6, 0.22, 0.7)] {
                let l = Vec3::new(az.cos() * el.cos(), el.sin(), az.sin() * el.cos());
                c += Vec3::new(3.0, 1.6, 0.7) * s * d.dot(l).max(0.0).powf(400.0);
            }
            c
        }
    }
}

pub fn cubemap(images: &mut Assets<Image>, env: Env) -> Handle<Image> {
    let size = 128u32;
    let mut data = Vec::with_capacity((size * size * 6 * 8) as usize);
    for f in 0..6 {
        for y in 0..size {
            for x in 0..size {
                let d = face_dir(f, (x as f32 + 0.5) / size as f32, (y as f32 + 0.5) / size as f32);
                let c = radiance(env, d);
                for ch in [c.x, c.y, c.z, 1.0] {
                    data.extend_from_slice(&f16_bits(ch).to_le_bytes());
                }
            }
        }
    }
    let mut image = Image::new(
        Extent3d { width: size, height: size, depth_or_array_layers: 6 },
        TextureDimension::D2,
        data,
        TextureFormat::Rgba16Float,
        RenderAssetUsages::RENDER_WORLD,
    );
    image.texture_view_descriptor = Some(TextureViewDescriptor {
        dimension: Some(TextureViewDimension::Cube),
        ..default()
    });
    images.add(image)
}
