use clap::{Args, ValueEnum};

use super::palette::{line_colors, parse_hex_color};

#[derive(Clone, Copy, ValueEnum)]
enum Preset {
    Sparse,
    Dense,
}

#[derive(Args)]
#[group(skip)]
#[command(next_help_heading = "Cartographic")]
pub struct Options {
    /// Line configuration for Cartographic. Explicit density and weight override the preset.
    #[arg(long, value_enum, default_value = "sparse")]
    preset: Preset,

    /// Contour levels per elevation unit (4 to 80).
    #[arg(long, value_parser = clap::value_parser!(u32).range(4..=80))]
    contour_density: Option<u32>,

    /// Line width in pixels at a 1080-pixel short side (0.2 to 6).
    #[arg(long, value_parser = parse_weight)]
    line_weight: Option<f32>,

    /// Contour line opacity, as a percentage.
    #[arg(long, default_value_t = 100, value_parser = clap::value_parser!(u32).range(0..=100))]
    line_opacity: u32,

    /// Emphasize every Nth elevation level. Use 0 to disable major contours.
    #[arg(long, default_value_t = 0, value_parser = clap::value_parser!(u32).range(0..=32))]
    pub major_contour_interval: u32,

    /// Major contour width in pixels at a 1080-pixel short side (0.2 to 6).
    #[arg(long, default_value_t = 1.65, value_parser = parse_weight)]
    major_contour_weight: f32,

    /// Override the Cartographic background with a six-digit hex color.
    #[arg(long, value_name = "HEX", value_parser = parse_hex_color)]
    background_color: Option<u32>,

    /// Override the Cartographic ink with a six-digit hex color.
    #[arg(long, value_name = "HEX", value_parser = parse_hex_color)]
    line_color: Option<u32>,
}

impl Options {
    pub fn strokes(&self) -> [f32; 4] {
        let (density, weight) = match self.preset {
            Preset::Sparse => (15, 0.92),
            Preset::Dense => (34, 0.76),
        };
        [
            self.contour_density.unwrap_or(density) as f32,
            self.line_weight.unwrap_or(weight),
            self.line_opacity as f32 / 100.0,
            self.major_contour_weight,
        ]
    }

    pub fn colors<const N: usize>(&self, stops: &[u32]) -> [[f32; 4]; N] {
        line_colors(
            self.background_color.unwrap_or(stops[0]),
            self.line_color.unwrap_or(stops[1]),
        )
    }
}

fn parse_weight(input: &str) -> Result<f32, &'static str> {
    input
        .parse::<f32>()
        .ok()
        .filter(|weight| (0.2..=6.0).contains(weight))
        .ok_or("choose a line width between 0.2 and 6")
}
