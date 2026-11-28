// Film negative: a scanned color (C-41) or black-and-white negative strip.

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
fn fx_luma(c: vec3f) -> f32 { return dot(c, vec3f(0.2126, 0.7152, 0.0722)); }

// Signed distance to a rounded box of half size `b` and corner radius `r`.
fn rbox(p: vec2f, b: vec2f, r: f32) -> f32 {
    let q = abs(p) - b + r;
    return length(max(q, vec2f(0.0))) + min(max(q.x, q.y), 0.0) - r;
}

@compute @workgroup_size(8, 8)
fn main(@builtin(global_invocation_id) id: vec3u) {
    if (!gpufx_in_bounds(id)) { return; }
    let size = globals.size;
    let gid = vec2i(id.xy);
    let px = vec2f(id.xy) + 0.5;
    let c = textureLoad(src, gid, 0);
    let strength = clamp(params.strength, 0.0, 1.0);
    let bw = params.mode == 1;
    // Base of the film: orange mask for color, a gray clear base for black and white.
    let base = select(params.mask.rgb, vec3f(0.78, 0.77, 0.74), bw);

    // Rebate: border bands top and bottom, the picture squeezed between them.
    let border_on = params.border != 0u;
    let band = select(0.0, clamp(params.border_size, 0.0, 0.3) * size.y, border_on);
    let gap = select(0.0, max(2.0, size.y * 0.006), border_on);
    var uv = gpufx_uv(id);
    let inner_h = size.y - 2.0 * (band + gap);
    var in_picture = true;
    if (border_on) {
        let y = px.y - band - gap;
        in_picture = y >= 0.0 && y <= inner_h;
        uv = vec2f(uv.x, clamp(y / inner_h, 0.0, 1.0));
    }
    var pic = textureSampleLevel(src, smp, uv, 0.0).rgb;

    // Density curve: a soft S on the positive before inverting, so the negative looks dense
    // and low in contrast like a real scan.
    // Dyes of a negative are muted: part of the color goes toward gray.
    var pos = select(mix(pic, vec3f(fx_luma(pic)), 0.3), vec3f(fx_luma(pic)), bw);
    pos = mix(pos, pos * pos * (3.0 - 2.0 * pos), 0.35);
    let neg_density = 1.0 - pos;
    // Dyes on top of the base: dark where the positive was bright.
    var neg = base * (0.12 + 0.88 * neg_density);
    // Grain: per-pixel, changes every film frame (24 per second).
    let tick = i32(floor((f32(globals.time_int % 3600) + globals.time_frac) * 24.0));
    let g = (fx_rand(gid.x, gid.y, tick) + fx_rand(gid.x / 2, gid.y / 2, tick + 7) - 1.0) * params.grain;
    neg = neg * (1.0 + g * 0.5) + g * 0.04;

    var out_rgb = neg;
    if (border_on && !in_picture) {
        // Unexposed film: plain base, darker; the thin frame gap is a touch lighter.
        let y = px.y;
        let in_band = y < band || y > size.y - band;
        out_rgb = base * select(0.82, 0.55, in_band) * (1.0 + g * 0.3);
        if (in_band) {
            // Sprocket holes (hole_speed holes per second): rounded rectangles that let the light through.
            let pitch = max(band * 1.1, 6.0);
            let t = f32(globals.time_int % 3600) + globals.time_frac;
            let shift = fract(t * params.hole_speed) * pitch;
            let hx = (px.x + shift) - (floor((px.x + shift) / pitch) + 0.5) * pitch;
            let cy = select(size.y - band * 0.5, band * 0.5, y < band);
            let d = rbox(vec2f(hx, y - cy), vec2f(pitch * 0.28, band * 0.3), band * 0.12);
            let hole = clamp(0.5 - d, 0.0, 1.0);
            out_rgb = mix(out_rgb, vec3f(0.97, 0.96, 0.93), hole);
        }
        gpufx_write(id, vec4f(mix(c.rgb, out_rgb, strength), c.a));
        return;
    }
    let orig = select(c.rgb, pic, border_on);
    gpufx_write(id, vec4f(mix(orig, out_rgb, strength), c.a));
}
