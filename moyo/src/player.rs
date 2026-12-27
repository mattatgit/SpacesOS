use std::{
    sync::Arc,
    time::{Duration, Instant},
};

use anyhow::{Context, Result};
use winit::{
    application::ApplicationHandler,
    dpi::{LogicalSize, PhysicalPosition},
    event::{ElementState, WindowEvent},
    event_loop::{ActiveEventLoop, ControlFlow},
    keyboard::{Key, NamedKey},
    window::{Fullscreen, Window, WindowId},
};

use crate::{Options, renderer::Renderer};

pub struct App {
    options: Options,
    player: Option<Player>,
    error: Option<anyhow::Error>,
}

impl App {
    pub fn new(options: Options) -> Self {
        Self {
            options,
            player: None,
            error: None,
        }
    }

    pub fn finish(self) -> Result<()> {
        self.error.map_or(Ok(()), Err)
    }

    fn stop_player(&mut self) {
        if let Some(mut player) = self.player.take() {
            player.pause_stats();
        }
    }
}

impl ApplicationHandler for App {
    fn resumed(&mut self, events: &ActiveEventLoop) {
        if self.player.is_none() {
            match Player::new(events, &self.options) {
                Ok(player) => self.player = Some(player),
                Err(error) => {
                    self.error = Some(error);
                    events.exit();
                }
            }
        }
    }

    fn suspended(&mut self, _events: &ActiveEventLoop) {
        self.stop_player();
    }

    fn exiting(&mut self, _events: &ActiveEventLoop) {
        self.stop_player();
    }

    fn window_event(&mut self, events: &ActiveEventLoop, id: WindowId, event: WindowEvent) {
        let Some(player) = &mut self.player else {
            return;
        };
        if id != player.window.id() {
            return;
        }

        match event {
            WindowEvent::CloseRequested => events.exit(),
            WindowEvent::Resized(size) => {
                if let Err(error) = player.renderer.resize(size) {
                    self.error = Some(error);
                    events.exit();
                    return;
                }
                player.needs_frame = true;
                if !player.renderer.drawable() {
                    player.pause_stats();
                }
            }
            WindowEvent::Occluded(occluded) => {
                player.occluded = occluded;
                player.needs_frame = true;
                if occluded {
                    player.pause_stats();
                }
            }
            WindowEvent::RedrawRequested => {
                if let Err(error) = player.redraw() {
                    self.error = Some(error);
                    events.exit();
                }
            }
            WindowEvent::KeyboardInput {
                event,
                is_synthetic: false,
                ..
            } if event.state == ElementState::Pressed && !event.repeat => match event.logical_key {
                Key::Named(NamedKey::F11) if player.stop_at.is_none() => player.toggle_fullscreen(),
                Key::Named(NamedKey::Escape) => events.exit(),
                _ if player.dismiss_on_activity() => events.exit(),
                _ => {}
            },
            WindowEvent::CursorMoved { position, .. } => {
                let previous = player.cursor.replace(position);
                if player.dismiss_on_activity()
                    && previous.is_some_and(|previous| previous != position)
                {
                    events.exit();
                }
            }
            WindowEvent::CursorLeft { .. } => player.cursor = None,
            WindowEvent::MouseInput {
                state: ElementState::Pressed,
                ..
            }
            | WindowEvent::MouseWheel { .. }
                if player.dismiss_on_activity() =>
            {
                events.exit()
            }
            _ => {}
        }
    }

    fn about_to_wait(&mut self, events: &ActiveEventLoop) {
        let Some(player) = &mut self.player else {
            events.set_control_flow(ControlFlow::Wait);
            return;
        };

        let now = Instant::now();
        if player.stop_at.is_some_and(|stop_at| now >= stop_at) {
            events.exit();
            return;
        }

        let mut wake_at = player.stop_at;
        if player.can_draw()
            && !player.redraw_pending
            && (player.hold.is_none() || player.needs_frame)
        {
            if now >= player.next_frame {
                player.window.request_redraw();
                player.redraw_pending = true;
            } else {
                wake_at =
                    Some(wake_at.map_or(player.next_frame, |stop| stop.min(player.next_frame)));
            }
        }
        events.set_control_flow(wake_at.map_or(ControlFlow::Wait, ControlFlow::WaitUntil));
    }
}

