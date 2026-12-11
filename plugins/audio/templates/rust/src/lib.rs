//! gpufx audio filter plugin, ABI v1: a gain with one parameter.
//! Samples are f32, interleaved (L, R, L, R...) for `channels` channels.
#![no_std]

use core::ptr::addr_of_mut;

#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    core::arch::wasm32::unreachable()
}

// Parameter description written by gpufx_param_info (44 bytes):
//   0..32  id, ASCII, NUL padded
//   32     f32 min
//   36     f32 max
//   40     f32 default
#[repr(C)]
pub struct ParamInfo {
    id: [u8; 32],
    min: f32,
    max: f32,
    default: f32,
}

const PARAMS: [(&str, f32, f32, f32); 1] = [("gain_db", -48.0, 24.0, 0.0)];

// A bump allocator over a static arena: enough for the editor's buffers, never freed.
const ARENA_SIZE: usize = 4 << 20;
static mut ARENA: [u8; ARENA_SIZE] = [0; ARENA_SIZE];
static mut ARENA_USED: usize = 0;

static mut CHANNELS: usize = 2;
static mut GAIN: f32 = 1.0;

#[no_mangle]
pub extern "C" fn gpufx_abi_version() -> i32 {
    1
}

#[no_mangle]
pub extern "C" fn gpufx_param_count() -> i32 {
    PARAMS.len() as i32
}

#[no_mangle]
pub unsafe extern "C" fn gpufx_param_info(index: i32, out: *mut ParamInfo) -> i32 {
    let Some(&(id, min, max, default)) = PARAMS.get(index as usize) else { return 1 };
    let mut info = ParamInfo { id: [0; 32], min, max, default };
    info.id[..id.len()].copy_from_slice(id.as_bytes());
    out.write_unaligned(info);
    0
}

#[no_mangle]
pub unsafe extern "C" fn gpufx_alloc(bytes: i32) -> *mut u8 {
    let used = (ARENA_USED + 15) & !15;
    let Some(end) = used.checked_add(bytes as usize) else { return core::ptr::null_mut() };
    if bytes < 0 || end > ARENA_SIZE {
        return core::ptr::null_mut();
    }
    ARENA_USED = end;
    addr_of_mut!(ARENA).cast::<u8>().add(used)
}

/// 10^(db/20) without libm: e^x by squaring a short series.
fn db_to_gain(db: f32) -> f32 {
    let x = db * (core::f32::consts::LN_10 / 20.0) / 64.0;
    let mut e = 1.0 + x * (1.0 + x * (0.5 + x * (1.0 / 6.0 + x / 24.0)));
    for _ in 0..6 {
        e *= e;
    }
    e
}

#[no_mangle]
pub unsafe extern "C" fn gpufx_init(sample_rate: i32, channels: i32, max_frames: i32, params: *const f32) -> i32 {
    if sample_rate <= 0 || channels <= 0 || max_frames <= 0 {
        return 1;
    }
    CHANNELS = channels as usize;
    GAIN = db_to_gain(params.read_unaligned());
    0
}

#[no_mangle]
pub extern "C" fn gpufx_reset() {
    // A gain keeps no state.
}

#[no_mangle]
pub unsafe extern "C" fn gpufx_process(input: *const f32, output: *mut f32, frames: i32, _clip_frame: i64) -> i32 {
    let count = frames as usize * CHANNELS;
    let input = core::slice::from_raw_parts(input, count);
    let output = core::slice::from_raw_parts_mut(output, count);
    for (o, i) in output.iter_mut().zip(input) {
        *o = *i * GAIN;
    }
    0
}
