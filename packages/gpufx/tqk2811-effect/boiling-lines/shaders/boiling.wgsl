// Boiling lines: ink outlines over flat colors, redrawn a few times per second.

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

// Smooth value noise in [-1, 1]; `seed` picks an independent field.
fn noise(p: vec2f, seed: i32) -> f32 {
    let i = vec2i(floor(p));
    let f = fract(p);
    let s = f * f * (3.0 - 2.0 * f);
    let a = fx_rand(i.x, i.y, seed);
    let b = fx_rand(i.x + 1, i.y, seed);
    let c = fx_rand(i.x, i.y + 1, seed);
    let d = fx_rand(i.x + 1, i.y + 1, seed);
    return mix(mix(a, b, s.x), mix(c, d, s.x), s.y) * 2.0 - 1.0;
}

fn luma_at(uv: vec2f) -> f32 {
    return fx_luma(textureSampleLevel(src, smp, uv, 0.6).rgb);
}

@compute @workgroup_size(8, 8)
fn main(@builtin(global_invocation_id) id: vec3u) {
    if (!gpufx_in_bounds(id)) { return; }
    let size = globals.size;
    let uv = gpufx_uv(id);
    // The drawing changes in steps: one new "frame" every 1 / rate seconds. The step counts
    // from the exact time, so seeking gives the same drawing.
    let rate = max(params.rate, 0.1);
    let step = i32(floor((f32(globals.time_int % 3600) + globals.time_frac) * rate))
        + (globals.time_int / 3600) * 7919;
    // Wobble field in pixels, about 40 px features, plus a finer layer.
    let p = uv * size / 40.0;
    let off = vec2f(
        noise(p, step * 4) + 0.5 * noise(p * 2.3, step * 4 + 1),
        noise(p, step * 4 + 2) + 0.5 * noise(p * 2.3, step * 4 + 3)) * params.wobble;
    let px = 1.0 / size;
    let line_uv = uv + off * px;
    let fill_uv = uv + off * 0.35 * px;

    // Sobel on luma at the wobbled position.
    let d = px * 1.25;
    let tl = luma_at(line_uv + vec2f(-d.x, -d.y));
    let tc = luma_at(line_uv + vec2f(0.0, -d.y));
    let tr = luma_at(line_uv + vec2f(d.x, -d.y));
    let ml = luma_at(line_uv + vec2f(-d.x, 0.0));
    let mr = luma_at(line_uv + vec2f(d.x, 0.0));
    let bl = luma_at(line_uv + vec2f(-d.x, d.y));
    let bc = luma_at(line_uv + vec2f(0.0, d.y));
    let br = luma_at(line_uv + vec2f(d.x, d.y));
    let gx = (tr + 2.0 * mr + br) - (tl + 2.0 * ml + bl);
    let gy = (bl + 2.0 * bc + br) - (tl + 2.0 * tc + tr);
    let edge = length(vec2f(gx, gy));
    // Line pressure varies per stroke and per redraw.
    let pressure = 0.75 + 0.25 * noise(uv * size / 18.0, step * 4 + 5);
    let ink = clamp(smoothstep(0.12, 0.45, edge) * params.line * pressure, 0.0, 1.0);

    // Flat colors: a softened sample quantized to a few levels.
    let flat_amt = clamp(params.flatten, 0.0, 1.0);
    var rgb = textureSampleLevel(src, smp, fill_uv, 1.5 * flat_amt).rgb;
    let levels = mix(24.0, 4.0, flat_amt);
    let q = floor(rgb * levels + 0.5) / levels;
    rgb = mix(rgb, q, flat_amt);
    // Paper: tint and a grain that changes with each redraw.
    let tint = clamp(params.tint, 0.0, 1.0);
    rgb = mix(rgb, rgb * params.paper.rgb + params.paper.rgb * 0.08, tint);
    let gid = vec2i(id.xy);
    rgb *= 1.0 - tint * 0.06 * fx_rand(gid.x / 2, gid.y / 2, step);
    rgb = mix(rgb, vec3f(0.07, 0.06, 0.06), ink);
    let a = textureLoad(src, gid, 0).a;
    gpufx_write(id, vec4f(rgb, a));
}
