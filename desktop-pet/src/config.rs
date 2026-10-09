use bevy::prelude::*;

/// Command-line options.
///
/// ```text
/// muffin-pet [--size <factor>] [--model <path.glb>] [--bottom <px>] [--speed <factor>]
/// ```
#[derive(Resource, Clone, Debug)]
pub struct Config {
    /// Window/cat size multiplier (1.0 = 340x260 logical px).
    pub size: f32,
    /// Load this glTF from disk instead of the built-in Muffin.
    pub model: Option<String>,
    /// Distance from the bottom of the screen to the cat's "floor", in logical px.
    pub bottom_margin: f32,
    /// Walking speed multiplier.
    pub speed: f32,
}

impl Default for Config {
    fn default() -> Self {
        Self {
            size: 1.0,
            model: None,
            bottom_margin: 0.0,
            speed: 1.0,
        }
    }
}

impl Config {
    pub fn from_args() -> Self {
        let mut cfg = Config::default();
        let mut args = std::env::args().skip(1);
        while let Some(arg) = args.next() {
            let mut value = || args.next().unwrap_or_else(|| usage(&format!("{arg} needs a value")));
            match arg.as_str() {
                "--size" => cfg.size = parse(&value(), "--size").clamp(0.3, 4.0),
                "--model" => cfg.model = Some(value()),
                "--bottom" => cfg.bottom_margin = parse(&value(), "--bottom"),
                "--speed" => cfg.speed = parse(&value(), "--speed").clamp(0.1, 5.0),
                "-h" | "--help" => usage(""),
                other => usage(&format!("unknown argument {other}")),
            }
        }
        cfg
    }

    pub fn window_size(&self) -> Vec2 {
        Vec2::new(340.0, 260.0) * self.size
    }
}

fn parse(s: &str, flag: &str) -> f32 {
    s.parse()
        .unwrap_or_else(|_| usage(&format!("{flag} expects a number, got {s}")))
}

fn usage(err: &str) -> ! {
    if !err.is_empty() {
        eprintln!("error: {err}\n");
    }
    eprintln!(
        "Muffin - a British Longhair desktop pet\n\n\
         usage: muffin-pet [--size <factor>] [--model <file.glb>] [--bottom <px>] [--speed <factor>]\n\n\
         mouse:  left-click to pet, drag to carry, right-click to sit / nap\n\
         keys:   Esc or Q (while focused) to quit"
    );
    std::process::exit(if err.is_empty() { 0 } else { 2 })
}
