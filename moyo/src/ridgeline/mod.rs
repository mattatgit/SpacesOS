mod focus;
mod sequence;
use bytemuck::{Pod, Zeroable};
use clap::{Args, ValueEnum};
use focus::Focus;
use sequence::{Form, Sequence};
use std::time::Duration;
use wgpu::util::DeviceExt;
use winit::dpi::PhysicalSize;

#[derive(Clone, Copy, Debug, PartialEq, Eq, ValueEnum)]
pub enum Study {
    Range,
    Pulse,
    Drift,
}

pub struct Defaults {
    pub seed: u32,
    rows: u32,
    roughness: u32,
    weight: f32,
    rate: f64,
    intervals: u32,
}

impl Study {
    pub fn defaults(self) -> Defaults {
        match self {
            Self::Range => Defaults {
                seed: 2971,
                rows: 61,
                roughness: 54,
                weight: 1.38,
                rate: 0.049,
                intervals: 1392,
            },
            Self::Pulse => Defaults {
                seed: 118,
                rows: 70,
                roughness: 76,
                weight: 1.48,
                rate: 0.073,
                intervals: 688,
            },
            Self::Drift => Defaults {
                seed: 32,
                rows: 78,
                roughness: 18,
                weight: 1.33,
                rate: 0.052,
                intervals: 828,
            },
        }
    }
}

#[derive(Args)]
#[group(skip)]
#[command(next_help_heading = "Ridgeline")]
pub struct Options {
    /// Landscape to play with --artwork ridgeline.
    #[arg(long, value_enum, default_value = "range")]
    pub study: Study,
    /// Playback multiplier (0.05 to 3).
    #[arg(long, default_value_t = 1.0)]
    pub(super) speed: f64,
    /// Number of depth traces (20 to 120).
    #[arg(long, value_parser = clap::value_parser!(u32).range(20..=120))]
    rows: Option<u32>,
    /// Height as a percentage (5 to 150).
    #[arg(long, default_value_t = 100, value_parser = clap::value_parser!(u32).range(5..=150))]
    relief: u32,
    /// Fine surface detail as a percentage (0 to 100).
    #[arg(long, value_parser = clap::value_parser!(u32).range(0..=100))]
    roughness: Option<u32>,
}

impl Options {
    pub fn validate(&self, weight: Option<f32>) -> Result<(), &'static str> {
        if !(0.05..=3.0).contains(&self.speed) {
            return Err("Ridgeline speed must be between 0.05 and 3");
        }
        if weight.is_some_and(|w| !(0.52..=3.0).contains(&w)) {
            return Err("Ridgeline line weight must be between 0.52 and 3");
        }
        Ok(())
    }
}

// Match Math.imul and the prototype's Float32Array, including unsigned seeds.
fn noise_table(seed: u32) -> Vec<f32> {
    let mut rand = sequence::generator(seed);
    (0..65536).map(|_| (2.0 * rand() - 1.0) as f32).collect()
}

#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable)]
struct Params {
    width: f32,
    height: f32,
    dx: f32,
    amplitude: f32,
    bottom: f32,
    span: f32,
    ceiling: f32,
    radius: f32,
    time: f32,
    relief: f32,
    grain: f32,
    left: f32,
    core: u32,
    wing: u32,
    columns: u32,
    rows: u32,
    ink: [f32; 4],
    forms: [Form; 2],
}

impl Params {
    fn stroke_scale(&self) -> f32 {
        (self.width / 1500.0)
            .min(self.height / 900.0)
            .max((self.width / 975.0).min(self.height / 1400.0))
            .max(0.37)
    }
    fn resize(&mut self, study: Study, weight: f32, size: PhysicalSize<u32>) {
        let w = f64::from(size.width.max(1));
        let h = f64::from(size.height.max(1));
        let (width, amplitude, bottom, span) = match study {
            Study::Range => {
                let wide = (w / (1.86 * h)).max(1.0);
                let units = h.min((w / 1.18).max(0.65 * h));
                self.core = (f64::from(study.defaults().intervals) * wide)
                    .ceil()
                    .min(32768.0) as u32;
                (w, units, h, 0.399 * units)
            }
            Study::Pulse => {
                let c = (0.84 * w).min(0.749 * h);
                let a = (0.76 * h).min(1.21 * c);
                (c, a, 0.5 * h + 0.49 * a, 0.816 * a)
            }
            Study::Drift => {
                let a = (0.7 * h).min(0.76 * w);
                (w + 6.0, a, 0.5 * h + 0.50 * a, 0.58 * a)
            }
        };
        let left = (w - width) * 0.5;
        // Bound the sample count for degenerate, nearly zero-height windows.
        let dx = (width / f64::from(self.core)).max(w / 32768.0);
        self.width = w as f32;
        self.height = h as f32;
        self.amplitude = amplitude as f32;
        self.bottom = bottom as f32;
        self.span = span as f32;
        self.ceiling = (0.5 * h - 0.524 * amplitude) as f32;
        self.left = left as f32;
        self.dx = dx as f32;
        if study == Study::Range {
            self.radius = 0.5 * weight * self.stroke_scale();
            self.wing = 1;
        } else {
            self.radius = 0.5 * weight * (w / 1500.0).min(h / 900.0).max(0.37) as f32;
            self.wing = ((left + 3.0) / dx).ceil().min(16384.0) as u32;
        }
        self.columns = 1 + self.core + 2 * self.wing;
    }
}

