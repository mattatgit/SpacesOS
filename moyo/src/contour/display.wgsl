@group(0) @binding(1) var terrain: texture_2d<f32>;
@group(0) @binding(2) var terrain_sampler: sampler;

@vertex
fn vs_main(@builtin(vertex_index) index: u32) -> @builtin(position) vec4<f32> {
    let corners = array(vec2(-1.0, -1.0), vec2(3.0, -1.0), vec2(-1.0, 3.0));
    return vec4(corners[index], 0.0, 1.0);
}

fn sample_height(pixel: vec2<f32>) -> f32 {
    var uv = pixel / scene.canvas.xy;
    if refined {
        let margin = scene.refinement.zw;
        uv = margin + uv * (1.0 - 2.0 * margin);
    }
    let parts = textureSample(terrain, terrain_sampler, uv).rg;
    return parts.x + parts.y;
}

fn surface_color(color: vec3<f32>) -> vec4<f32> {
    if scene.treatment.z != 0u {
        let srgb = select(1.055 * pow(color, vec3(1.0 / 2.4)) - 0.055, color * 12.92, color <= vec3(0.0031308));
        return vec4(srgb, 1.0);
    }
    return vec4(color, 1.0);
}
