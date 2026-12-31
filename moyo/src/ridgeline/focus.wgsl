// One bit per contour intersecting each 8 x 8 tile, up to 120 traces.
// Masks bound the work at each pixel without an image layer per contour.
@group(0) @binding(3) var<storage, read_write> tiles: array<atomic<u32>>;
@group(0) @binding(4) var<storage, read> masks: array<u32>;
@group(0) @binding(5) var<storage, read> vertices: array<vec4f>;
@group(0) @binding(6) var<storage, read> profiles: array<f32>;

fn tile(xy: vec2u) -> u32 {
    return (xy.y * ((u32(p.width) + 7u) / 8u) + xy.x) * 4u;
}

fn clipped(a: vec4f, b: vec4f) -> vec4f {
    var start = a.xy;
    var end = b.xy;
    if a.z <= 0.0 { start = mix(a.xy, b.xy, a.z / (a.z - b.z)); }
    if b.z <= 0.0 { end = mix(a.xy, b.xy, a.z / (a.z - b.z)); }
    return vec4f(start, end);
}

@compute @workgroup_size(64)
fn mark(@builtin(global_invocation_id) id: vec3u) {
    if id.x + 1u >= p.columns { return; }
    let i = id.y * p.columns + id.x;
    let a = points[i];
    let b = points[i+1u];
    if max(a.z, b.z) <= 0.0 { return; }
    let ends = clipped(a, b);
    let pad = profiles[id.y * 1025u];
    let lo = vec2u(max(min(ends.xy, ends.zw) - pad, vec2f(0.0))) / 8u;
    let hi = vec2u(min(max(ends.xy, ends.zw) + pad,
        vec2f(p.width, p.height) - 1.0)) / 8u;
    for (var y = lo.y; y <= hi.y; y++) {
        for (var x = lo.x; x <= hi.x; x++) {
            atomicOr(&tiles[tile(vec2u(x,y)) + id.y / 32u], 1u << (id.y & 31u));
        }
    }
}

@vertex
fn canvas(@builtin(vertex_index) index: u32) -> @builtin(position) vec4f {
    return vec4f(f32(index & 1u) * 4.0 - 1.0, f32(index >> 1u) * 4.0 - 1.0, 0.0, 1.0);
}

// Max coverage within ONE trace avoids bright knots. Different traces
// composite in order, using the height above each trace's own ground.
fn layer(pixel: vec2f, row: u32, dst: vec3f) -> vec3f {
    let lut = row * 1025u;
    let r = profiles[lut];
    let start = u32(max(0.0, ceil((pixel.x - r) / p.dx)));
    let end = min(p.columns - 2u, u32(floor((pixel.x + r) / p.dx)) + 1u);
    var nearest = r * r;
    let offset = row * p.columns;
    for (var j = start; j <= end; j++) {
        let a = vertices[offset + j];
        let b = vertices[offset + j + 1u];
        if max(a.z, b.z) <= 0.0 { continue; }
        let ends = clipped(a, b);
        let edge = ends.zw - ends.xy;
        let v = pixel - ends.xy;
        let t = clamp(dot(v, edge) / max(dot(edge, edge), 1e-12), 0.0, 1.0);
        let delta = v - edge * t;
        nearest = min(nearest, dot(delta, delta));
    }
    let k = u32(nearest * (1024.0 / (r * r)));
    if k >= 1024u { return dst; }
    let coverage = profiles[lut + 1u + k];
    let alpha = round(coverage * vertices[offset].w * (256.0 / 255.0));
    let base = p.height - (1.0 - f32(row) / f32(p.rows)) * p.span;
    let height = max(0.0, floor(base) - floor(pixel.y));
    let level = smoothstep(0.0, p.amplitude * p.relief * 0.33, height);
    let ink = round(mix(vec3f(186.0, 232.0, 2.0), p.ink.rgb * 255.0, level));
    return floor((dst * (256.0 - alpha) + ink * alpha + 128.0) / 256.0);
}

@fragment
fn compose(@builtin(position) pixel: vec4f) -> @location(0) vec4f {
    var color = vec3f(0.0);
    let base = tile(vec2u(pixel.xy) / 8u);
    for (var word = (p.rows + 31u) / 32u; word > 0u; word--) {
        var bits = masks[base + word - 1u];
        while bits != 0u {
            let bit = firstLeadingBit(bits);
            color = layer(pixel.xy, (word - 1u) * 32u + bit, color);
            bits ^= 1u << bit;
        }
    }
    color /= 255.0;
    if srgb {
        color = select(pow((color + 0.055) / 1.055, vec3f(2.4)),
                       color / 12.92, color <= vec3f(0.04045));
    }
    return vec4f(color, 1.0);
}
