mod cartographic;
mod palette;
pub use cartographic::parse_weight;
pub use palette::parse_hex_color;

use std::{borrow::Cow, time::Duration};

use bytemuck::{Pod, Zeroable};
use clap::{Args, ValueEnum};
use wgpu::util::DeviceExt;
use winit::dpi::PhysicalSize;

use self::palette::{ColorStops, Palette, band_colors};

const MAX_BANDS: u32 = 24;
const WORKGROUP: u32 = 8;
const MAX_FIELD_DIMENSION: u32 = 1024;

#[derive(Clone, Copy, Debug, PartialEq, Eq, ValueEnum)]
pub enum Treatment {
    Stratified,
    Cartographic,
}

#[derive(Args)]
#[group(skip)]
#[command(next_help_heading = "Contour")]
pub struct Options {
    /// Visual treatment for the shared terrain.
    #[arg(long, value_enum, default_value = "stratified")]
    pub treatment: Treatment,

    /// Evolution speed, as a percentage. Use 0 for a stationary composition.
    #[arg(long, default_value_t = 10, value_parser = clap::value_parser!(u32).range(0..=100))]
    evolution_speed: u32,

    /// Amount of detail in the terrain, as a percentage.
    #[arg(long, default_value_t = 35, value_parser = clap::value_parser!(u32).range(0..=100))]
    terrain_complexity: u32,

    /// Spatial frequency, as a percentage. Higher values fit more landforms on screen.
    #[arg(long, default_value_t = 65, value_parser = clap::value_parser!(u32).range(0..=100))]
    terrain_scale: u32,

    /// Height variation, as a percentage.
    #[arg(long, default_value_t = 50, value_parser = clap::value_parser!(u32).range(0..=100))]
    elevation_amplitude: u32,

    /// Number of terrain colors above the background (3 to 24).
    #[arg(long, default_value_t = 8, value_parser = clap::value_parser!(u32).range(3..=MAX_BANDS.into()))]
    band_count: u32,

    /// Amount of open background space, as a percentage.
    #[arg(long, default_value_t = 35, value_parser = clap::value_parser!(u32).range(0..=100))]
    composition_bias: u32,

    /// Palette for the selected treatment (default: mineral or rust-and-lime).
    #[arg(long, value_enum, conflicts_with = "colors")]
    palette: Option<Palette>,

    /// Custom Stratified palette of 3 to 9 hex colors, starting with the background.
    #[arg(long, value_name = "HEX,HEX,…")]
    colors: Option<ColorStops>,

    /// Use the original Stratified palette bands and terrain for comparison.
    #[arg(long)]
    baseline: bool,

    /// Darkness of the shadow below a layer, as a percentage.
    #[arg(long, default_value_t = 44, value_parser = clap::value_parser!(u32).range(0..=100))]
    shadow_intensity: u32,

    /// How far a layer shadow feathers into its neighbor, as a percentage.
    #[arg(long, default_value_t = 61, value_parser = clap::value_parser!(u32).range(0..=100))]
    shadow_softness: u32,

    /// Amount of raised-layer relief and directional lighting, as a percentage.
    #[arg(long, default_value_t = 58, value_parser = clap::value_parser!(u32).range(0..=100))]
    layer_depth: u32,

    /// Edge transition width, as a percentage. At 0, edges still get one-pixel coverage.
    #[arg(long, default_value_t = 9, value_parser = clap::value_parser!(u32).range(0..=100))]
    edge_softness: u32,

    /// How strongly the terrain favors broad curves over fine irregularities, as a percentage.
    #[arg(long, default_value_t = 68, value_parser = clap::value_parser!(u32).range(0..=100))]
    contour_smoothness: u32,

    /// Shifts intermediate elevations toward deeper palette tones, as a percentage.
    #[arg(long, default_value_t = 52, value_parser = clap::value_parser!(u32).range(0..=100))]
    elevation_distribution: u32,

    #[command(flatten)]
    cartographic: cartographic::Options,
}

impl Options {
    pub fn validate(&self) -> Result<(), &'static str> {
        let is_map = self.treatment == Treatment::Cartographic;
        if self
            .palette
            .is_some_and(|palette| palette.is_cartographic() != is_map)
        {
            return Err(if is_map {
                "Cartographic palettes are rust-and-lime, ink-on-paper, and nocturnal"
            } else {
                "rust-and-lime, ink-on-paper, and nocturnal require --treatment cartographic"
            });
        }
        if is_map && (self.baseline || self.colors.is_some()) {
            return Err(
                "--baseline and --colors apply to Stratified. Cartographic accepts --background-color and --line-color",
            );
        }
        Ok(())
    }
}

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Scene {
    canvas: [f32; 4],
    terrain: [f32; 4],
    treatment: [u32; 4],
    lighting: [f32; 4],
    refinement: [f32; 4],
    strokes: [f32; 4],
    colors: [[f32; 4]; MAX_BANDS as usize + 1],
}

