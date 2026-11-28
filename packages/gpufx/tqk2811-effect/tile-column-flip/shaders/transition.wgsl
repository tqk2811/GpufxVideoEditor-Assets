// Tile column flip: columns of tiles turn over in 3D one after another, showing the second clip
// on their back.

fn ease_in_out(t: f32) -> f32 {
    return t * t * (3.0 - 2.0 * t);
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
    let cols = max(floor(params.columns), 1.0);
    let rows = max(floor(params.rows), 1.0);
    let cell = uv * vec2f(cols, rows);
    let ci = min(floor(cell), vec2f(cols - 1.0, rows - 1.0));
    let local = (cell - ci) * 2.0 - 1.0; // -1..1 inside the tile

    // Order of the column in the sweep, 0..1.
    let cx = select(ci.x / (cols - 1.0), 0.0, cols <= 1.0);
    var order = cx;
    if (params.direction == 1) {
        order = 1.0 - cx;
    } else if (params.direction == 2) {
        order = abs(cx - 0.5) * 2.0;
    } else if (params.direction == 3) {
        order = 1.0 - abs(cx - 0.5) * 2.0;
    }
    // Lower rows trail a little behind.
    let ry = select(ci.y / (rows - 1.0), 0.0, rows <= 1.0);
    order = (order + ry * 0.25) / 1.25;
    let stagger = clamp(params.stagger, 0.0, 0.95);
    let lp = ease_in_out(clamp((p - order * stagger) / (1.0 - stagger), 0.0, 1.0));
    let theta = lp * 3.14159265;
    let c = cos(theta);
    let s = sin(theta);

    // A tile point (u, v) turns about the tile's vertical axis; perspective k makes its near
    // edge taller; the near edge keeps the tile height so it never leaves its cell.
    // Screen: x = u c / (1 + u s k), y = v (1 - s k) / (1 + u s k). Solve for u, v.
    let k = 0.35 * clamp(params.perspective, 0.0, 2.0);
    let den = c - local.x * s * k;
    var color = params.background;
    if (abs(den) > 1e-4) {
        let u = local.x / den;
        let w = 1.0 + u * s * k;
        let v = local.y * w / (1.0 - s * k);
        if (abs(u) <= 1.0 && abs(v) <= 1.0 && w > 0.0) {
            let tile0 = ci / vec2f(cols, rows);
            let tsize = 1.0 / vec2f(cols, rows);
            if (c >= 0.0) {
                let suv = tile0 + (vec2f(u, v) * 0.5 + 0.5) * tsize;
                color = textureSampleLevel(first, smp, suv, 0.0);
            } else {
                // The back face is seen mirrored; flip it so the second clip reads correctly.
                let suv = tile0 + (vec2f(-u, v) * 0.5 + 0.5) * tsize;
                color = textureSampleLevel(second, smp, suv, 0.0);
            }
            // Shading: darker while edge-on, a little darker on the far side.
            let shade = 1.0 - params.shading * (0.55 * s + 0.25 * s * (u * sign(c) * 0.5 + 0.5));
            color = vec4f(color.rgb * shade, color.a);
        }
    }
    gpufx_write(id, color);
}
