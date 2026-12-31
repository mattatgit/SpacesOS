// Atmosphere 04, ported from docs/moyo/range-ii-atmosphere at 654041d.
// All six forms share the same moving erosion field and continuous clock.
fn ease(value: f32) -> f32 { return smoothstep(0.0, 1.0, value); }
fn crag(v: f32) -> f32 { return 0.375 - sqrt(v*v + 0.00059); }
fn massif(x: f32, l: f32, r: f32) -> f32 {
    let a = x / select(r, l, x < 0.0);
    return 0.57 * max(0.0, 1.0 - sqrt(a*a + 0.00072)) + 0.43 * bell(a, 0.85);
}

fn section(g: Form, z: f32, t: f32, x: f32, f: f32) -> f32 {
    let a = g.a;
    let b = g.b;
    let c = g.c;
    let d = g.d;
    let e = g.e;
    let angle = g.p;
    let q = g.q;
    let phase = t + angle;
    let h = sin(0.73*t + q);
    let j = cos(0.92*t + angle);
    let sweep = 0.039*sin(phase*0.67) + 0.027*sin(6*z - 0.46*t + q);
    let amp = 0.95 + 0.095*sin(phase*0.81) + 0.048*sin(z*9 + t*0.39 + angle);
    let spurs = noise(z*6 + 6*a + t*0.21, 71 + b*8);
    let mirror = g.mirror;
    let axis = 0.5 + g.shift + (z - 0.34)*g.tilt;
    let far = bell(z - 0.092, 0.169);
    let toe = bell(z - 0.715 - 0.06*j, 0.20);
    switch g.kind {
    case 0u: { // Cut a meandering, widening chasm through two shelves of rock.
        let channel = 0.38 + 0.24*a + 0.094*sin(z*(5 + 2*b) + angle + 0.4*t) + sweep;
        let edge = 0.025 + 0.056*c + z*(0.057 + 0.094*d);
        let wall = bell(z - 0.37 - 0.07*h, 0.365);
        let shelf = (0.341 + 0.044*b + 0.021*spurs)*wall*amp;
        let terrace = 0.043 + 0.05*e;
        let spur = 0.24 + a*0.3;

        let u = (x - axis)*mirror + 0.5;
        let v = u - channel;
        let bank = abs(v) - edge;
        let k = bank + 0.015*f;
        let steps = 0.18*ease((k + 0.046 + z*0.02)*19) + 0.49*ease(k*40) + 0.23*ease((k - terrace)*29)
            + 0.10*ease((k - terrace - 0.068)*43);
        let crown = 0.106*massif(u - spur + 0.31 - 0.1*z, 0.12, 0.20) + 0.062*massif(u - 0.87
            + 0.095*z, 0.11, 0.12);
        let side = 1 - (0.30 - 0.20*e)*ease(0.5 + 21*v);
        return shelf*steps*side*(0.7 + 0.3*bell(bank - 0.081, 0.23)) + steps*crown*wall +
               0.054*far*bell(v + 0.08, 0.30) + 0.022*toe*bell(v - 0.35, 0.22);
    }
    case 1u: { // One asymmetric horn, a long talus apron, lower outlying crags.
        let loc = 0.175 + 0.284*a + sweep + (z - 0.32)*(0.21 + 0.22*e);
        let top = bell(z - 0.26 - 0.108*c - 0.063*h, 0.175 + 0.059*d);
        let back = bell(z - 0.155 - 0.045*j, 0.173);
        let arm = bell(z - 0.52 - 0.04*j, 0.19);
        let height = amp*(0.380 + 0.061*b);

        let u = (x - axis)*mirror + 0.5;
        let dx = u - loc;
        let head = massif(dx, 0.098 + 0.079*c, 0.205 + 0.18*e);
        let shoulder = massif(dx - 0.13 + 0.06*d, 0.125, 0.20);
        let foot = 0.153*arm*massif(dx + 0.14, 0.20, 0.32);
        return max(max(height*top*head, 0.215*top*shoulder), max(foot, 0.123*back*massif(u - 0.83
            + sweep, 0.30, 0.145)))+
                   0.021*top*head + 0.068*toe*bell(dx - 0.18, 0.165) + 0.065*far*bell(u - 0.34, 0.28);
    }
    case 2u: { // A tilted plateau with a stepped fault and detached rock below.
        let edge = 0.305 + 0.305*a + sweep - 0.114*(z - 0.38) + 0.015*spurs;
        let plateau = bell(z - 0.335 - 0.067*h, 0.255 + 0.051*c);
        let cap = (0.325 + 0.061*d + 0.015*spurs)*amp*plateau;
        let foot = bell(z - 0.493 - 0.055*j, 0.30);
        let offset = 0.15 + 0.13*b;

        let u = (x - axis)*mirror + 0.5;
        let dx = edge - u;
        let lip = dx + 0.011*f;
        let rise = 0.18*ease((lip + 0.123)*8) + 0.19*ease((lip + 0.043)*29) + 0.44*ease((lip + 0.003)*52)
            + 0.19*ease((lip - 0.021)*42);
        let slope = (0.56 + 0.44*bell(dx - 0.065, 0.29 + 0.09*b))*(1.045 - 0.51*dx);
        let outcrop = 0.192*foot*(0.74 + 0.34*e)*massif(dx + offset, 0.107, 0.046 + 0.047*e);
        let scree = 0.096*toe*massif(dx + 0.10, 0.24, 0.35);
        return max(max(cap*rise*slope, outcrop), scree) + 0.05*foot*bell(dx + 0.061, 0.205) + 0.06*far*bell(dx
            + 0.29, 0.23);
    }
    case 3u: { // A long, broken divide runs obliquely through the frame.
        let bend = 0.119 + 0.096*a + 0.144*z + sweep;
        let first = 0.135 + 0.23*b;
        let last = 0.636 + 0.21*d;

        let u = (x - axis)*mirror + 0.5;
        let dz = z - bend - (0.52 - 0.22*c)*(u - 0.3);
        let serration = (0.071 + 0.117*c)*massif(u - first, 0.108, 0.162) + (0.095
            + 0.101*e)*massif(u - last, 0.156, 0.075) + (0.08
            + 0.082*a)*massif(u - 0.398 - 0.17*g.accent, 0.09, 0.143) + 0.05*massif(u - 0.36, 0.046, 0.10);
        let crest = (0.218 + 0.036*h + 0.057*e + 0.021*spurs + serration)*bell(u - 0.47, 0.49 + 0.17*a)*amp;
        let divide = massif(dz, 0.19, 0.226 + 0.124*d);
        let spur = 0.11*toe*massif(u - 0.35 - 0.6*(z - 0.76) + sweep, 0.18, 0.31);
        return crest*divide + 0.037*far*bell(u - 0.24, 0.25) + spur;
    }
    case 4u: { // A quiet glacial floor. Distant peaks are framed by closer slopes.
        let opening = 0.32 + 0.36*b + (0.04 + 0.22*d)*(z - 0.62) + sweep;
        let left = bell(z - 0.47 - 0.082*h, 0.306);
        let right = bell(z - 0.626 + 0.12*j, 0.287);
        let gate = 0.18 + 0.1*d;
        let farPeak = bell(z - 0.098 - 0.07*c, 0.114);

        let u = (x - axis)*mirror + 0.5;
        let dx = u - opening;
        let v = dx - 0.20*(z - 0.45);
        let lhs = 0.366*left*massif(v + gate + 0.22, 0.37, 0.33 + 0.19*a);
        let rhs = (0.351 + 0.135*e)*right*massif(dx - gate - 0.17, 0.29 + 0.093*c, 0.365);
        let snow = (0.196 + 0.076*d)*farPeak*(massif(dx - 0.066, 0.22, 0.149) + 0.59*massif(dx
            + 0.125, 0.12, 0.104));
        return max(max(amp*lhs, rhs), snow) + 0.031*far*bell(dx, 0.286) + 0.024*toe*bell(dx + 0.22, 0.233);
    }
    default: { // Two adjacent needles share a saddle. A low ridge crosses in front.
        let loc = 0.216 + 0.292*a + sweep - 0.089*(z - 0.36);
        let gap = 0.111 + 0.205*b;
        let l = bell(z - 0.24 - 0.09*d + 0.065*j, 0.194);
        let r = bell(z - 0.359 + 0.10*c - 0.06*h, 0.188);
        let saddle = bell(z - 0.35, 0.286);
        let fore = bell(z - 0.735 + 0.083*h, 0.158);

        let u = (x - axis)*mirror + 0.5;
        let dx = u - loc;
        let peak = (0.341 + 0.093*d)*l*massif(dx, 0.213, 0.081 + 0.04*b);
        let other = (0.341 + 0.095*e)*r*massif(dx - gap, 0.077 + 0.044*b, 0.161);
        let yoke = 0.152*saddle*bell(dx - gap*0.5, 0.173 + 0.058*c);
        return amp*(max(max(peak, other), yoke) + 0.33*yoke)
            + 0.112*fore*massif(dx - 0.21 - 0.15*j, 0.31, 0.249) + 0.059*far*bell(dx + 0.16, 0.30);
    }
    }
}

