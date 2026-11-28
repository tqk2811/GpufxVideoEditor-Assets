// Melt swirl: the first clip melts and swirls into the center while the second clip unswirls
// out of it.

fn fx_luma(c: vec3f) -> f32 { return dot(c, vec3f(0.2126, 0.7152, 0.0722)); }

fn hue_rotate(c: vec3f, a: f32) -> vec3f {
    let k = vec3f(0.57735);
    let ca = cos(a);
    return c * ca + cross(k, c) * sin(a) + k * dot(k, c) * (1.0 - ca);
}

fn mirror(uv: vec2f) -> vec2f {
    return 1.0 - abs(1.0 - fract(uv * 0.5) * 2.0);
}

// Sample coordinates of a clip distorted by `a` (0 = untouched, 1 = fully swirled in).
// `dir` turns the swirl one way or the other.
fn distort(uv: vec2f, a: f32, dir: f32, aspect: f32) -> vec2f {
    var q = (uv - 0.5) * vec2f(aspect, 1.0);
    let w = params.warp * 0.12 * a;
    q += w * vec2f(sin(q.y * 7.0 + a * 9.0), sin(q.x * 6.0 - a * 7.0));
    let r = length(q);
    let twist = dir * params.swirl * a * a * (1.0 - smoothstep(0.0, 1.0, r) * 0.6);
    let cs = cos(twist);
    let sn = sin(twist);
    q = vec2f(q.x * cs - q.y * sn, q.x * sn + q.y * cs);
    // Drawing into the center: sample farther out, so the picture shrinks toward it.
    q *= 1.0 + a * a * 3.0;
    return mirror(q / vec2f(aspect, 1.0) + 0.5);
}

@compute @workgroup_size(8, 8)
fn main(@builtin(global_invocation_id) id: vec3u) {
    if (!gpufx_in_bounds(id)) { return; }
    let p = clamp(params.progress, 0.0, 1.0);
    if (p <= 0.0) {
        gpufx_write(id, textureLoad(first, vec2i(id.xy), 0));
        return;
    }
    if (p >= 1.0) {
        gpufx_write(id, textureLoad(second, vec2i(id.xy), 0));
        return;
    }
    let uv = gpufx_uv(id);
    let aspect = globals.size.x / globals.size.y * globals.pixel_aspect;
    let e = p * p * (3.0 - 2.0 * p);
    let a1 = e;
    let a2 = 1.0 - e;
    var c1 = textureSampleLevel(first, smp, distort(uv, a1, 1.0, aspect), 0.0);
    var c2 = textureSampleLevel(second, smp, distort(uv, a2, -1.0, aspect), 0.0);
    let hs = params.hue_shift * 6.2831853;
    c1 = vec4f(hue_rotate(c1.rgb, hs * a1), c1.a);
    c2 = vec4f(hue_rotate(c2.rgb, -hs * a2), c2.a);
    // A little extra saturation at the height of the melt.
    let boost = 1.0 + 0.6 * sin(p * 3.14159265) * min(params.hue_shift * 4.0, 1.0);
    let m = smoothstep(0.35, 0.65, p);
    var rgb = mix(c1.rgb, c2.rgb, m);
    rgb = mix(vec3f(fx_luma(rgb)), rgb, boost);
    gpufx_write(id, vec4f(rgb, mix(c1.a, c2.a, m)));
}
