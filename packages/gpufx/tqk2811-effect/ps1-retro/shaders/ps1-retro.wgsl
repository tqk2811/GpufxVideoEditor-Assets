// Integer hash (PCG output step): the same numbers on every GPU.
fn fx_hash(x: u32) -> u32 {
    let v = x * 747796405u + 2891336453u;
    let w = ((v >> ((v >> 28u) + 4u)) ^ v) * 277803737u;
    return (w >> 22u) ^ w;
}

// Random number in [0, 1) of three integers.
fn fx_rand(a: i32, b: i32, c: i32) -> f32 {
    let h = fx_hash(bitcast<u32>(a) ^ fx_hash(bitcast<u32>(b) ^ fx_hash(bitcast<u32>(c))));
    return f32(h >> 8u) / 16777216.0;
}
// Seconds of the timeline clock, from the exact whole seconds and fraction. It wraps once an
// hour so f32 keeps its precision; the picture jumps once at that point.
fn fx_clock() -> f32 {
    return f32(globals.time_int % 3600) + globals.time_frac;
}

// 4x4 Bayer matrix, threshold in (-0.5, 0.5).
fn bayer(c: vec2i) -> f32 {
    let x = u32(c.x) & 3u;
    let y = u32(c.y) & 3u;
    var m = array<u32, 16>(0u, 8u, 2u, 10u, 12u, 4u, 14u, 6u, 3u, 11u, 1u, 9u, 15u, 7u, 13u, 5u);
    return (f32(m[y * 4u + x]) + 0.5) / 16.0 - 0.5;
}

// The color of one low resolution pixel: nearest sample of its center, cut to a few levels.
fn cell_color(cell: vec2i, ps: f32) -> vec3f {
    let size = vec2i(globals.size);
    let p = clamp(vec2i((vec2f(cell) + 0.5) * ps), vec2i(0), size - 1);
    let c = textureLoad(src, p, 0).rgb;
    let levels = max(params.color_levels, 2.0) - 1.0;
    let d = bayer(cell) * params.dither;
    return clamp(floor(c * levels + 0.5 + d) / levels, vec3f(0.0), vec3f(1.0));
}

@compute @workgroup_size(8, 8)
fn main(@builtin(global_invocation_id) id: vec3u) {
    if (!gpufx_in_bounds(id)) { return; }
    let ps = max(params.pixel_size, 1.0);
    let t = fx_clock();
    let tick = i32(floor(t * 15.0));
    let px = vec2f(id.xy) + 0.5;
    let row = i32(floor(px.y / ps));
    // Affine wobble: each low resolution row slides a little, slowly and with a hashed twitch.
    let j = params.jitter;
    let off = j * (0.3 * sin(f32(row) * 0.37 + t * 2.3) + 0.5 * (fx_rand(row / 3, tick, 7) - 0.5)) * ps;
    // A small whole-frame shake, as when the vertices snap to the integer grid.
    let shake = j * vec2f(fx_rand(tick, 1, 11) - 0.5, fx_rand(tick, 2, 13) - 0.5) * ps * 0.6;
    let q = (px + vec2f(off, 0.0) + shake) / ps;
    let cell = vec2i(floor(q));
    var rgb = cell_color(cell, ps);
    if (params.soft > 0.0) {
        // CRT-ish softness: blend toward the next pixel along the row and darken row edges.
        let f = fract(q);
        let nx = cell_color(cell + vec2i(select(-1, 1, f.x >= 0.5), 0), ps);
        let w = smoothstep(0.0, 1.0, abs(f.x - 0.5)) * 0.5;
        rgb = mix(rgb, mix(rgb, nx, w), params.soft);
        rgb *= 1.0 - params.soft * 0.25 * pow(abs(f.y - 0.5) * 2.0, 3.0);
    }
    let c = textureLoad(src, vec2i(id.xy), 0);
    gpufx_write(id, vec4f(mix(c.rgb, rgb, params.amount), c.a));
}
