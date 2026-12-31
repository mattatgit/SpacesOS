struct Scene {
    // Physical canvas size, terrain time, and edge coverage width.
    canvas: vec4<f32>,
    // Complexity, spatial scale, amplitude, and composition bias (0 to 1).
    terrain: vec4<f32>,
    // Seed, band count, whether to encode linear colour, and major contour interval.
    treatment: vec4<u32>,
    // Shadow intensity, shadow softness, layer depth, and edge softness.
    lighting: vec4<f32>,
    // Contour smoothness, elevation distribution, and the texture's one-texel margins in UV units.
    refinement: vec4<f32>,
    // Cartographic density, line width, opacity, and major line width.
    strokes: vec4<f32>,
    colors: array<vec4<f32>, 25>,
}

override refined: bool = true;

@group(0) @binding(0) var<uniform> scene: Scene;
