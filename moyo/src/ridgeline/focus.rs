//! Atmosphere 04 stroke profiles. Rebuild the lookup only on resize.
//! The nearest quarter of the depth field keeps the original sharp core.
use super::{Params, Profiles, bind};
use wgpu::util::DeviceExt;

fn erf(x: f64) -> f64 {
    let t = 1.0 / (1.0 + 0.3275911 * x.abs());
    let poly = ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t
        + 0.254829592)
        * t;
    x.signum() * (1.0 - poly * (-x * x).exp())
}

fn profile(z: f64, scale: f64, radius: f64, values: &mut Vec<f32>) {
    let d = ((1.0 - z - 0.25) / 0.75).max(0.0);
    let sigma = scale * 1.10 * d.powf(1.42);
    let deviation = (0.105 + sigma * sigma).sqrt();
    let edge = std::f64::consts::FRAC_1_SQRT_2 / deviation;
    let aa = std::f64::consts::FRAC_1_SQRT_2 / 0.105_f64.sqrt();
    let support = radius + 2.95 * deviation;
    let gain = 1.0 + 0.38 * (1.0 - erf(radius * edge) / erf(radius * aa));
    let detail = 0.12 * sigma / (sigma + radius * 0.5);
    values.push(support as f32);
    for k in 0..1024 {
        let x = support * (k as f64 / 1024.0).sqrt();
        let stroke = |s| 0.5 * (erf((radius + x) * s) + erf((radius - x) * s));
        let soft = stroke(edge);
        let hard = stroke(aa);
        values.push(((gain * (soft + detail * (hard - soft))).min(1.0) * 255.0).round() as f32);
    }
}

pub(super) struct Focus {
    pub tiles: wgpu::Buffer,
    pub mark: wgpu::BindGroup,
    pub paint: wgpu::BindGroup,
}

impl Focus {
    pub fn new(
        device: &wgpu::Device,
        p: &Params,
        uniform: &wgpu::Buffer,
        profiles: &Profiles,
        mark: &wgpu::ComputePipeline,
        strokes: &wgpu::RenderPipeline,
    ) -> Self {
        let mut values = Vec::with_capacity(p.rows as usize * 1025);
        for row in 0..p.rows {
            profile(
                f64::from(row) / f64::from(p.rows),
                p.stroke_scale() as f64,
                p.radius as f64,
                &mut values,
            );
        }
        let lut = device.create_buffer_init(&wgpu::util::BufferInitDescriptor {
            label: Some("Range depth profiles"),
            contents: bytemuck::cast_slice(&values),
            usage: wgpu::BufferUsages::STORAGE,
        });
        let tiles = device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("Range visible contours"),
            size: u64::from((p.width as u32).div_ceil(8))
                * u64::from((p.height as u32).div_ceil(8))
                * 16,
            usage: wgpu::BufferUsages::STORAGE | wgpu::BufferUsages::COPY_DST,
            mapped_at_creation: false,
        });
        let mask = bind(
            device,
            mark.get_bind_group_layout(0),
            &[
                (0, uniform),
                (1, &profiles.vertices),
                (3, &tiles),
                (6, &lut),
            ],
        );
        let paint = bind(
            device,
            strokes.get_bind_group_layout(0),
            &[
                (0, uniform),
                (4, &tiles),
                (5, &profiles.vertices),
                (6, &lut),
            ],
        );
        Self {
            tiles,
            mark: mask,
            paint,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn sharp_quarter_then_soft_horizon() {
        fn row(z: f64) -> Vec<f32> {
            let mut result = Vec::new();
            profile(z, 1.0, 0.69, &mut result);
            result
        }
        assert_eq!(row(0.75), row(1.0));
        assert!(row(0.5)[0] > row(0.75)[0]);
        assert!(row(0.0)[0] > row(0.5)[0]);
        assert!(row(0.0)[1] < row(0.75)[1]);
        assert_eq!(row(0.0).len(), 1025);
    }
}
