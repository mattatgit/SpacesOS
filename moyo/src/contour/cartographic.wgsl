// Integral of a unit-spaced pulse that draws a stroke around each integer elevation level.
fn stroke_integral(phase: f32, radius: f32) -> f32 {
    let period = phase + 0.5;
    return floor(period) * (2.0 * radius)
        + clamp(fract(period) - (0.5 - radius), 0.0, 2.0 * radius);
}

fn stroke_coverage(phase: f32, radius: f32, footprint: f32) -> f32 {
    let local = fract(phase + 0.5) - 0.5;
    let half_pixel = 0.5 * footprint;
    let area = stroke_integral(local + half_pixel, radius) - stroke_integral(local - half_pixel, radius);
    return clamp(area / footprint, 0.0, 1.0);
}

@fragment
fn fs_main(@builtin(position) pixel: vec4<f32>) -> @location(0) vec4<f32> {
    let height = sample_height(pixel.xy);
    let phase = height * scene.strokes.x + 0.37;
    let gradient = vec2(dpdx(phase), dpdy(phase));
    let footprint = max(abs(gradient.x) + abs(gradient.y), 0.00001);
    let display_scale = min(scene.canvas.x, scene.canvas.y) / 1080.0;
    let slope = length(gradient) * display_scale;
    let radius = min(0.47, 0.5 * scene.strokes.y * slope);
    var coverage = stroke_coverage(phase, radius, footprint);

    let interval = f32(scene.treatment.w);
    if interval > 0.0 {
        let major_phase = phase / interval;
        let major_footprint = max(footprint / interval, 0.00001);
        let major_radius = min(0.47, 0.5 * scene.strokes.w * slope) / interval;
        coverage += stroke_coverage(major_phase, major_radius, major_footprint)
            - stroke_coverage(major_phase, radius / interval, major_footprint);
    }

    // Give low basins room without changing the interval between elevation levels.
    let bias = scene.terrain.w;
    let basin = mix(-0.72, 0.31, bias);
    let visibility = mix(1.0, smoothstep(basin - 0.13, basin + 0.02, height), smoothstep(0.0, 0.2, bias));
    let alpha = clamp(coverage, 0.0, 1.0) * scene.strokes.z * visibility;
    return surface_color(mix(scene.colors[0].rgb, scene.colors[1].rgb, alpha));
}
