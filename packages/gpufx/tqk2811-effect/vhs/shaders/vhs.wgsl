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
fn fx_luma(c: vec3f) -> f32 { return dot(c, vec3f(0.2126, 0.7152, 0.0722)); }

fn tape(x: f32, y: f32, dx: f32) -> vec3f {
    // A little horizontal smear: the bandwidth of the tape is low.
    let a = textureSampleLevel(src, smp, vec2f(x - dx, y), 0.0).rgb;
    let b = textureSampleLevel(src, smp, vec2f(x, y), 0.0).rgb;
    let c = textureSampleLevel(src, smp, vec2f(x + dx, y), 0.0).rgb;
    let base = (a + 2.0 * b + c) * 0.25;
    if (params.smear <= 0.0) { return base; }
    // A longer 5-tap smear along the line; it trails a bit to the right, as the tape does.
    let w = dx * (1.5 + 4.0 * params.smear);
    let d = textureSampleLevel(src, smp, vec2f(x - 2.0 * w, y), 0.0).rgb;
    let e = textureSampleLevel(src, smp, vec2f(x - w, y), 0.0).rgb;
    let f = textureSampleLevel(src, smp, vec2f(x + w, y), 0.0).rgb;
    let g = textureSampleLevel(src, smp, vec2f(x + 2.0 * w, y), 0.0).rgb;
    let wide = (3.0 * d + 3.0 * e + 3.0 * b + 2.0 * f + g) / 12.0;
    return mix(base, wide, params.smear);
}

@compute @workgroup_size(8, 8)
fn main(@builtin(global_invocation_id) id: vec3u) {
    if (!gpufx_in_bounds(id)) { return; }
    let t = fx_clock();
    let uv = gpufx_uv(id);
    let row = uv.y;
    let line = i32(floor(row * 240.0));
    let tick = i32(floor(t * 30.0));
    var x = uv.x + (sin(row * 90.0 + t * 13.0) * 0.5 + sin(row * 17.0 - t * 7.0)) * 0.0012 * params.wobble;
    let band_y = fract(t * 0.11);
    let d = min(abs(row - band_y), 1.0 - abs(row - band_y));
    let band = exp(-d * d * 900.0) * params.tracking;
    x += band * 0.03 * (fx_rand(line, tick, 1) - 0.5);

    // Tracking error burst: every `glitch_interval` seconds, for `glitch_duration`, the frame
    // tears into 12-20 bands shifted sideways by hashed offsets that change every frame.
    var burst = 0.0;
    var tear = 0.0;
    if (params.glitch_interval > 0.0 && params.glitch_duration > 0.0) {
        let iv = max(params.glitch_interval, 0.1);
        let cycle = floor(t / iv);
        let phase = t - cycle * iv;
        let dur = min(params.glitch_duration, iv);
        if (phase < dur) {
            let ci = i32(cycle);
            burst = sin(3.14159265 * phase / dur) * params.glitch_strength;
            let count = 12.0 + floor(fx_rand(ci, 5, 91) * 9.0);
            let bi = i32(floor((row + 0.03 * fx_rand(ci, tick, 92)) * count));
            let r = fx_rand(bi, tick, ci + 93);
            if (r > 0.3) {
                tear = (fx_rand(bi, tick, ci + 94) - 0.5) * 2.0;
                x += tear * 0.12 * burst;
            }
        }
    }

    // Head switching noise: the bottom ~2% of the frame is torn sideways and flickers.
    let hs_top = 0.98;
    let hs = step(hs_top, row) * params.head_switch;
    if (hs > 0.0) {
        let k = (row - hs_top) / (1.0 - hs_top);
        x += (0.02 + 0.05 * k) * (0.6 + 0.8 * fx_rand(line, tick, 41)) * hs;
    }

    let px = 1.5 / globals.size.x;
    let ch = params.chroma * (1.0 + 6.0 * abs(tear) * burst);
    var rgb = vec3f(tape(x + ch, row, px).r, tape(x, row, px).g, tape(x - ch, row, px).b);
    let l = fx_luma(rgb);
    rgb = mix(vec3f(l), rgb, params.saturation);
    let gid = vec2i(id.xy);
    rgb += (fx_rand(gid.x, gid.y, tick) - 0.5) * 2.0 * params.noise;
    rgb = mix(rgb, vec3f(fx_rand(gid.x / 3, line, tick)), band * 0.45);
    if (tear != 0.0) {
        // Torn bands pick up a color cast and some extra snow.
        let tint = select(vec3f(1.15, 0.9, 1.1), vec3f(0.9, 1.1, 1.15), tear > 0.0);
        rgb = mix(rgb, rgb * tint + (fx_rand(gid.x / 2, line, tick + 7) - 0.5) * 0.25, burst);
    }
    if (hs > 0.0) {
        // A bright torn line wanders inside the strip, and the strip itself is snowy.
        let wl = 0.982 + 0.016 * fx_rand(tick, 3, 42);
        let lit = exp(-pow((row - wl) * globals.size.y * 0.5, 2.0)) * step(0.35, fx_rand(gid.x / 8, tick, 43));
        rgb = mix(rgb, vec3f(fx_rand(gid.x / 2, line, tick + 44)) * 0.7 + 0.15, 0.5 * hs);
        rgb = mix(rgb, vec3f(1.0), lit * hs);
    }
    if ((id.y & 1u) == 1u) { rgb *= 1.0 - 0.25 * params.scanlines; }
    // Vignette.
    let v = (uv - 0.5) * vec2f(1.0, 0.85);
    rgb *= 1.0 - params.vignette * smoothstep(0.2, 0.75, length(v) * 1.1);
    let c = textureLoad(src, gid, 0);
    gpufx_write(id, vec4f(rgb, c.a));
}
