// Profile equations follow terrainEngine in docs/ridgeline/Moyo-Ridgeline.html.
// Screen coordinates are physical pixels measured down from the upper left.
struct Params {
    width: f32, height: f32, dx: f32, amplitude: f32,
    bottom: f32, span: f32, ceiling: f32, radius: f32,
    time: f32, relief: f32, grain: f32, left: f32,
    core: u32, wing: u32, columns: u32, rows: u32,
    ink: vec4f,
}
@group(0) @binding(0) var<uniform> p: Params;
@group(0) @binding(1) var<storage, read_write> points: array<vec4f>;
@group(0) @binding(2) var<storage, read> table: array<f32>;
override study: u32 = 0u;
override srgb: bool = true;

fn noise(x: f32, y: f32) -> f32 {
    let i = floor(x);
    let j = floor(y);
    let k = u32(i32(i) + 241 * i32(j));
    let u = smoothstep(0.0, 1.0, x - i);
    let v = smoothstep(0.0, 1.0, y - j);
    return mix(mix(table[k & 65535u], table[(k+1u) & 65535u], u),
               mix(table[(k+241u) & 65535u], table[(k+242u) & 65535u], u), v);
}

fn bell(x: f32, width: f32) -> f32 {
    let a = x / width;
    return exp(-a * a);
}

fn rock(h: f32) -> f32 {
    return 0.54 - sqrt(h*h + 0.0008);
}

