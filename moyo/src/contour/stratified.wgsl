fn band_color(band: f32) -> vec3<f32> {
    let index = u32(clamp(band + 1.0, 0.0, f32(scene.treatment.y)));
    return scene.colors[index].rgb;
}

fn elevation_bands(height: f32) -> f32 {
    let count = f32(scene.treatment.y);
    if !refined {
        return (height - mix(-0.24, 0.34, scene.terrain.w)) * count / 0.58;
    }

    let coast = mix(-0.61, 0.22, scene.terrain.w);
    let position = (height - coast) / 0.91;
    let middle = clamp(position, 0.0, 1.0);
    let distribution = (scene.refinement.y - 0.5) * 1.5;
    return (position + distribution * middle * (1.0 - middle)) * count;
}

fn shade_layers(height: f32, bands: f32, edge: f32, coverage: f32) -> vec3<f32> {
    let scale = min(scene.canvas.x, scene.canvas.y);
    let gradient = vec2(dpdx(bands), dpdy(bands)) * scale;
    let slope = length(gradient);
    let light = dot(gradient, vec2(-0.65, -0.76)) / (slope + 2.0);
    let depth = scene.lighting.z;
    let softness = scene.lighting.y;
    let height_delta = abs(bands - edge);
    // Fade out before the nearest boundary changes, including when two terraces pinch together.
    let boundary_weight = 1.0 - smoothstep(0.24, 0.5, height_delta);
    let distance = height_delta / max(slope, 0.5);
    let shadow_reach = mix(0.002, 0.048, softness) * mix(0.5, 1.3, depth);
    let rim_reach = mix(0.005, 0.030, depth);
    let under_edge = (1.0 - smoothstep(0.0, shadow_reach, distance)) * boundary_weight;
    let over_edge = (1.0 - smoothstep(0.0, rim_reach, distance)) * boundary_weight;
    let step_exists = select(0.0, 1.0, edge >= 0.0 && edge < f32(scene.treatment.y));
    let down_shadow = under_edge * scene.lighting.x * mix(0.18, 0.68, depth)
        * (0.63 + 0.37 * light) * step_exists;
    let rim_light = over_edge * depth * (0.11 - 0.072 * light) * step_exists;

    // Sloped faces and the pale basin take on gentle colour variation away from the edges.
    let face_tone = 1.0 + depth * 0.18 * light;
    let basin_tint = depth * 0.23 * smoothstep(-0.68, -0.18, height);
    let pale_basin = mix(band_color(-1.0), band_color(0.0), basin_tint);
    let lower = select(band_color(edge - 1.0), pale_basin, edge <= 0.0);
    let upper = select(band_color(edge), pale_basin, edge < 0.0);
    let shaded_under = lower * (face_tone - down_shadow) + upper * (0.13 * down_shadow);
    return mix(shaded_under, upper * (face_tone + rim_light), coverage);
}

@fragment
fn fs_main(@builtin(position) pixel: vec4<f32>) -> @location(0) vec4<f32> {
    let height = sample_height(pixel.xy);
    let bands = elevation_bands(height);
    let edge = floor(bands + 0.5);
    let edge_width = select(scene.canvas.w, mix(0.5, 2.15, scene.lighting.w), refined);
    let half_pixel = clamp(edge_width * fwidth(bands), 0.0001, 0.49);
    let coverage = smoothstep(edge - half_pixel, edge + half_pixel, bands);
    var color = mix(band_color(edge - 1.0), band_color(edge), coverage);
    if refined {
        color = shade_layers(height, bands, edge, coverage);
    }
    return surface_color(color);
}
