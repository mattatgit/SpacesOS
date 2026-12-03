use std::{sync::Arc, time::Duration};

use anyhow::{Context, Result, anyhow, bail};
use wgpu::util::DeviceExt;
use winit::{dpi::PhysicalSize, window::Window};

pub struct Renderer {
    surface: wgpu::Surface<'static>,
    device: wgpu::Device,
    queue: wgpu::Queue,
    config: wgpu::SurfaceConfiguration,
    size: PhysicalSize<u32>,
    pipeline: wgpu::RenderPipeline,
    uniforms: wgpu::Buffer,
    bind_group: wgpu::BindGroup,
}

impl Renderer {
    pub async fn new(window: Arc<Window>) -> Result<Self> {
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
                label: Some("Still device"),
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

        let shader = device.create_shader_module(wgpu::include_wgsl!("probe.wgsl"));
        let pipeline = device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some("Still procedural pipeline"),
            layout: None,
            vertex: wgpu::VertexState {
                module: &shader,
                entry_point: Some("vs_main"),
                buffers: &[],
                compilation_options: Default::default(),
            },
            fragment: Some(wgpu::FragmentState {
                module: &shader,
                entry_point: Some("fs_main"),
                targets: &[Some(config.format.into())],
                compilation_options: Default::default(),
            }),
            primitive: Default::default(),
            depth_stencil: None,
            multisample: Default::default(),
            multiview: None,
            cache: None,
        });
        let uniforms = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Still frame uniforms"),
            contents: bytemuck::bytes_of(&[0.0_f32; 4]),
            usage: wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST,
        });
        let bind_group = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Still frame bindings"),
            layout: &pipeline.get_bind_group_layout(0),
            entries: &[wgpu::BindGroupEntry {
                binding: 0,
                resource: uniforms.as_entire_binding(),
            }],
        });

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
            pipeline,
            uniforms,
            bind_group,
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
            log_surface(size, &self.config);
        }
        Ok(())
    }

    pub fn drawable(&self) -> bool {
        self.size.width > 0 && self.size.height > 0
    }

    pub fn draw(&self, window: &Window, elapsed: Duration) -> Result<bool> {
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
        let values = [
            self.config.width as f32,
            self.config.height as f32,
            elapsed.as_secs_f32(),
            0.0,
        ];
        self.queue
            .write_buffer(&self.uniforms, 0, bytemuck::bytes_of(&values));

        let mut encoder = self.device.create_command_encoder(&Default::default());
        {
            let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
                color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                    view: &view,
                    depth_slice: None,
                    resolve_target: None,
                    ops: wgpu::Operations {
                        load: wgpu::LoadOp::Clear(wgpu::Color::BLACK),
                        store: wgpu::StoreOp::Store,
                    },
                })],
                ..Default::default()
            });
            pass.set_pipeline(&self.pipeline);
            pass.set_bind_group(0, &self.bind_group, &[]);
            pass.draw(0..3, 0..1);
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