@compute @workgroup_size(64)
fn generate(@builtin(global_invocation_id) id: vec3u) {
    if id.x >= p.columns { return; }
    let x = (f32(id.x) - f32(p.wing)) / f32(p.core);
    let z = f32(id.y) / f32(p.rows - 1u);
    let base = p.bottom - (1.0 - z) * p.span;
    let time = p.time;
    let grain = p.grain;
    let pa = noise(5.4, 5.88);
    let pb = noise(7.12, 16.38);
    let pc = noise(19.7, 4.1);
    let grainRow = noise(z*193.0+40.0, 75.0+0.22*time);
    var height: f32;
    var opacity: f32;
    if study == 0u { // Range
        let phase = pa*1.6;
        let drift1 = 0.057*sin(0.73*time + phase) + 0.046*sin(0.511*time);
        let drift2 = 0.054*sin(1.039*time + pb*3.0) + 0.033*sin(0.491*time);
        let power1 = 0.77 + 0.237*cos(time*0.96 + pb) + 0.073*sin(0.28*time + pa);
        let power2 = 0.78 + 0.25*sin(time*0.79 + phase - 0.34) + 0.091*sin(0.48*time - pc);
        let seedShift = 0.2*pa;
        let bend1 = 0.035*sin(z*7.5 + 0.46*time + pb*3.0) + seedShift*0.12;
        let bend2 = 0.04*sin(z*6.3 - 0.38*time + pc*4.0);
        let c1 = 0.36 + drift1 + bend1;
        let c2 = 0.65 + drift2 + bend2;
        let b1 = 0.25 + 0.06*sin(time*1.04 + 1.6 + pb);
        let b2 = 0.4 + 0.1*sin(time*0.61 + 2.91 + pc);
        let h1 = power1*bell(z - b1, 0.211);
        let h2 = power2*bell(z - b2, 0.244);
        let h3 = bell(z - 0.61 - 0.12*sin(time*0.96 + pa), 0.22);
        let erode = 1.0 + 0.31*noise(z*5.0 + 0.203*time, 17.2) + 0.09*pa;
        let a3 = 0.4 + 0.17*sin(time*0.63);
        let a4 = 0.21 + 0.067*sin(0.69*time + pc);
        let a5 = 0.244 + 0.119*sin(0.71*time + 0.8);
        let h4 = bell(z - 0.84 - 0.06*sin(time*0.77 + pb), 0.16);
        let h5 = bell(z - 0.16 - 0.04*sin(0.71*time), 0.26);
        let ease = smoothstep(0.0, 1.0, (1.0 - z)*9.0);
        let rim = (0.53 + 0.47*sin(z*3.14159265))*(0.99 + 0.016*grainRow);
        let dist = min(x, 1.0 - x);
        let ramp = smoothstep(0.0, 1.0, (dist - 0.01)*6.4);
        let m = noise(5.0*x + 2.1, 4.0*z + 5.76 + 0.33*time);
        let u = x + 0.035*m + 0.013*noise(x*13.0 - 0.13*time, 7.3*z + 0.23*time + 32.0);
        let v = z + 0.063*noise(6.1*x + 0.14*time, 4.7*z - 0.29*time + 55.0);
        let p1 = u - c1 - 0.08*(z - 0.23);
        let p2 = u - c2 - 0.12*(z - 0.43);
        let a = h1*(0.46*bell(p1, 0.155) + 0.54*max(0.0, 1.0 - abs(p1 + 0.017)*10.0*erode));
        let b = h2*(0.50*bell(p2, 0.171) + 0.50*max(0.0, 1.0 - abs(p2 - 0.025)*9.73));
        let c = a3*h3*bell(u - 0.47 - bend2, 0.235);
        let d = a4*h4*(bell(u - 0.26 - bend1, 0.126) + 0.65*bell(u - 0.76 - drift1, 0.14));
        let e = a5*h5*bell(u - 0.76 + bend1, 0.135);
        let big = max(max(max(a, b), max(c, d)), e)*0.64 + (a + b + c + d + e)*0.36;
        let r = 9.5*u + 2.0*v + 0.22*time;
        let low = rock(noise(r, 6.2*v + 0.34*time + 19.0));
        let mid = rock(noise(u*21.0 - 5.0*v - 0.27*time, 10.3*v + 0.46*time + 33.0));
        let small = rock(noise(u*48.0 + 8.0*v, 23.0*v + 0.48*time + 79.0));
        let crag = rock(noise((u*0.81 + x*0.19)*94.0 - 6.0*v, 41.0*v + 0.42*time + 201.0));
        let grit = noise((u*0.67 + x*0.33)*215.0 + 18.0*v, 88.0*v + 0.44*time + 98.0);
        let high = noise((u*0.42 + x*0.58)*417.0, 103.0*v - 0.61*time + 45.0);
        let sand = noise(x*619.0, 185.0*z + 3.0 + 0.51*time);
        let elev = 0.91 + 0.22*m + grain*(0.60*low + 0.40*mid + 0.212*small + 0.142*crag + 0.038*grit + 0.015*high);
        let foot = ramp*(0.024 + 0.022*noise(x*8.0 + 2.0, z*8.0 + time*0.23) + 0.008*mid);
        height = ease*(0.455*big*ramp*elev + foot) + (0.00145 + 0.00155*ramp)*grain*(sand*0.38 + high + grit*0.72);
        opacity = 0.76 + 0.23*rim;
    } else if study == 1u { // Pulse
        let pz = time - 2.7*z;
        let carrier = 0.49 + 0.043*sin(z*5.0 + 0.5*time + pb) + 0.021*noise(z*6.0, 0.52*time + 5.0);
        let gate = 0.57 + 0.46*noise(z*13.2, time*0.55 + 17.0) + 0.18*noise(z*52.0 + 11.0, 0.63*time);
        let tail = 0.53 + 0.37*noise(z*11.3, time*0.54 + 36.0);
        let u = x - carrier;
        let warp = noise(x*7.0 + 0.19*time, z*14.0 + 50.0 + 0.48*time);
        let core = bell(u + 0.047 + 0.024*warp, 0.091);
        let outer = bell(u - 0.085 - 0.024*warp, 0.063);
        let field = 0.17*bell(u, 0.232) + core*gate + outer*tail*0.79;
        let v = x + 0.023*warp;
        let a = noise(v*28.0 + 0.15*time, z*42.0 + 0.37*time + 11.0);
        let b = noise(v*52.0 - 0.19*time, z*75.0 + 0.48*time + 16.0);
        let c = noise(v*109.0 + 0.08*time, z*130.0 + 0.4*time);
        let d = noise(v*211.0, z*131.0 + 0.60*time + 35.0);
        let f = noise(v*407.0, z*96.0 + 0.52*time + 189.0);
        let y = 0.35 + 0.055*cos(pz*2.32) + a*0.206 + (b*0.207 + c*0.119 + d*0.062 + f*0.036)*grain;
        height = 0.198*field*max(0.015, y) + (0.0025 + field*0.004)*(c + d*0.57 + f*0.49)*grain;
        opacity = 0.925 + 0.073*grainRow;
    } else { // Drift
        let a = 0.083*sin(time*0.65 + pb*3.0);
        let offset = x - 0.082*z + 0.044*sin(7.0*z + 0.5*time) + 0.052*noise(x*3.0 + 0.2*time, z*2.8 + 0.25*time);
        let u = offset + 0.018*sin(10.0*offset + 5.0*z + 0.47*time);
        let zf = z + 0.038*noise(4.0*x + 2.04, z*3.78 + 0.27*time);
        let c = sin(0.82*time + pa*5.0);
        let e = 0.097*cos(0.69*time - 0.8 + pc);
        let m1 = bell(zf - 0.18 + 0.066*c, 0.221)*(0.17 + 0.30*bell(u - 0.62 - a, 0.201) + 0.11*bell(u - 0.13, 0.29));
        let m2 = bell(zf - 0.436 - e, 0.186)*(0.07 + 0.33*bell(u - 0.177 - e, 0.247) + 0.125*bell(u - 0.89 + a, 0.198));
        let m3 = bell(zf - 0.68 - 0.069*sin(0.98*time), 0.173)*(0.08 + 0.267*bell(u - 0.87 + 0.12*c, 0.289));
        let m4 = bell(zf - 0.92 + 0.058*c, 0.153)*(0.025 + 0.249*bell(u - 0.31 - a, 0.31) + 0.167*bell(u + 0.069, 0.152));
        let wave = noise(4.2*u - 0.25*time, 4.0*z + time*0.56);
        let f = noise(u*8.0 + time*0.15, z*8.0 + time*0.32);
        let g = noise(u*17.2 + time*0.17, z*14.0 - 0.56*time + 34.0);
        let sea = 0.041*wave + 0.012*f;
        height = (m1 + m2 + m3 + m4)*(0.94 + 0.087*wave + grain*(f*0.27 + g*0.184 + 0.085*noise(u*39.0, z*27.0 - 0.51*time) + 0.049*noise(u*79.0, z*32.0 + 0.47*time))) + sea;
        opacity = 0.36 + 0.64*sqrt(z);
    }

    // Ease tall peaks into the reserved sky without clipping their tips.
    let rise = height * p.relief * p.amplitude;
    let band = 0.125 * p.amplitude;
    let knee = base - p.ceiling - band;
    let over = max(0.0, rise - knee);
    let y = base - (min(rise, knee) + band * over / (over + band));
    let screen_x = p.left + (f32(id.x) - f32(p.wing)) * p.dx;
    points[id.y * p.columns + id.x] = vec4f(screen_x, y, 0.0, opacity);
}

