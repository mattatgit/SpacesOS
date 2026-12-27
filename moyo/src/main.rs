mod contour;
mod player;
mod renderer;

use anyhow::{Context, Result};
use clap::{CommandFactory, Parser, error::ErrorKind};
use winit::event_loop::EventLoop;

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

    #[command(flatten)]
    contour: contour::Options,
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
    let options = Options::parse();
    if let Err(message) = options.contour.validate() {
        Options::command()
            .error(ErrorKind::ArgumentConflict, message)
            .exit();
    }
    let event_loop = EventLoop::new().context("start Moyo from a Wayland session")?;
    let mut app = player::App::new(options);
    event_loop.run_app(&mut app)?;
    app.finish()
}
