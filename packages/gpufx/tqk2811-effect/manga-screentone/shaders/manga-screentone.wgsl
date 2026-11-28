fn fx_luma(c: vec3f) -> f32 { return dot(c, vec3f(0.2126, 0.7152, 0.0722)); }

fn lum_at(p: vec2f, lod: f32) -> f32 {
    return fx_luma(textureSampleLevel(src, smp, p / globals.size, lod).rgb);
}

@compute @workgroup_size(8, 8)
fn main(@builtin(global_invocation_id) id: vec3u) {
    if (!gpufx_in_bounds(id)) { return; }
    let size = max(params.dot_size, 2.0);
    let px = vec2f(id.xy) + 0.5;
    let maxlod = f32(textureNumLevels(src) - 1u);

    // Ink outlines: Sobel on a slightly blurred picture, so fine texture does not turn into lines.
    let e = max(1.0, globals.size.y / 720.0);
    let el = clamp(log2(e), 0.0, maxlod);
    let tl = lum_at(px + vec2f(-e, -e), el);
    let tc = lum_at(px + vec2f(0.0, -e), el);
    let tr = lum_at(px + vec2f(e, -e), el);
    let ml = lum_at(px + vec2f(-e, 0.0), el);
    let mr = lum_at(px + vec2f(e, 0.0), el);
    let bl = lum_at(px + vec2f(-e, e), el);
    let bc = lum_at(px + vec2f(0.0, e), el);
    let br = lum_at(px + vec2f(e, e), el);
    let gx = (tr + 2.0 * mr + br) - (tl + 2.0 * ml + bl);
    let gy = (bl + 2.0 * bc + br) - (tl + 2.0 * tc + tr);
    let grad = length(vec2f(gx, gy));
    let line = smoothstep(0.25, 0.55, grad * params.line_strength) * step(0.001, params.line_strength);

    // Tone of the cell under a 45 degree screen.
    let a = radians(45.0);
    let rot = mat2x2f(cos(a), sin(a), -sin(a), cos(a));
    let p = transpose(rot) * px / size;
    let cell = floor(p) + 0.5;
    let center = rot * (cell * size);
    let lod = clamp(log2(size) - 0.5, 0.0, maxlod);
    let cc = textureSampleLevel(src, smp, center / globals.size, lod).rgb;
    let l = fx_luma(cc);
    let lp = fx_luma(textureSampleLevel(src, smp, px / globals.size, el).rgb);

    let black = params.threshold;
    let white = min(black + 0.45, 0.97);
    // Midtones: dot size grows from nothing at `white` to touching dots at `black`.
    let tone = clamp((white - l) / max(white - black, 0.01), 0.0, 1.0);
    let r = sqrt(tone) * 0.62;
    let aa = 0.9 / size;
    var ink = 1.0 - smoothstep(r - aa, r + aa, length(p - cell));
    // Shadows: solid black, judged on the pixel itself so the border follows the picture.
    let solid = 1.0 - smoothstep(black - 0.03, black + 0.03, lp);
    ink = max(ink, solid);
    ink = max(ink, line);

    var paper = vec3f(1.0, 1.0, 0.985);
    var out = mix(paper, vec3f(0.04), ink);

    if (params.accent != 0u) {
        let c0 = textureSampleLevel(src, smp, px / globals.size, el).rgb;
        let red = c0.r - max(c0.g, c0.b);
        let k = smoothstep(0.18, 0.32, red) * (1.0 - line);
        out = mix(out, params.accent_color.rgb * mix(1.0, 0.75, ink), k);
    }

    let c = textureLoad(src, vec2i(id.xy), 0);
    gpufx_write(id, vec4f(mix(c.rgb, out, params.amount), c.a));
}