@compute @workgroup_size(64)
fn terrain(@builtin(global_invocation_id) id: vec3u) {
    if id.x >= p.columns { return; }
    let PI = 3.141592653589793;
    let wide = max(1.0, p.width/(1.86*p.height));
    let x = 0.5 - 0.5*wide + (f32(id.x) - 1.0)*wide/f32(p.core);
    // Omit z = 1. The last interval belongs to the black foreground gap.
    let z = f32(id.y)/f32(p.rows);
    let units = p.amplitude;
    let scale = units*p.relief;
    let base = p.height - (1.0 - z)*p.span;
    let foot = ease((1.0 - z)*6.6);
    let grain = p.grain;
    let t = p.time;
    let begin = p.old.span + (z - 0.5)*p.old.lag;
    let finish = 0.974 + (z - 0.5)*p.old.lag*0.23;
    let v0 = clamp((p.old.phase - begin)/(finish - begin), 0.0, 1.0);
    let alpha = v0*v0*v0*(10.0 + v0*(6.0*v0 - 15.0));
    let jitter = noise(z*129.0, 28.0 + 0.22*t);
    let width = 0.120*units;
    let b = 0.782*units - (p.height - base) - width;
    let roll = noise(x*4.3 + 2.1, z*4.15 + 5.76 + 0.33*t);
    let fold = noise(x*11 - 0.105*t, 7*z + 0.19*t + 32);
    let v = z + 0.049*noise(5.3*x + 0.12*t, 4.8*z - 0.24*t + 55);
    let u = x + 0.033*roll + 0.0101*fold;
    let l = crag(noise(9.8*u + 1.7*v + 0.17*t, 6.3*v + 0.295*t + 19));
    let g = crag(noise(u*22 - 4.8*v - 0.24*t, 10.3*v + 0.39*t + 33));
    let small = crag(noise(u*49 + 7*v, 22*v + 0.41*t + 79));
    let edge = crag(noise((u*0.81 + x*0.19)*95 - 6*v, 39*v + 0.37*t + 201));
    let grit = noise((u*0.67 + x*0.33)*215 + 14*v, 88*v + 0.40*t + 98);
    let fine = noise((u*0.42 + x*0.58)*417, 103*v - 0.55*t + 45);
    let sand = noise(x*623, 185*z + 3 + 0.45*t);
    let rock = section(p.old, z, t, u, g)*p.old.gain;
    var form = rock;
    if alpha > 0.0 {
        form = mix(rock, section(p.next, z, t, u, g)*p.next.gain, alpha)*(1 + 0.46*alpha*(1 - alpha));
    }
    let vein = 0.49*l + 0.327*g + 0.181*small + 0.096*edge + 0.038*grit + 0.015*fine;
    let erosion = 0.94 + 0.108*roll + 0.046*fold + grain*vein;
    let ground = (0.022 + 0.015*roll + 0.008*fold + 0.009*l + 0.006*g)*(0.31 + 0.69*sin(z*PI));
    let detail = grain*(0.00159 + 0.00191*ease(form*9))*((0.47*sand + 0.73*fine) + 0.77*grit);
    let rise = scale*(foot*(form*erosion + ground) + detail);

    let excess = max(0.0, rise - b);
    let y = base - (min(rise, b) + width*excess/sqrt(excess*excess + width*width));
    let shoulder = max(0.45, 0.00065*units);
    let knee = p.height - max(1.0, floor(0.002*units)) - p.radius - 1.0 - shoulder;
    let over = max(0.0, y - knee);
    let limited = min(y, knee) + over/(1.0 + over/shoulder);
    let opacity = 0.66 + 0.295*ease(z*2.95) + 0.033*sin(z*PI) + 0.011*jitter;
    points[id.y*p.columns + id.x] = vec4f((f32(id.x) - 1.0)*p.dx, limited, 0.0, opacity);
}
