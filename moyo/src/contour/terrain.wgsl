@group(0) @binding(1) var field: texture_storage_2d<rgba16float, write>;

fn lattice_hash(point: vec3<i32>, seed: u32) -> f32 {
    let p = bitcast<vec3<u32>>(point);
    var h = seed ^ (p.x * 0x9e3779b1u) ^ (p.y * 0x85ebca77u) ^ (p.z * 0xc2b2ae3du);
    h = (h ^ (h >> 16u)) * 0x7feb352du;
    h = (h ^ (h >> 15u)) * 0x846ca68bu;
    return f32((h ^ (h >> 16u)) >> 8u) * (1.0 / 8388608.0) - 1.0;
}

fn value_noise(point: vec3<f32>, seed: u32) -> f32 {
    let cell = vec3<i32>(floor(point));
    let f = fract(point);
    let s = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    let a = mix(lattice_hash(cell, seed), lattice_hash(cell + vec3(1, 0, 0), seed), s.x);
    let b = mix(lattice_hash(cell + vec3(0, 1, 0), seed), lattice_hash(cell + vec3(1, 1, 0), seed), s.x);
    let c = mix(lattice_hash(cell + vec3(0, 0, 1), seed), lattice_hash(cell + vec3(1, 0, 1), seed), s.x);
    let d = mix(lattice_hash(cell + vec3(0, 1, 1), seed), lattice_hash(cell + vec3(1, 1, 1), seed), s.x);
    return mix(mix(a, b, s.y), mix(c, d, s.y), s.z);
}

fn rotate(point: vec2<f32>) -> vec2<f32> {
    return mat2x2(vec2(0.80, 0.60), vec2(-0.60, 0.80)) * point;
}

fn elevation(position: vec2<f32>, time: f32, seed: u32) -> f32 {
    let detail = scene.terrain.x;
    let smoothness = select(0.0, scene.refinement.x, refined);
    let p = rotate(position) * mix(1.5, 4.6, scene.terrain.y);
    let warp = vec2(
        value_noise(vec3(p * 0.54 + vec2(11.3, -7.1), time * 0.66 + 8.2), seed ^ 101u),
        value_noise(vec3(rotate(p) * 0.57 + vec2(-4.2, 16.8), time * 0.51 + 13.4), seed ^ 257u),
    );
    let q = p + warp * mix(0.50, 0.95, detail) * mix(1.0, 0.56, smoothness);
    let broad = value_noise(vec3(q * 0.82 + vec2(4.87, 9.22), time + 0.37), seed ^ 307u);
    let relief = value_noise(vec3(rotate(q) * mix(1.49, 1.29, smoothness) + vec2(-11.8, 6.16), time * 0.77 + 0.64), seed ^ 431u);
    let fine = value_noise(vec3(q * mix(3.20, 2.66, smoothness) + vec2(5.21, -4.12), time * 0.53 + 0.43), seed ^ 503u);
    let grain = value_noise(vec3(rotate(q) * 5.60 + vec2(-2.28, 9.31), time * 0.41 + 0.21), seed ^ 607u);
    let accents = mix(0.32, 0.09, smoothness) * fine + mix(0.11, 0.0, smoothness) * grain;
    let land = 0.65 * broad + 0.30 * relief + detail * accents;
    return land * mix(0.53, 1.48, scene.terrain.z);
}

@compute @workgroup_size(8, 8)
fn generate(@builtin(global_invocation_id) id: vec3<u32>) {
    let extent = textureDimensions(field);
    if any(id.xy >= extent) {
        return;
    }

    let size = scene.canvas.xy;
    var uv = (vec2<f32>(id.xy) + 0.5) / vec2<f32>(extent);
    if refined {
        // Extra terrain outside the viewport keeps the slope continuous at its edges.
        let margin = scene.refinement.zw;
        uv = (uv - margin) / (1.0 - 2.0 * margin);
    }
    let position = (uv - 0.5) * size / min(size.x, size.y);
    let height = elevation(position, scene.canvas.z, scene.treatment.x);
    // Filtering the value and its rounding residual together keeps shallow slopes smooth.
    let coarse = quantizeToF16(height);
    textureStore(field, id.xy, vec4(coarse, height - coarse, 0.0, 1.0));
}
