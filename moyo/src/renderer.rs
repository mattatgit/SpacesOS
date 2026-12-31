use std::{sync::Arc, time::Duration};

use anyhow::{Context, Result, anyhow, bail};
use winit::{dpi::PhysicalSize, window::Window};

use crate::{Artwork, Options, contour::Contour, ridgeline::Ridgeline};

enum Scene {
    Contour(Box<Contour>),
    Ridgeline(Box<Ridgeline>),
}

pub struct Renderer {
    surface: wgpu::Surface<'static>,
    device: wgpu::Device,
    queue: wgpu::Queue,
    config: wgpu::SurfaceConfiguration,
    size: PhysicalSize<u32>,
    scene: Scene,
}

impl Renderer {
    pub async fn new(window: Arc<Window>, options: &Options) -> Result<Self> {
        let size = window.inner_size();
        let instance = wgpu::Instance::new(&wgpu::InstanceDescriptor {
            backends: wgpu::Backends::VULKAN,
            ..Default::default()
        });
        let surface = instance.create_surface(window)?;
        let adapter = instance
            .request_adapter(&wgpu::RequestAdapterOptions {
                power_preference: wgpu::PowerPreference::LowPower,
                compatible_surface: Some(&surface),
                force_fallback_adapter: false,
            })
            .await
            .context("find a Vulkan adapter that can present to Wayland")?;
        let info = adapter.get_info();
        eprintln!(
            "GPU: {} ({:?}, {:?}); {} {}",
            info.name, info.device_type, info.backend, info.driver, info.driver_info
        );

        let (device, queue) = adapter
            .request_device(&wgpu::DeviceDescriptor {
                label: Some("Moyo device"),
                required_limits: wgpu::Limits::downlevel_defaults()
                    .using_resolution(adapter.limits()),
                ..Default::default()
            })
            .await
            .context("open Vulkan device")?;
        let config = surface
            .get_default_config(&adapter, size.width.max(1), size.height.max(1))
            .ok_or_else(|| anyhow!("the adapter exposes no usable surface formats"))?;
        let config = wgpu::SurfaceConfiguration {
            format: surface
                .get_capabilities(&adapter)
                .formats
                .into_iter()
                .find(wgpu::TextureFormat::is_srgb)
                .unwrap_or(config.format),
            present_mode: wgpu::PresentMode::Fifo,
            ..config
        };

        let scene = match options.artwork {
            Artwork::Contour => Scene::Contour(Box::new(Contour::new(
                &device,
                config.format,
                size,
                options,
            ))),
            Artwork::Ridgeline => Scene::Ridgeline(Box::new(Ridgeline::new(
                &device,
                config.format,
                size,
                options,
            ))),
        };

        if size.width > 0 && size.height > 0 {
            configure_surface(&surface, &device, &config)?;
            log_surface(size, &config);
        }

        Ok(Self {
            surface,
            device,
            queue,
            config,
            size,
            scene,
        })
    }

    pub fn resize(&mut self, size: PhysicalSize<u32>) -> Result<()> {
        if self.size == size {
            return Ok(());
        }
        self.size = size;
        if self.drawable() {
            self.config.width = size.width;
            self.config.height = size.height;
            configure_surface(&self.surface, &self.device, &self.config)?;
            match &mut self.scene {
                Scene::Contour(art) => art.resize(&self.device, size),
                Scene::Ridgeline(art) => art.resize(&self.device, size),
            }
            log_surface(size, &self.config);
        }
        Ok(())
    }

    pub fn drawable(&self) -> bool {
        self.size.width > 0 && self.size.height > 0
    }

    pub fn draw(&mut self, window: &Window, elapsed: Duration) -> Result<bool> {
        let frame = match self.surface.get_current_texture() {
            Ok(frame) => frame,
            Err(wgpu::SurfaceError::Lost | wgpu::SurfaceError::Outdated) => {
                configure_surface(&self.surface, &self.device, &self.config)?;
                return Ok(false);
            }
            Err(wgpu::SurfaceError::Timeout | wgpu::SurfaceError::Other) => return Ok(false),
            Err(wgpu::SurfaceError::OutOfMemory) => bail!("Vulkan surface ran out of memory"),
        };
        let view = frame.texture.create_view(&Default::default());
        let mut encoder = self.device.create_command_encoder(&Default::default());
        match &mut self.scene {
            Scene::Contour(art) => art.encode(&self.queue, &mut encoder, &view, self.size, elapsed),
            Scene::Ridgeline(art) => art.encode(&self.queue, &mut encoder, &view, elapsed),
        }
        self.queue.submit([encoder.finish()]);
        window.pre_present_notify();
        frame.present();
        Ok(true)
    }
}

fn configure_surface(
    surface: &wgpu::Surface<'_>,
    device: &wgpu::Device,
    config: &wgpu::SurfaceConfiguration,
) -> Result<()> {
    let max_dimension = device.limits().max_texture_dimension_2d;
    if config.width.max(config.height) > max_dimension {
        bail!(
            "surface {}x{} px exceeds the Vulkan adapter's {} px limit",
            config.width,
            config.height,
            max_dimension
        );
    }
    surface.configure(device, config);
    Ok(())
}

fn log_surface(size: PhysicalSize<u32>, config: &wgpu::SurfaceConfiguration) {
    eprintln!(
        "Surface: {}x{} px, {:?}, {:?}",
        size.width, size.height, config.format, config.present_mode
    );
}