pub struct Ridgeline {
    study: Study,
    speed: f64,
    weight: f32,
    params: Params,
    uniform: wgpu::Buffer,
    table: wgpu::Buffer,
    generate: wgpu::ComputePipeline,
    silhouette: wgpu::ComputePipeline,
    strokes: wgpu::RenderPipeline,
    paint: Paint,
    profiles: Profiles,
}

enum Paint {
    Lines(wgpu::BindGroup),
    Range {
        sequence: Box<Sequence>,
        mark: wgpu::ComputePipeline,
        focus: Focus,
    },
}

struct Profiles {
    vertices: wgpu::Buffer,
    write: wgpu::BindGroup,
    clip: wgpu::BindGroup,
}

const STRIDE: u64 = 16; // One vec4 per point, shared by compute and vertex stages.

fn bind(
    device: &wgpu::Device,
    layout: wgpu::BindGroupLayout,
    buffers: &[(u32, &wgpu::Buffer)],
) -> wgpu::BindGroup {
    let entries: Vec<_> = buffers
        .iter()
        .map(|&(binding, b)| wgpu::BindGroupEntry {
            binding,
            resource: b.as_entire_binding(),
        })
        .collect();
    device.create_bind_group(&wgpu::BindGroupDescriptor {
        label: Some("Ridgeline"),
        layout: &layout,
        entries: &entries,
    })
}

impl Profiles {
    fn new(
        device: &wgpu::Device,
        params: &Params,
        uniform: &wgpu::Buffer,
        table: &wgpu::Buffer,
        generate: &wgpu::ComputePipeline,
        silhouette: &wgpu::ComputePipeline,
    ) -> Self {
        let vertices = device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("Ridgeline profiles"),
            size: u64::from(params.rows * params.columns) * STRIDE,
            usage: wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::VERTEX,
            mapped_at_creation: false,
        });
        let write = bind(
            device,
            generate.get_bind_group_layout(0),
            &[(0, uniform), (1, &vertices), (2, table)],
        );
        let clip = bind(
            device,
            silhouette.get_bind_group_layout(0),
            &[(0, uniform), (1, &vertices)],
        );
        Self {
            vertices,
            write,
            clip,
        }
    }
}