pub struct Contour {
    scene: Scene,
    evolution_rate: f32,
    uniforms: wgpu::Buffer,
    sampler: wgpu::Sampler,
    terrain_pipeline: wgpu::ComputePipeline,
    display_pipeline: wgpu::RenderPipeline,
    field: Field,
}

impl Contour {
    pub fn new(
        device: &wgpu::Device,
        format: wgpu::TextureFormat,
        size: PhysicalSize<u32>,
        app: &crate::Options,
    ) -> Self {
        let options = &app.contour;
        let stops = options.colors.as_ref().map_or_else(
            || {
                options
                    .palette
                    .unwrap_or(match options.treatment {
                        Treatment::Stratified => Palette::Mineral,
                        Treatment::Cartographic => Palette::RustAndLime,
                    })
                    .stops()
            },
            ColorStops::stops,
        );
        let percent = |value| value as f32 / 100.0;
        let scene = Scene {
            canvas: [0.0, 0.0, 0.0, 0.65],
            terrain: [
                options.terrain_complexity,
                options.terrain_scale,
                options.elevation_amplitude,
                options.composition_bias,
            ]
            .map(percent),
            treatment: [
                app.seed(),
                options.band_count,
                u32::from(!format.is_srgb()),
                options.cartographic.major_contour_interval,
            ],
            lighting: [
                options.shadow_intensity,
                options.shadow_softness,
                options.layer_depth,
                options.edge_softness,
            ]
            .map(percent),
            refinement: [
                options.contour_smoothness,
                options.elevation_distribution,
                0,
                0,
            ]
            .map(percent),
            strokes: options.cartographic.strokes(app.line_weight),
            colors: match options.treatment {
                Treatment::Stratified => band_colors(stops, options.band_count),
                Treatment::Cartographic => options.cartographic.colors(stops, app.line_color),
            },
        };
        let evolution_rate = options.evolution_speed as f32 * 0.00032;
        let constants = [("refined", f64::from(!options.baseline))];
        let compilation_options = wgpu::PipelineCompilationOptions {
            constants: &constants,
            ..Default::default()
        };
        let uniforms = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Contour scene"),
            contents: bytemuck::bytes_of(&scene),
            usage: wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST,
        });
        let sampler = device.create_sampler(&wgpu::SamplerDescriptor {
            label: Some("Contour field sampler"),
            mag_filter: wgpu::FilterMode::Linear,
            min_filter: wgpu::FilterMode::Linear,
            ..Default::default()
        });
        let terrain_shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("Contour terrain field"),
            source: wgpu::ShaderSource::Wgsl(Cow::Borrowed(concat!(
                include_str!("scene.wgsl"),
                include_str!("terrain.wgsl"),
            ))),
        });
        let terrain_pipeline = device.create_compute_pipeline(&wgpu::ComputePipelineDescriptor {
            label: Some("Contour terrain field"),
            module: &terrain_shader,
            entry_point: Some("generate"),
            layout: None,
            compilation_options: compilation_options.clone(),
            cache: None,
        });
        let display_source = match options.treatment {
            Treatment::Stratified => concat!(
                include_str!("scene.wgsl"),
                include_str!("display.wgsl"),
                include_str!("stratified.wgsl"),
            ),
            Treatment::Cartographic => concat!(
                include_str!("scene.wgsl"),
                include_str!("display.wgsl"),
                include_str!("cartographic.wgsl"),
            ),
        };
        let display_shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("Contour display"),
            source: wgpu::ShaderSource::Wgsl(Cow::Borrowed(display_source)),
        });
        let display_pipeline = device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some("Contour display"),
            layout: None,
            vertex: wgpu::VertexState {
                module: &display_shader,
                entry_point: Some("vs_main"),
                buffers: &[],
                compilation_options: Default::default(),
            },
            fragment: Some(wgpu::FragmentState {
                module: &display_shader,
                entry_point: Some("fs_main"),
                targets: &[Some(format.into())],
                compilation_options,
            }),
            primitive: Default::default(),
            depth_stencil: None,
            multisample: Default::default(),
            multiview: None,
            cache: None,
        });
        let field = Field::new(
            device,
            field_size(size),
            &uniforms,
            &sampler,
            &terrain_pipeline,
            &display_pipeline,
        );

        Self {
            scene,
            evolution_rate,
            uniforms,
            sampler,
            terrain_pipeline,
            display_pipeline,
            field,
        }
    }

    pub fn resize(&mut self, device: &wgpu::Device, size: PhysicalSize<u32>) {
        let extent = field_size(size);
        if self.field.extent != extent {
            self.field = Field::new(
                device,
                extent,
                &self.uniforms,
                &self.sampler,
                &self.terrain_pipeline,
                &self.display_pipeline,
            );
        }
        self.field.dirty = true;
    }

    pub fn encode(
        &mut self,
        queue: &wgpu::Queue,
        encoder: &mut wgpu::CommandEncoder,
        view: &wgpu::TextureView,
        size: PhysicalSize<u32>,
        elapsed: Duration,
    ) {
        if self.field.dirty || self.evolution_rate > 0.0 {
            self.scene.canvas[0] = size.width as f32;
            self.scene.canvas[1] = size.height as f32;
            self.scene.canvas[2] = (elapsed.as_secs_f64() * f64::from(self.evolution_rate)) as f32;
            for (coordinate, samples) in self.scene.refinement[2..]
                .iter_mut()
                .zip([self.field.extent.width, self.field.extent.height])
            {
                *coordinate = if samples > 2 {
                    1.0 / samples as f32
                } else {
                    0.0
                };
            }
            queue.write_buffer(&self.uniforms, 0, bytemuck::bytes_of(&self.scene));

            let mut pass = encoder.begin_compute_pass(&Default::default());
            pass.set_pipeline(&self.terrain_pipeline);
            pass.set_bind_group(0, &self.field.write, &[]);
            pass.dispatch_workgroups(
                self.field.extent.width.div_ceil(WORKGROUP),
                self.field.extent.height.div_ceil(WORKGROUP),
                1,
            );
            self.field.dirty = false;
        }

        let mut pass = encoder.begin_render_pass(&wgpu::RenderPassDescriptor {
            color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                view,
                depth_slice: None,
                resolve_target: None,
                ops: wgpu::Operations {
                    load: wgpu::LoadOp::Clear(wgpu::Color::BLACK),
                    store: wgpu::StoreOp::Store,
                },
            })],
            ..Default::default()
        });
        pass.set_pipeline(&self.display_pipeline);
        pass.set_bind_group(0, &self.field.read, &[]);
        pass.draw(0..3, 0..1);
    }
}

