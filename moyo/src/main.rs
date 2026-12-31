mod contour;
mod player;
mod renderer;
mod ridgeline;

use anyhow::{Context, Result};
use clap::{CommandFactory, Parser, error::ErrorKind};
use winit::event_loop::EventLoop;

#[derive(Clone, Copy, Debug, PartialEq, Eq, clap::ValueEnum)]
enum Artwork {
    Contour,
    Ridgeline,
}

#[derive(Parser)]
#[command(version, about)]
struct Options {
    /// Open a borderless fullscreen preview on the current monitor.
    #[arg(long)]
    fullscreen: bool,

    /// Frame rate limit (15, 30 or 60).
    #[arg(long, default_value_t = 30, value_parser = parse_fps)]
    fps: u32,

    /// Report frame intervals at five-second intervals and on exit.
    #[arg(long)]
    stats: bool,

    /// Measure for this many seconds. Esc cancels the run.
    #[arg(long, value_parser = clap::value_parser!(u32).range(1..))]
    benchmark: Option<u32>,

    /// Artwork to play.
    #[arg(long, value_enum, default_value = "contour")]
    artwork: Artwork,

    /// Reproduce a landscape. Live Range chooses a fresh seed at launch.
    #[arg(long)]
    seed: Option<u32>,

    /// Freeze at a precise playing time in seconds for visual comparison.
    #[arg(long, value_parser = parse_time, conflicts_with = "benchmark")]
    hold: Option<std::time::Duration>,

    /// Stroke width for Cartographic or Ridgeline.
    #[arg(long, value_parser = contour::parse_weight)]
    line_weight: Option<f32>,

    /// Six-digit hex stroke color for Cartographic or Ridgeline.
    #[arg(long, value_parser = contour::parse_hex_color)]
    line_color: Option<u32>,

    #[command(flatten)]
    ridgeline: ridgeline::Options,

    #[command(flatten)]
    contour: contour::Options,
}

impl Options {
    // Resolve once, before creating a window. A new surface or an output
    // resize must not restart the sequence. A held view uses the review seed.
    fn resolve_seed(&mut self) -> Result<()> {
        if self.artwork != Artwork::Ridgeline || self.ridgeline.study != ridgeline::Study::Range {
            return Ok(());
        }
        // Replaying the weighted stream visits every prior cycle. Reject
        // unbounded seeks before walking it or creating a Wayland window.
        if self
            .hold
            .is_some_and(|t| t.as_secs_f64() * self.ridgeline.speed > f64::from(u32::MAX))
        {
            anyhow::bail!("Range replay exceeds the 32-bit seconds timeline");
        }
        if self.seed.is_none() && self.hold.is_none() {
            use std::io::Read;
            let mut bytes = [0; 4];
            std::fs::File::open("/dev/urandom")?.read_exact(&mut bytes)?;
            self.seed = Some(u32::from_ne_bytes(bytes));
        }
        Ok(())
    }

    fn seed(&self) -> u32 {
        self.seed.unwrap_or_else(|| match self.artwork {
            Artwork::Contour => 17,
            Artwork::Ridgeline => self.ridgeline.study.defaults().seed,
        })
    }

    fn title(&self) -> String {
        match self.artwork {
            Artwork::Contour => format!("Contour {:?}", self.contour.treatment),
            Artwork::Ridgeline => format!("Ridgeline {:?}", self.ridgeline.study),
        }
    }
}

fn parse_time(value: &str) -> Result<std::time::Duration, &'static str> {
    value
        .parse()
        .ok()
        .and_then(|s| std::time::Duration::try_from_secs_f64(s).ok())
        .ok_or("choose a non-negative playing time in seconds")
}

fn parse_fps(value: &str) -> Result<u32, &'static str> {
    match value {
        "15" => Ok(15),
        "30" => Ok(30),
        "60" => Ok(60),
        _ => Err("choose 15, 30 or 60"),
    }
}

fn main() -> Result<()> {
    let mut options = Options::parse();
    let validation = match options.artwork {
        Artwork::Contour => options.contour.validate(),
        Artwork::Ridgeline => options.ridgeline.validate(options.line_weight),
    };
    if let Err(message) = validation {
        Options::command()
            .error(ErrorKind::ArgumentConflict, message)
            .exit();
    }
    options.resolve_seed()?;
    let event_loop = EventLoop::new().context("start Moyo from a Wayland session")?;
    let mut app = player::App::new(options);
    event_loop.run_app(&mut app)?;
    app.finish()
}