// Each lane walks its own column from foreground to sky. Store signed gaps
// so the vertex stage can clip even a partially occluded segment exactly.
@compute @workgroup_size(64)
fn silhouette(@builtin(global_invocation_id) id: vec3u) {
    if id.x >= p.columns { return; }
    var sky = 2.0 * p.height;
    for (var row = p.rows; row > 0u; row--) {
        let index = (row - 1u) * p.columns + id.x;
        let y = points[index].y;
        points[index].z = sky - y;
        sky = min(sky, y);
    }
}

struct Stroke {
    @builtin(position) position: vec4f,
    @location(0) @interpolate(flat) ends: vec4f,
    @location(1) @interpolate(flat) opacity: f32,
}

@vertex
fn segment(@builtin(vertex_index) corner: u32, @location(0) a: vec4f, @location(1) b: vec4f) -> Stroke {
    var out: Stroke;
    // Consecutive points span a row boundary when x goes backwards.
    if b.x <= a.x || max(a.z, b.z) <= 0.0 {
        out.position = vec4f(2.0, 2.0, 0.0, 1.0);
        return out;
    }
    var start = a.xy;
    var end = b.xy;
    if a.z <= 0.0 { start = mix(a.xy, b.xy, a.z / (a.z - b.z)); }
    if b.z <= 0.0 { end = mix(a.xy, b.xy, a.z / (a.z - b.z)); }
    let pad = p.radius + 0.5;
    let xy = select(min(start, end) - pad, max(start, end) + pad,
                    vec2<bool>((corner & 1u) != 0u, (corner & 2u) != 0u));
    let clip = xy * vec2f(2.0 / p.width, -2.0 / p.height) + vec2f(-1.0, 1.0);
    out.position = vec4f(clip, 0.0, 1.0);
    out.ends = vec4f(start, end);
    out.opacity = a.w;
    return out;
}

@fragment
fn stroke(in: Stroke) -> @location(0) vec4f {
    let offset = in.position.xy - in.ends.xy;
    let edge = in.ends.zw - in.ends.xy;
    let t = clamp(dot(offset, edge) / max(dot(edge, edge), 1e-10), 0.0, 1.0);
    let d = length(offset - t * edge);
    let coverage = clamp(p.radius + 0.5 - d, 0.0, min(1.0, 2.0*p.radius));
    // Canvas composites opacity in encoded color space. Undo surface encoding.
    let color = p.ink.rgb * (coverage * in.opacity);
    if srgb {
        let linear = select(pow((color + 0.055)/1.055, vec3f(2.4)), color/12.92, color <= vec3f(0.04045));
        return vec4f(linear, 1.0);
    }
    return vec4f(color, 1.0);
}