struct Player {
    window: Arc<Window>,
    renderer: Renderer,
    fullscreen: bool,
    cursor: Option<PhysicalPosition<f64>>,
    occluded: bool,
    redraw_pending: bool,
    hold: Option<Duration>,
    needs_frame: bool,
    played: Duration,
    last_frame: Instant,
    ridgeline: bool,
    stop_at: Option<Instant>,
    period: Duration,
    next_frame: Instant,
    stats: Option<FrameStats>,
}

impl Player {
    fn new(events: &ActiveEventLoop, options: &Options) -> Result<Self> {
        let window = Arc::new(
            events.create_window(
                Window::default_attributes()
                    .with_title(format!("Moyo — {}", options.title()))
                    .with_inner_size(LogicalSize::new(960, 540))
                    .with_fullscreen(options.fullscreen.then_some(Fullscreen::Borderless(None))),
            )?,
        );
        window.set_cursor_visible(!options.fullscreen);

        let renderer = pollster::block_on(Renderer::new(window.clone(), options))
            .context("initialise the Moyo renderer")?;
        let started = Instant::now();
        let mode = if options.fullscreen {
            "fullscreen"
        } else {
            "windowed"
        };
        eprintln!(
            "Moyo / {}: Wayland, {mode}, {} fps limit, seed {}",
            options.title(),
            options.fps,
            options.seed()
        );
        Ok(Self {
            window,
            renderer,
            fullscreen: options.fullscreen,
            cursor: None,
            occluded: false,
            redraw_pending: false,
            hold: options.hold,
            needs_frame: true,
            played: Duration::ZERO,
            last_frame: started,
            ridgeline: options.artwork == crate::Artwork::Ridgeline,
            stop_at: options
                .benchmark
                .map(|seconds| started + Duration::from_secs(seconds.into())),
            period: Duration::from_secs_f64(1.0 / f64::from(options.fps)),
            next_frame: started,
            stats: (options.stats || options.benchmark.is_some()).then(FrameStats::default),
        })
    }

    fn can_draw(&self) -> bool {
        !self.occluded && self.renderer.drawable()
    }

    fn dismiss_on_activity(&self) -> bool {
        self.fullscreen && self.stop_at.is_none()
    }

    fn redraw(&mut self) -> Result<()> {
        self.redraw_pending = false;
        let now = Instant::now();
        if !self.can_draw() || now < self.next_frame {
            return Ok(());
        }
        self.next_frame = if now - self.next_frame < self.period {
            self.next_frame + self.period
        } else {
            now + self.period
        };
        let delta = now - self.last_frame;
        self.last_frame = now;
        // The prototype limits time jumps after a stalled or hidden frame.
        self.played += if self.ridgeline {
            delta.min(Duration::from_millis(120))
        } else {
            delta
        };
        if self
            .renderer
            .draw(&self.window, self.hold.unwrap_or(self.played))?
        {
            self.needs_frame = false;
            if let Some(stats) = &mut self.stats {
                stats.record(Instant::now());
            }
        }
        Ok(())
    }

    fn toggle_fullscreen(&mut self) {
        self.fullscreen = !self.fullscreen;
        self.cursor = None;
        self.window
            .set_fullscreen(self.fullscreen.then_some(Fullscreen::Borderless(None)));
        self.window.set_cursor_visible(!self.fullscreen);
    }

    fn pause_stats(&mut self) {
        if let Some(stats) = &mut self.stats {
            stats.report();
            *stats = FrameStats::default();
        }
    }
}

#[derive(Default)]
struct FrameStats {
    first: Option<Instant>,
    previous: Option<Instant>,
    intervals: Vec<Duration>,
}

impl FrameStats {
    fn record(&mut self, presented: Instant) {
        if let Some(previous) = self.previous.replace(presented) {
            self.intervals.push(presented - previous);
        }
        let first = self.first.get_or_insert(presented);
        if presented - *first >= Duration::from_secs(5) {
            self.report();
            self.first = Some(presented);
        }
    }

    fn report(&mut self) {
        if self.intervals.is_empty() {
            return;
        }
        self.intervals.sort_unstable();
        let count = self.intervals.len();
        let total: Duration = self.intervals.iter().sum();
        let p95 = self.intervals[(count * 95).div_ceil(100) - 1];
        let max = self.intervals[count - 1];
        let fps = count as f64 / total.as_secs_f64();
        eprintln!(
            "Frame intervals: {count} in {:.2} s, {fps:.2} fps, mean {:.2} ms, p95 {:.2} ms, max {:.2} ms",
            total.as_secs_f64(),
            1_000.0 / fps,
            p95.as_secs_f64() * 1_000.0,
            max.as_secs_f64() * 1_000.0,
        );
        self.intervals.clear();
    }
}
