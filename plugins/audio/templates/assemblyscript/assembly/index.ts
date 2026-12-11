// gpufx audio filter plugin, ABI v1: a gain with one parameter.
// Samples are f32, interleaved (L, R, L, R...) for `channels` channels.

// Parameter description written by gpufx_param_info (44 bytes):
//   0..32  id, ASCII, NUL padded
//   32     f32 min
//   36     f32 max
//   40     f32 default
const PARAM_INFO_SIZE = 44;
const PARAM_ID_SIZE = 32;

let channels: i32 = 2;
let gain: f32 = 1.0;

function writeId(out: usize, id: string): void {
  for (let i = 0; i < PARAM_ID_SIZE; i++) {
    store<u8>(out + i, i < id.length ? <u8>id.charCodeAt(i) : 0);
  }
}

export function gpufx_abi_version(): i32 {
  return 1;
}

export function gpufx_param_count(): i32 {
  return 1;
}

export function gpufx_param_info(index: i32, out: usize): i32 {
  if (index != 0) return 1;
  writeId(out, "gain_db");
  store<f32>(out + PARAM_ID_SIZE, -48.0);
  store<f32>(out + PARAM_ID_SIZE + 4, 24.0);
  store<f32>(out + PARAM_ID_SIZE + 8, 0.0);
  return 0;
}

export function gpufx_alloc(bytes: i32): usize {
  return heap.alloc(<usize>bytes);
}

export function gpufx_init(sampleRate: i32, channelCount: i32, maxFrames: i32, params: usize): i32 {
  if (sampleRate <= 0 || channelCount <= 0 || maxFrames <= 0) return 1;
  channels = channelCount;
  const db = load<f32>(params);
  gain = <f32>Math.pow(10.0, <f64>db / 20.0);
  return 0;
}

export function gpufx_reset(): void {
  // A gain keeps no state.
}

export function gpufx_process(input: usize, output: usize, frames: i32, clipFrame: i64): i32 {
  const count = frames * channels;
  for (let i = 0; i < count; i++) {
    const offset = <usize>i << 2;
    store<f32>(output + offset, load<f32>(input + offset) * gain);
  }
  return 0;
}
