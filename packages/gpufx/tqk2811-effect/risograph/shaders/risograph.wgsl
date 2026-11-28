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

// Optical density of a color on the paper: multiplying colors adds densities.
fn density(c: vec3f) -> vec3f {
    return -log(clamp(c, vec3f(0.02), vec3f(1.0)));
}

// Solves the 3x3 system m * k = b by Cramer's rule.
fn solve3(m: mat3x3f, b: vec3f) -> vec3f {
    let det = determinant(m);
    if (abs(det) < 1e-6) { return vec3f(0.0); }
    let k0 = determinant(mat3x3f(b, m[1], m[2]));
    let k1 = determinant(mat3x3f(m[0], b, m[2]));
    let k2 = determinant(mat3x3f(m[0], m[1], b));
    return vec3f(k0, k1, k2) / det;
}

// Coverage (0..1) of one halftone screen at a pixel: the dot grid turned by `angle` degrees,
// shifted by `shift` pixels. Each cell takes its ink amount from the picture at its center.
fn screen(px: vec2f, angle: f32, shift: vec2f, size: f32, lod: f32, layer: i32, inks: mat3x3f, paper_d: vec3f, n: i32) -> f32 {
    let a = radians(angle);
    let rot = mat2x2f(cos(a), sin(a), -sin(a), cos(a));
    let q = px - shift;
    let p = transpose(rot) * q / size;
    let cell = floor(p) + 0.5;
    let center = rot * (cell * size) + shift;
    let cc = textureSampleLevel(src, smp, center / globals.size, lod).rgb;
    let k = separate(cc, inks, paper_d, n);
    let amount = clamp(k[layer], 0.0, 1.0);
    // A round dot whose area is the ink amount; dots merge into a solid past about 78%.
    let r = sqrt(amount / 3.14159265) * 1.08;
    let aa = 0.8 / size;
    return 1.0 - smoothstep(r - aa, r + aa, length(p - cell));
}

// Splits a color into ink amounts: least squares in density space, with a small damping term
// so a missing third ink (n = 2) gets nothing.
fn separate(c: vec3f, inks: mat3x3f, paper_d: vec3f, n: i32) -> vec3f {
    var m = inks;
    if (n < 3) { m[2] = vec3f(0.0); }
    let d = max(density(c) - paper_d, vec3f(0.0));
    let mt = transpose(m);
    let ata = mt * m + mat3x3f(vec3f(0.02, 0.0, 0.0), vec3f(0.0, 0.02, 0.0), vec3f(0.0, 0.0, 0.02));
    return solve3(ata, mt * d);
}

@compute @workgroup_size(8, 8)
fn main(@builtin(global_invocation_id) id: vec3u) {
    if (!gpufx_in_bounds(id)) { return; }
    let size = max(params.dot_size, 2.0);
    let n = clamp(params.layers, 2, 3);
    let inks = mat3x3f(density(params.ink1.rgb), density(params.ink2.rgb), density(params.ink3.rgb));
    let paper_d = density(params.paper.rgb);
    let px = vec2f(id.xy) + 0.5;
    let lod = clamp(log2(size) - 0.5, 0.0, f32(textureNumLevels(src) - 1u));
    let mis = params.misregistration;
    // Every drum lands a little off: fixed directions, so the offset is steady from frame to frame.
    let s0 = vec2f(0.0, 0.0);
    let s1 = vec2f(0.8, -0.6) * mis;
    let s2 = vec2f(-0.7, 0.7) * mis;
    let gid = vec2i(id.xy);
    var out = params.paper.rgb;
    let g = params.grain;
    for (var i = 0; i < n; i++) {
        var angle = 15.0;
        var shift = s0;
        if (i == 1) { angle = 75.0; shift = s1; }
        if (i == 2) { angle = 45.0; shift = s2; }
        var cov = screen(px, angle, shift, size, lod, i, inks, paper_d, n);
        // Uneven ink: the drum leaves small gaps and darker specks.
        let speck = fx_rand(gid.x / 2, gid.y / 2, 17 + i);
        cov *= 1.0 - g * 0.6 * smoothstep(0.55, 1.0, speck);
        let ink = inks[i];
        out *= exp(-ink * cov);
    }
    // Paper fibre grain.
    let fib = fx_rand(gid.x, gid.y, 3) * 0.6 + fx_rand(gid.x / 3, gid.y, 5) * 0.4;
    out *= 1.0 - g * 0.18 * fib;
    let c = textureLoad(src, gid, 0);
    gpufx_write(id, vec4f(mix(c.rgb, clamp(out, vec3f(0.0), vec3f(1.0)), params.amount), c.a));
}
