struct Frame {
    resolution: vec2<f32>,
    elapsed_seconds: f32,
    padding: f32,
}

@group(0) @binding(0) var<uniform> frame: Frame;

@vertex
fn vs_main(@builtin(vertex_index) index: u32) -> @builtin(position) vec4<f32> {
    let corners = array(vec2(-1.0, -1.0), vec2(3.0, -1.0), vec2(-1.0, 3.0));
    return vec4(corners[index], 0.0, 1.0);
}

@fragment
fn fs_main(@builtin(position) pixel: vec4<f32>) -> @location(0) vec4<f32> {
    let uv = (2.0 * pixel.xy - frame.resolution) / frame.resolution.y;
    let t = frame.elapsed_seconds;
    let wave = 0.5 + 0.5 * sin(3.0 * uv.x + 2.2 * uv.y + sin(4.0 * uv.y - 0.8 * t) + 0.7 * t);
    let glow_center = vec2(0.65 * sin(0.65 * t), 0.42 * cos(0.52 * t));
    let glow = 1.0 - smoothstep(0.06, 1.15, length(uv - glow_center));
    let color = mix(vec3(0.008, 0.014, 0.040), vec3(0.025, 0.30, 0.38), wave * wave);
    return vec4(color + glow * vec3(0.28, 0.10, 0.035), 1.0);
}