struct Field {
    extent: wgpu::Extent3d,
    write: wgpu::BindGroup,
    read: wgpu::BindGroup,
    dirty: bool,
}

impl Field {
    fn new(
        device: &wgpu::Device,
        extent: wgpu::Extent3d,
        uniforms: &wgpu::Buffer,
        sampler: &wgpu::Sampler,
        terrain: &wgpu::ComputePipeline,
        display: &wgpu::RenderPipeline,
    ) -> Self {
        let texture = device.create_texture(&wgpu::TextureDescriptor {
            label: Some("Contour scalar elevations"),
            size: extent,
            mip_level_count: 1,
            sample_count: 1,
            dimension: wgpu::TextureDimension::D2,
            format: wgpu::TextureFormat::Rgba16Float,
            usage: wgpu::TextureUsages::STORAGE_BINDING | wgpu::TextureUsages::TEXTURE_BINDING,
            view_formats: &[],
        });
        let view = texture.create_view(&Default::default());
        let bindings = [
            wgpu::BindGroupEntry {
                binding: 0,
                resource: uniforms.as_entire_binding(),
            },
            wgpu::BindGroupEntry {
                binding: 1,
                resource: wgpu::BindingResource::TextureView(&view),
            },
            wgpu::BindGroupEntry {
                binding: 2,
                resource: wgpu::BindingResource::Sampler(sampler),
            },
        ];
        let write = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Contour field output"),
            layout: &terrain.get_bind_group_layout(0),
            entries: &bindings[..2],
        });
        let read = device.create_bind_group(&wgpu::BindGroupDescriptor {
            label: Some("Contour field input"),
            layout: &display.get_bind_group_layout(0),
            entries: &bindings,
        });
        Self {
            extent,
            write,
            read,
            dirty: true,
        }
    }
}

fn field_size(size: PhysicalSize<u32>) -> wgpu::Extent3d {
    // Roughly one terrain sample per three screen pixels, with a bounded grid on large displays.
    let scale =
        (MAX_FIELD_DIMENSION as f64 / f64::from(size.width.max(size.height).max(1))).min(1.0 / 3.0);
    let samples = |pixels| {
        (f64::from(pixels) * scale)
            .ceil()
            .clamp(2.0, f64::from(MAX_FIELD_DIMENSION)) as u32
    };
    wgpu::Extent3d {
        width: samples(size.width),
        height: samples(size.height),
        depth_or_array_layers: 1,
    }
}
