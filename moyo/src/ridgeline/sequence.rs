//! Replayable Atmosphere 04 landforms. Shape and scheduling streams are
//! separate from terrain noise. Only five prior choices affect repeat rules.
use bytemuck::{Pod, Zeroable};
use std::f64::consts::{PI, TAU};

pub(super) fn generator(mut seed: u32) -> impl FnMut() -> f64 {
    move || {
        seed = seed.wrapping_add(0x6d2b79f5);
        let r = (seed ^ (seed >> 15)).wrapping_mul(1 | seed);
        let r = r.wrapping_add((r ^ (r >> 7)).wrapping_mul(61 | r)) ^ r;
        f64::from(r ^ (r >> 14)) / 4294967296.0
    }
}

#[derive(Clone, Copy, Debug)]
struct Visit {
    index: u64,
    kind: usize,
    start: f64,
    duration: f64,
    span: f64,
    lag: f64,
    flip: bool,
    features: [f64; 5],
    p: f64,
    q: f64,
    spread: f64,
    tilt: f64,
    shift: f64,
    scale: f64,
    accent: f64,
}

// Four 16-byte blocks, shared with the WGSL profile generator.
#[repr(C)]
#[derive(Clone, Copy, Pod, Zeroable, Debug, PartialEq)]
pub(super) struct Form {
    kind: u32,
    mirror: f32,
    tilt: f32,
    shift: f32,
    features: [f32; 5],
    p: f32,
    q: f32,
    accent: f32,
    gain: f32,
    span: f32,
    lag: f32,
    phase: f32,
}

impl Visit {
    fn form(self, seconds: f64) -> Form {
        let height = self.scale
            * (1.0
                + 0.098 * (self.accent - 0.5)
                + 0.043 * (seconds * 0.02548 + self.p * 0.52 + self.accent * PI).sin());
        Form {
            kind: self.kind as u32,
            mirror: (if self.flip { -1.0 } else { 1.0 } / self.spread) as f32,
            tilt: self.tilt as f32,
            shift: self.shift as f32,
            features: self.features.map(|x| x as f32),
            p: self.p as f32,
            q: self.q as f32,
            accent: self.accent as f32,
            gain: height as f32,
            span: self.span as f32,
            lag: self.lag as f32,
            phase: ((seconds - self.start) / self.duration) as f32,
        }
    }
}

pub(super) struct Sequence {
    seed: u32,
    last: [Option<Visit>; 6],
    history: [Option<usize>; 5],
    pair: Option<[Visit; 2]>,
}

impl Sequence {
    pub(super) fn new(seed: u32) -> Self {
        Self {
            seed,
            last: [None; 6],
            history: [None; 5],
            pair: None,
        }
    }

    fn append(&mut self, index: u64, start: f64) -> Visit {
        // Math.imul, xor and the generator all operate on the low 32 bits.
        let i = index as u32;
        let mut pick = generator((self.seed ^ 0x57cc209a).wrapping_add(i.wrapping_mul(0x7347121f)));
        let mut total = 0.0;
        let recent = self.history;
        let weights = self.last.map(|old| {
            let age = old.map(|v| index - v.index);
            let weight = match age {
                Some(1) => 0.0,
                Some(2) if recent[2] == recent[0] => 0.0,
                Some(2) => 0.43,
                Some(3) if recent[3] == recent[0] && recent[4] == recent[1] => 0.0,
                Some(3) => 0.72,
                _ => 1.0 + (age.unwrap_or(index + 1).saturating_sub(9) as f64 * 0.1).min(1.2),
            };
            total += weight;
            total
        });
        let score = pick() * total;
        let kind = weights.iter().position(|bound| score < *bound).unwrap();
        let duration = 54.0 + (29.0 * pick()).floor();
        let span = 0.21 + 0.155 * pick();
        let lag = (pick() - 0.5) * 0.138;
        let mut rand = generator((self.seed ^ 0x757620d3).wrapping_add(i.wrapping_mul(0x251ca8a9)));
        let accent = f64::from(self.seed.wrapping_add(i.wrapping_mul(0x9e3779b9))) / 4294967296.0;
        let mut visit;
        for attempt in 0..10 {
            visit = Visit {
                index,
                kind,
                start,
                duration,
                span,
                lag,
                accent,
                flip: rand() < 0.5,
                features: std::array::from_fn(|_| rand()),
                p: rand() * TAU,
                q: rand() * TAU,
                spread: 0.85 + rand() * 0.325,
                tilt: (rand() - 0.5) * 0.31,
                shift: (rand() - 0.5) * 0.110,
                scale: 0.885 + 0.19 * rand(),
            };
            if let Some(old) = self.last[kind] {
                let delta = (visit.features[0] - old.features[0]).abs()
                    + (visit.features[1] - old.features[1]).abs()
                    + 2.0 * (visit.spread - old.spread).abs()
                    + 3.0 * (visit.tilt - old.tilt).abs();
                if visit.flip == old.flip && delta <= 1.16 {
                    if attempt < 9 {
                        continue;
                    }
                    visit.flip = !old.flip;
                }
            }
            self.history.rotate_right(1);
            self.history[0] = Some(kind);
            self.last[kind] = Some(visit);
            return visit;
        }
        unreachable!()
    }

    pub(super) fn at(&mut self, seconds: f64) -> [Form; 2] {
        if self.pair.is_some_and(|p| seconds < p[0].start) {
            *self = Self::new(self.seed);
        }
        let mut pair = self.pair.unwrap_or_else(|| {
            let first = self.append(0, 0.0);
            [first, self.append(1, first.duration)]
        });
        while seconds >= pair[1].start {
            let next = pair[1];
            pair = [
                next,
                self.append(next.index + 1, next.start + next.duration),
            ];
        }
        self.pair = Some(pair);
        pair.map(|v| v.form(seconds))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn matches_approved_plan_and_rewinds() {
        let mut sequence = Sequence::new(2971);
        let first = sequence.at(5.0);
        for (t, kind) in [
            (0, 0),
            (60, 1),
            (114, 2),
            (184, 3),
            (262, 0),
            (329, 5),
            (406, 1),
            (472, 5),
            (536, 3),
            (605, 4),
            (663, 1),
            (739, 5),
        ] {
            let pair = sequence.at(t as f64);
            assert_eq!((pair[0].kind, pair[0].phase), (kind, 0.0));
            assert_ne!(pair[0].kind, pair[1].kind);
            if t == 262 {
                assert_ne!(pair[0].features, first[0].features);
            }
        }
        assert_eq!(sequence.at(5.0), first);
    }

    #[test]
    fn length_and_weighting_are_stable_on_long_runs() {
        for (seed, kind, duration) in [(0, 2, 58), (17, 0, 57), (2971, 0, 60), (u32::MAX, 0, 65)] {
            let mut s = Sequence::new(seed);
            for i in 0..10_000 {
                let v = s.append(i, 0.0);
                if i == 0 {
                    assert_eq!((v.kind, v.duration), (kind, duration as f64));
                }
                assert!((54.0..=82.0).contains(&v.duration));
                let h = s.history;
                assert_ne!(h[0], h[1]);
                assert!(h[0] != h[2] || h[1] != h[3]);
            }
        }
    }
}
