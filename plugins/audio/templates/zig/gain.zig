//! gpufx audio filter plugin, ABI v1: a gain with one parameter.
//! Samples are f32, interleaved (L, R, L, R...) for `channels` channels.
//! Build: zig build-exe gain.zig -target wasm32-freestanding -fno-entry -rdynamic -fstrip -O ReleaseFast

/// Parameter description written by gpufx_param_info (44 bytes).
const ParamInfo = extern struct {
    id: [32]u8, // ASCII, NUL padded
    min: f32,
    max: f32,
    default: f32,
};

const Param = struct { id: []const u8, min: f32, max: f32, default: f32 };
const params = [_]Param{
    .{ .id = "gain_db", .min = -48.0, .max = 24.0, .default = 0.0 },
};

// A bump allocator over a static arena: enough for the editor's buffers, never freed.
const arena_size = 4 << 20;
var arena: [arena_size]u8 align(16) = undefined;
var arena_used: usize = 0;

var channels: usize = 2;
var gain: f32 = 1.0;

export fn gpufx_abi_version() i32 {
    return 1;
}

export fn gpufx_param_count() i32 {
    return params.len;
}

export fn gpufx_param_info(index: i32, out: *align(1) ParamInfo) i32 {
    if (index < 0 or index >= params.len) return 1;
    const p = params[@intCast(index)];
    var info = ParamInfo{ .id = @splat(0), .min = p.min, .max = p.max, .default = p.default };
    @memcpy(info.id[0..p.id.len], p.id);
    out.* = info;
    return 0;
}

export fn gpufx_alloc(bytes: i32) ?[*]u8 {
    const used = (arena_used + 15) & ~@as(usize, 15);
    if (bytes < 0 or @as(usize, @intCast(bytes)) > arena_size - used) return null;
    arena_used = used + @as(usize, @intCast(bytes));
    return arena[used..].ptr;
}

export fn gpufx_init(sample_rate: i32, channel_count: i32, max_frames: i32, values: [*]const f32) i32 {
    if (sample_rate <= 0 or channel_count <= 0 or max_frames <= 0) return 1;
    channels = @intCast(channel_count);
    gain = @exp(values[0] * (@log(10.0) / 20.0));
    return 0;
}

export fn gpufx_reset() void {
    // A gain keeps no state.
}

export fn gpufx_process(input: [*]const f32, output: [*]f32, frames: i32, clip_frame: i64) i32 {
    _ = clip_frame;
    const count = @as(usize, @intCast(frames)) * channels;
    for (0..count) |i| output[i] = input[i] * gain;
    return 0;
}
