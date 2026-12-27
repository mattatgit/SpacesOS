use std::str::FromStr;

use clap::ValueEnum;

#[derive(Clone, Copy, Default, ValueEnum)]
pub enum Palette {
    #[default]
    Mineral,
    Estuary,
    Ochre,
    InkOnPaper,
    Nocturnal,
    RustAndLime,
}

impl Palette {
    pub fn is_cartographic(self) -> bool {
        matches!(self, Self::InkOnPaper | Self::Nocturnal | Self::RustAndLime)
    }

    pub fn stops(self) -> &'static [u32] {
        match self {
            Self::Mineral => &[
                0xeeeae0, 0xdbd5c3, 0xc6c6b1, 0xb0b3a0, 0x96a18a, 0x7a8c79, 0x607568, 0x455b52,
                0x303e3b,
            ],
            Self::Estuary => &[
                0xebe7da, 0xd8dace, 0xc2cdca, 0xa7bfbc, 0x8aaea9, 0x6c9492, 0x547b7e, 0x41636c,
                0x304c59,
            ],
            Self::Ochre => &[
                0xf0e7d6, 0xe2d0b4, 0xd4b899, 0xc4a084, 0xb28872, 0x9c745f, 0x895e54, 0x744c48,
                0x553e40,
            ],
            Self::InkOnPaper => &[0xf0eee5, 0x44483f],
            Self::Nocturnal => &[0x171d1c, 0x788c82],
            Self::RustAndLime => &[0x8c3913, 0xe8ff3c],
        }
    }
}

#[derive(Clone)]
pub struct ColorStops(Vec<u32>);

impl ColorStops {
    pub fn stops(&self) -> &[u32] {
        &self.0
    }
}

impl FromStr for ColorStops {
    type Err = &'static str;

    fn from_str(input: &str) -> Result<Self, Self::Err> {
        let colors = input
            .split(',')
            .map(parse_hex_color)
            .collect::<Result<Vec<_>, _>>()?;
        if !(3..=9).contains(&colors.len()) {
            return Err("use 3 to 9 colors, starting with the background");
        }
        Ok(Self(colors))
    }
}

pub fn parse_hex_color(input: &str) -> Result<u32, &'static str> {
    let input = input.trim();
    let hex = input.strip_prefix('#').unwrap_or(input);
    if hex.len() != 6 || !hex.bytes().all(|byte| byte.is_ascii_hexdigit()) {
        return Err("use six-digit hex colors, for example #F0EEE5");
    }
    u32::from_str_radix(hex, 16).map_err(|_| "invalid hex color")
}

fn rgb(hex: u32) -> [f32; 3] {
    [16, 8, 0].map(|shift| ((hex >> shift) & 255) as f32 / 255.0)
}

fn linear(rgb: [f32; 3]) -> [f32; 4] {
    let [red, green, blue] = rgb.map(|v| {
        if v <= 0.04045 {
            v / 12.92
        } else {
            ((v + 0.055) / 1.055).powf(2.4)
        }
    });
    [red, green, blue, 1.0]
}

pub fn line_colors<const N: usize>(background: u32, ink: u32) -> [[f32; 4]; N] {
    let mut colors = [[0.0; 4]; N];
    colors[0] = linear(rgb(background));
    colors[1] = linear(rgb(ink));
    colors
}

pub fn band_colors<const N: usize>(stops: &[u32], bands: u32) -> [[f32; 4]; N] {
    let mut colors = [[0.0; 4]; N];
    colors[0] = linear(rgb(stops[0]));
    let land = &stops[1..];
    let intervals = land.len() - 1;
    for (band, color) in colors[1..=bands as usize].iter_mut().enumerate() {
        let position = band as f32 * intervals as f32 / (bands - 1) as f32;
        let index = position.floor() as usize;
        let left = rgb(land[index]);
        let right = rgb(land[(index + 1).min(intervals)]);
        *color = linear(std::array::from_fn(|channel| {
            left[channel] + (right[channel] - left[channel]) * position.fract()
        }));
    }
    colors
}
