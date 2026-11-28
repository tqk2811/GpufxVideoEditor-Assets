// Psychedelic melt: wavy warp, a swirl toward the center and cycling hues.

// Seconds of the timeline clock, from the exact whole seconds and fraction. It wraps once an
// hour so f32 keeps its precision; the picture jumps once at that point.
fn fx_clock() -> f32 {
    return f32(globals.time_int % 3600) + globals.time_frac;
}
fn fx_luma(c: vec3f) -> f32 { return dot(c, vec3f(0.2126, 0.7152, 0.0722)); }

// Rotates the hue by `a` radians around the gray axis (keeps luma close).
fn hue_rotate(c: vec3f, a: f32) -> vec3f {
    let k = vec3f(0.57735);
    let ca = cos(a);
    return c * ca + cross(k, c) * sin(a) + k * dot(k, c) * (1.0 - ca);
}

// Mirrored repeat keeps warped coordinates inside the picture without a seam.
fn mirror(uv: vec2f) -> vec2f {
    return 1.0 - abs(1.0 - fract(uv * 0.5) * 2.0);
}

@compute @workgroup_size(8, 8)
fn main(@builtin(global_invocation_id) id: vec3u) {
    if (!gpufx_in_bounds(id)) { return; }
    let t = fx_clock() * params.speed;
    let uv = gpufx_uv(id);
    let aspect = globals.size.x / globals.size.y * globals.pixel_aspect;
    var q = (uv - 0.5) * vec2f(aspect, 1.0);

    // Layered sines that feed into each other: the flowing, melting warp.
    let w = params.warp * 0.08;
    q += w * vec2f(
        sin(q.y * 6.0 + t * 1.3 + sin(q.x * 3.1 - t * 0.7)),
        sin(q.x * 5.2 - t * 1.1 + sin(q.y * 4.3 + t * 0.9)));
    q += w * 0.5 * vec2f(sin(q.y * 13.0 - t * 2.1), sin(q.x * 11.0 + t * 1.7));

    // Swirl: strongest at the center, breathing slowly.
    let r = length(q);
    let twist = params.swirl * (1.0 - smoothstep(0.0, 0.8, r)) * (0.75 + 0.25 * sin(t * 0.6));
    let cs = cos(twist);
    let sn = sin(twist);
    q = vec2f(q.x * cs - q.y * sn, q.x * sn + q.y * cs);

    let suv = mirror(q / vec2f(aspect, 1.0) + 0.5);
    let c = textureSampleLevel(src, smp, suv, 0.0);
    // Hue cycles with time and bands outward from the center.
    let hue = 6.2831853 * (fx_clock() * params.hue_speed) + r * 4.0 * params.warp;
    var rgb = hue_rotate(c.rgb, hue);
    let l = fx_luma(rgb);
    rgb = mix(vec3f(l), rgb, params.saturation);
    gpufx_write(id, vec4f(rgb, c.a));
}