impl Ridgeline {
    pub fn new(
        device: &wgpu::Device,
        format: wgpu::TextureFormat,
        size: PhysicalSize<u32>,
        app: &crate::Options,
    ) -> Self {
        let options = &app.ridgeline;
        let study = options.study;
        let defaults = study.defaults();
        let weight = app.line_weight.unwrap_or(defaults.weight);
        let color = app.line_color.unwrap_or(0xe5ff08);
        let [r, g, b] = [16, 8, 0].map(|s| ((color >> s) & 255) as f32 / 255.0);
        let mut params = Params {
            core: defaults.intervals,
            rows: options.rows.unwrap_or(defaults.rows),
            relief: options.relief as f32 / 100.0,
            grain: options.roughness.unwrap_or(defaults.roughness) as f32 / 100.0,
            ink: [r, g, b, 1.0],
            ..Params::zeroed()
        };
        params.resize(study, weight, size);
        let uniform = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Ridgeline settings"),
            contents: bytemuck::bytes_of(&params),
            usage: wgpu::BufferUsages::UNIFORM | wgpu::BufferUsages::COPY_DST,
        });
        let table = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Ridgeline seeded noise"),
            contents: bytemuck::cast_slice(&noise_table(app.seed())),
            usage: wgpu::BufferUsages::STORAGE,
        });
        let range = study == Study::Range;
        let source = if range {
            concat!(
                include_str!("ridgeline.wgsl"),
                include_str!("atmosphere.wgsl"),
                include_str!("focus.wgsl")
            )
        } else {
            include_str!("ridgeline.wgsl")
        };
        let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("Ridgeline"),
            source: wgpu::ShaderSource::Wgsl(source.into()),
        });
        let compute = |entry, constants| {
            device.create_compute_pipeline(&wgpu::ComputePipelineDescriptor {
                label: Some(entry),
                module: &shader,
                entry_point: Some(entry),
                layout: None,
                compilation_options: wgpu::PipelineCompilationOptions {
                    constants,
                    ..Default::default()
                },
                cache: None,
            })
        };
        let constants = [("study", study as u32 as f64)];
        let generate = if range {
            compute("terrain", &[])
        } else {
            compute("generate", &constants)
        };
        let silhouette = compute("silhouette", &[]);
        let profiles = Profiles::new(device, &params, &uniform, &table, &generate, &silhouette);
        let instance = |attributes| wgpu::VertexBufferLayout {
            array_stride: STRIDE,
            step_mode: wgpu::VertexStepMode::Instance,
            attributes,
        };
        // Max coverage makes overlapping round caps a single continuous stroke.
        let blend = wgpu::BlendComponent {
            src_factor: wgpu::BlendFactor::One,
            dst_factor: wgpu::BlendFactor::One,
            operation: wgpu::BlendOperation::Max,
        };
        let segments = [
            instance(&wgpu::vertex_attr_array![0=>Float32x4]),
            instance(&wgpu::vertex_attr_array![1=>Float32x4]),
        ];
        let strokes = device.create_render_pipeline(&wgpu::RenderPipelineDescriptor {
            label: Some("Ridgeline round strokes"),
            layout: None,
            vertex: wgpu::VertexState {
                module: &shader,
                entry_point: Some(if range { "canvas" } else { "segment" }),
                buffers: if range { &[] } else { &segments },
                compilation_options: Default::default(),
            },
            fragment: Some(wgpu::FragmentState {
                module: &shader,
                entry_point: Some(if range { "compose" } else { "stroke" }),
                targets: &[Some(wgpu::ColorTargetState {
                    format,
                    blend: (!range).then_some(wgpu::BlendState {
                        color: blend,
                        alpha: wgpu::BlendComponent::REPLACE,
                    }),
                    write_mask: wgpu::ColorWrites::ALL,
                })],
                compilation_options: wgpu::PipelineCompilationOptions {
                    constants: &[("srgb", f64::from(format.is_srgb()))],
                    ..Default::default()
                },
            }),
            primitive: wgpu::PrimitiveState {
                topology: wgpu::PrimitiveTopology::TriangleStrip,
                ..Default::default()
            },
            depth_stencil: None,
            multisample: Default::default(),
            multiview: None,
            cache: None,
        });
        let paint = if range {
            let mark = compute("mark", &[]);
            let focus = Focus::new(device, &params, &uniform, &profiles, &mark, &strokes);
            Paint::Range {
                sequence: Box::new(Sequence::new(app.seed())),
                mark,
                focus,
            }
        } else {
            Paint::Lines(bind(
                device,
                strokes.get_bind_group_layout(0),
                &[(0, &uniform)],
            ))
        };
        Self {
            study,
            speed: options.speed,
            weight,
            params,
            uniform,
            table,
            generate,
            silhouette,
            strokes,
            paint,
            profiles,
        }
    }

    pub fn resize(&mut self, device: &wgpu::Device, size: PhysicalSize<u32>) {
        let old = self.params.columns;
        self.params.resize(self.study, self.weight, size);
        if old != self.params.columns {
            self.profiles = Profiles::new(
                device,
                &self.params,
                &self.uniform,
                &self.table,
                &self.generate,
                &self.silhouette,
            );
        }
        if let Paint::Range { mark, focus, .. } = &mut self.paint {
            *focus = Focus::new(
                device,
                &self.params,
                &self.uniform,
                &self.profiles,
                mark,
                &self.strokes,
            );
        }
    }

    pub fn encode(
        &mut self,
        queue: &wgpu::Queue,
        encoder: &mut wgpu::CommandEncoder,
        view: &wgpu::TextureView,
        elapsed: Duration,
    ) {
        let seconds = elapsed.as_secs_f64() * self.speed;
        self.params.time = (seconds * self.study.defaults().rate) as f32;
        if let Paint::Range {
            sequence, focus, ..
        } = &mut self.paint
        {
            self.params.forms = sequence.at(seconds);
            encoder.clear_buffer(&focus.tiles, 0, None);
        }
        queue.write_buffer(&self.uniform, 0, bytemuck::bytes_of(&self.params));
        let columns = self.params.columns;
        {
            let mut pass = encoder.begin_compute_pass(&Default::default());
            pass.set_pipeline(&self.generate);
            pass.set_bind_group(0, &self.profiles.write, &[]);
            pass.dispatch_workgroups(columns.div_ceil(64), self.params.rows, 1);
            pass.set_pipeline(&self.silhouette);
            pass.set_bind_group(0, &self.profiles.clip, &[]);
            pass.dispatch_workgroups(columns.div_ceil(64), 1, 1);
            if let Paint::Range { mark, focus, .. } = &self.paint {
                pass.set_pipeline(mark);
                pass.set_bind_group(0, &focus.mark, &[]);
                pass.dispatch_workgroups(columns.div_ceil(64), self.params.rows, 1);
            }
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
        pass.set_pipeline(&self.strokes);
        match &self.paint {
            Paint::Range { focus, .. } => {
                pass.set_bind_group(0, &focus.paint, &[]);
                pass.draw(0..3, 0..1);
            }
            Paint::Lines(bindings) => {
                pass.set_bind_group(0, bindings, &[]);
                pass.set_vertex_buffer(0, self.profiles.vertices.slice(..));
                pass.set_vertex_buffer(1, self.profiles.vertices.slice(STRIDE..));
                pass.draw(0..4, 0..columns * self.params.rows - 1);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use clap::Parser;

    #[test]
    fn seeds_match_prototype_float32_table() {
        // First two entries and final entry from terrainEngine.prepare.
        for (seed, expected) in [
            (17, [0x3eb566e3, 0xbf1d5c12, 0x3f0d695b]),
            (118, [0xbf606498, 0xbea0c6e1, 0xbea11265]),
            (32, [0xbe661c0f, 0x3f16a322, 0x3f4d43f1]),
            (u32::MAX, [0x3f4af7e8, 0xbf1efcb5, 0xbeb98377]),
        ] {
            let table = noise_table(seed);
            assert_eq!([0, 1, 65535].map(|i| table[i].to_bits()), expected);
        }
    }

    #[test]
    fn each_study_can_be_launched_with_its_own_seed_or_an_override() {
        for (study, seed) in [("range", 2971), ("pulse", 118), ("drift", 32)] {
            let mut args = vec![
                "still",
                "--fullscreen",
                "--artwork",
                "ridgeline",
                "--study",
                study,
            ];
            let options = crate::Options::try_parse_from(&args).unwrap();
            assert_eq!(options.seed(), seed);
            assert_eq!(options.fps, 30);
            args.extend(["--seed", "0", "--hold", "4.25"]);
            let options = crate::Options::try_parse_from(&args).unwrap();
            assert_eq!(options.seed(), 0);
            assert_eq!(options.hold, Some(Duration::from_millis(4250)));
        }
        let original = crate::Options::try_parse_from(["still"]).unwrap();
        assert_eq!(original.artwork, crate::Artwork::Contour);
        assert_eq!(original.seed(), 17);
    }

    #[test]
    fn range_resolves_once_and_replays_the_full_unsigned_seed() {
        let parse = |extra: &[&str]| {
            crate::Options::try_parse_from(
                ["still", "--artwork", "ridgeline", "--study", "range"]
                    .into_iter()
                    .chain(extra.iter().copied()),
            )
            .unwrap()
        };
        let mut live = parse(&[]);
        live.resolve_seed().unwrap();
        let selected = live.seed.unwrap();
        live.resolve_seed().unwrap();
        assert_eq!(live.seed(), selected);
        assert!(parse(&["--hold", "1e16"]).resolve_seed().is_err());
        for (args, want) in [
            (vec!["--hold", "4"], 2971),
            (vec!["--seed", "0"], 0),
            (vec!["--seed", "4294967295", "--hold", "93"], u32::MAX),
        ] {
            let mut replay = parse(&args);
            replay.resolve_seed().unwrap();
            assert_eq!(replay.seed(), want);
        }
    }

    #[test]
    fn traces_extend_past_edges_and_range_omits_the_bottom_sample() {
        for study in [Study::Range, Study::Pulse, Study::Drift] {
            let defaults = study.defaults();
            let mut p = Params {
                core: defaults.intervals,
                ..Params::zeroed()
            };
            for (w, h) in [
                (1350, 900),
                (1920, 1080),
                (2520, 1080),
                (900, 1350),
                (2880, 1920),
            ] {
                p.resize(study, defaults.weight, PhysicalSize::new(w, h));
                let first = p.left - p.wing as f32 * p.dx;
                let last = p.left + (p.core + p.wing) as f32 * p.dx;
                assert!(first < 0.0 && last > p.width);
                if study == Study::Range {
                    assert_eq!(defaults.rows, 61);
                    assert_eq!(p.wing, 1);
                    assert!(p.bottom - p.span / defaults.rows as f32 + p.radius < p.height - 1.0);
                } else {
                    assert!(first <= -2.99 && last >= p.width + 2.99);
                }
                assert_eq!(p.bottom == p.height, study == Study::Range);
                if study == Study::Range && w == 1350 {
                    assert!((p.bottom - p.span - 540.9).abs() < 0.001);
                    assert!((p.radius * 2.0 - 1.242).abs() < 0.001);
                }
            }
        }
    }
}
