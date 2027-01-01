// The private locker worker uses the same Moyo scene and shaders without a
// window, desktop connection or event loop. No input other than frame times.
use anyhow::{Context, Result, ensure};
use std::{
    fs::OpenOptions,
    io::{Read, Write},
    os::unix::fs::FileExt,
    time::Duration,
};
use winit::dpi::PhysicalSize;

pub fn run(options: &crate::Options, size: &str) -> Result<()> {
    let (width, height) = size.split_once('x').context("frame dimensions")?;
    let (w, h) = (width.parse::<u32>()?, height.parse::<u32>()?);
    ensure!((64..=1920).contains(&w) && (64..=1440).contains(&h) && w % 64 == 0);
    ensure!(matches!(
        options.ridgeline.study,
        crate::ridgeline::Study::Range | crate::ridgeline::Study::Drift
    ));
    let slot = OpenOptions::new().write(true).open("/proc/self/fd/198")?;
    let bytes = u64::from(w * h * 4);
    ensure!(slot.metadata()?.len() == bytes);
    let instance = wgpu::Instance::new(&wgpu::InstanceDescriptor {
        backends: wgpu::Backends::VULKAN,
        ..Default::default()
    });
    let adapter = pollster::block_on(instance.request_adapter(&wgpu::RequestAdapterOptions {
        power_preference: wgpu::PowerPreference::LowPower,
        ..Default::default()
    }))?;
    let (device, queue) = pollster::block_on(adapter.request_device(&wgpu::DeviceDescriptor {
        required_limits: wgpu::Limits::downlevel_defaults().using_resolution(adapter.limits()),
        ..Default::default()
    }))?;
    let format = wgpu::TextureFormat::Rgba8UnormSrgb;
    let extent = wgpu::Extent3d {
        width: w,
        height: h,
        depth_or_array_layers: 1,
    };
    let texture = device.create_texture(&wgpu::TextureDescriptor {
        label: None,
        size: extent,
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format,
        usage: wgpu::TextureUsages::COPY_SRC | wgpu::TextureUsages::RENDER_ATTACHMENT,
        view_formats: &[],
    });
    let view = texture.create_view(&Default::default());
    let target = device.create_buffer(&wgpu::BufferDescriptor {
        label: None,
        size: bytes,
        usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    });
    let mut scene =
        crate::ridgeline::Ridgeline::new(&device, format, PhysicalSize::new(w, h), options);
    let mut input = std::io::stdin().lock();
    let mut output = std::io::stdout().lock();
    let mut request = [0; 8];
    while input.read_exact(&mut request).is_ok() {
        let elapsed = u64::from_le_bytes(request);
        ensure!(elapsed <= 86_400_000);
        let mut encoder = device.create_command_encoder(&Default::default());
        scene.encode(&queue, &mut encoder, &view, Duration::from_millis(elapsed));
        encoder.copy_texture_to_buffer(
            texture.as_image_copy(),
            wgpu::TexelCopyBufferInfo {
                buffer: &target,
                layout: wgpu::TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(w * 4),
                    rows_per_image: Some(h),
                },
            },
            extent,
        );
        let submission = queue.submit([encoder.finish()]);
        let (tx, rx) = std::sync::mpsc::channel();
        let slice = target.slice(..);
        slice.map_async(wgpu::MapMode::Read, move |r| {
            let _ = tx.send(r);
        });
        device.poll(wgpu::PollType::wait_for(submission))?;
        rx.recv()??;
        slot.write_all_at(&slice.get_mapped_range(), 0)?;
        target.unmap();
        output.write_all(b"F")?;
        output.flush()?;
    }
    Ok(())
}
