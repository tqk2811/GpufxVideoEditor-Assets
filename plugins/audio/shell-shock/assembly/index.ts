// gpufx audio filter plugin, ABI v1: shell shock.
//
// The film cliche after a blast: a thin high whine in the ears (heard even over silence), the
// surroundings sunk under a very low cut-off with a dull echo, slightly lower and slower, then,
// after `hold_s`, a recovery over `recover_s`: the whine fades, the cut-off opens and the mix
// goes back to the dry sound. `recover_s` = 0 never recovers.
//
// Everything that changes over time is computed from `clip_frame`, so the output does not depend
// on how the editor splits the blocks. Samples are f32, interleaved, `channels` channels.

const PARAM_INFO_SIZE = 44;
const PARAM_ID_SIZE = 32;

// Parameter table, in gpufx_param_info order: id, min, max, default.
const P_RING_HZ = 0;
const P_RING_DB = 1;
const P_ATTACK_S = 2;
const P_HOLD_S = 3;
const P_RECOVER_S = 4;
const P_DEPTH = 5;
const P_CUTOFF_HZ = 6;
const P_DUCK_DB = 7;
const P_ECHO = 8;
const P_SLOW = 9;
const PARAM_COUNT = 10;
const PARAM_IDS: StaticArray<string> = ["ring_hz", "ring_db", "attack_s", "hold_s", "recover_s", "depth", "cutoff_hz", "duck_db", "echo", "slow"];
const PARAM_MIN: StaticArray<f32> = [3000, -96, 0.001, 0, 0, 0, 100, -30, 0, 0];
const PARAM_MAX: StaticArray<f32> = [6000, -6, 3, 10, 30, 1, 3000, 0, 1, 0.1];
const PARAM_DEFAULT: StaticArray<f32> = [4500, -18, 0.03, 1.5, 6, 1, 300, -9, 0.35, 0.03];

const RING_OFF_DB: f64 = -90; // ring_db at or below this: no whine
const OPEN_HZ: f64 = 18000; // cut-off once fully recovered
const COEFF_STEP = 32; // filter coefficients change every 32 frames of the clip
const MAX_CHANNELS = 8;
const ECHO_L_S: f64 = 0.113;
const ECHO_R_S: f64 = 0.157;
const ECHO_FEEDBACK: f64 = 0.45;
const SLOW_BUFFER_S: f64 = 1.5;
const TAIL_S: f32 = 2.5;

// Settings
let sampleRate: f64 = 48000;
let channels: i32 = 2;
let ringHz: f64 = 4500;
let ringGain: f64 = 0;
let attackS: f64 = 0.03;
let holdS: f64 = 1.5;
let recoverS: f64 = 6;
let depth: f64 = 1;
let cutoffHz: f64 = 300;
let duckGain: f64 = 0.35;
let echo: f64 = 0.35;
let slow: f64 = 0.03;

// Buffers: per channel, `slowLength` samples of delay line for the slow-down and `echoLength`
// for the echo. Channel c of buffer b sits at b + c * length * 4.
let slowBuffer: usize = 0;
let slowLength: i32 = 0;
let echoBuffer: usize = 0;
let echoLength: i32 = 0;
let echoDelay: StaticArray<i32> = new StaticArray<i32>(MAX_CHANNELS);

// State, cleared by gpufx_reset
let written: i64 = 0; // frames written into the delay lines since the reset
const z = new StaticArray<f64>(MAX_CHANNELS * 8); // two biquads (x1, x2, y1, y2) per channel
const echoLow = new StaticArray<f64>(MAX_CHANNELS); // one-pole low-pass in the echo feedback

// Coefficients of the current 32-frame step
let b0: f64 = 1, b1: f64 = 0, b2: f64 = 0, a1: f64 = 0, a2: f64 = 0;
let mix: f64 = 0; // 0 = dry, 1 = fully muffled
let ringLevel: f64 = 0;
let delayFrames: f64 = 0;

function dbToGain(db: f64): f64 {
  return Math.pow(10.0, db / 20.0);
}

function smooth(x: f64): f64 {
  const t = x < 0 ? 0 : x > 1 ? 1 : x;
  return t * t * (3 - 2 * t);
}

/** How deep in the shock the clip is at `seconds`: 1 until the end of the hold, then back to 0. */
function deepness(seconds: f64): f64 {
  const end = attackS + holdS;
  if (seconds <= end || recoverS <= 0) return 1;
  return 1 - smooth((seconds - end) / recoverS);
}

/** The whine level (0..1): attack, hold, then a decay a little faster than the recovery. */
function ringEnvelope(seconds: f64): f64 {
  if (seconds < attackS) return smooth(seconds / attackS);
  const end = attackS + holdS;
  if (seconds <= end || recoverS <= 0) return 1;
  const x = (seconds - end) / (recoverS * 0.8);
  if (x >= 1) return 0;
  return (1 - x) * (1 - x);
}

/** Settings of the step that starts at `frame`. */
function update(frame: i64): void {
  const seconds = <f64>frame / sampleRate;
  const onset = smooth(seconds / attackS);
  const deep = deepness(seconds) * onset;
  mix = deep * depth;
  ringLevel = ringGain * ringEnvelope(seconds);
  // The cut-off slides on a log scale from cutoff_hz (deep) to OPEN_HZ (recovered).
  const nyquist = sampleRate * 0.45;
  let hz = Math.exp(Math.log(cutoffHz) + (Math.log(OPEN_HZ) - Math.log(cutoffHz)) * (1 - deep));
  if (hz > nyquist) hz = nyquist;
  const w = 2 * Math.PI * hz / sampleRate;
  const alpha = Math.sin(w) / (2 * 0.7071);
  const c = Math.cos(w);
  const a0 = 1 + alpha;
  b0 = (1 - c) / 2 / a0;
  b1 = (1 - c) / a0;
  b2 = b0;
  a1 = -2 * c / a0;
  a2 = (1 - alpha) / a0;
  // Slow-down: the delay grows by `slow` per second while the shock builds and holds, then stays.
  const growing = seconds < attackS + holdS ? seconds : attackS + holdS;
  let d = slow * growing * sampleRate;
  const limit = <f64>(slowLength - 4);
  if (d > limit) d = limit;
  delayFrames = d;
}

function softLimit(x: f64): f64 {
  // Untouched below -1 dBFS, then a smooth knee that never reaches 1.
  const knee = 0.891;
  const a = Math.abs(x);
  if (a <= knee) return x;
  const over = (a - knee) / (1 - knee);
  const y = knee + (1 - knee) * (over / (1 + over));
  return x < 0 ? -y : y;
}

export function gpufx_abi_version(): i32 {
  return 1;
}

export function gpufx_param_count(): i32 {
  return PARAM_COUNT;
}

export function gpufx_param_info(index: i32, out: usize): i32 {
  if (index < 0 || index >= PARAM_COUNT) return 1;
  const id = PARAM_IDS[index];
  for (let i = 0; i < PARAM_ID_SIZE; i++) {
    store<u8>(out + i, i < id.length ? <u8>id.charCodeAt(i) : 0);
  }
  store<f32>(out + PARAM_ID_SIZE, PARAM_MIN[index]);
  store<f32>(out + PARAM_ID_SIZE + 4, PARAM_MAX[index]);
  store<f32>(out + PARAM_ID_SIZE + 8, PARAM_DEFAULT[index]);
  return 0;
}

export function gpufx_alloc(bytes: i32): usize {
  return heap.alloc(<usize>bytes);
}

export function gpufx_init(rate: i32, channelCount: i32, maxFrames: i32, params: usize): i32 {
  if (rate <= 0 || channelCount <= 0 || channelCount > MAX_CHANNELS || maxFrames <= 0) return 1;
  for (let i = 0; i < PARAM_COUNT; i++) {
    const v = load<f32>(params + (<usize>i << 2));
    if (!(v >= PARAM_MIN[i] && v <= PARAM_MAX[i])) return 2;
  }
  sampleRate = <f64>rate;
  channels = channelCount;
  ringHz = <f64>load<f32>(params + (P_RING_HZ << 2));
  const ringDb = <f64>load<f32>(params + (P_RING_DB << 2));
  ringGain = ringDb <= RING_OFF_DB ? 0 : dbToGain(ringDb);
  attackS = <f64>load<f32>(params + (P_ATTACK_S << 2));
  holdS = <f64>load<f32>(params + (P_HOLD_S << 2));
  recoverS = <f64>load<f32>(params + (P_RECOVER_S << 2));
  depth = <f64>load<f32>(params + (P_DEPTH << 2));
  cutoffHz = <f64>load<f32>(params + (P_CUTOFF_HZ << 2));
  duckGain = dbToGain(<f64>load<f32>(params + (P_DUCK_DB << 2)));
  echo = <f64>load<f32>(params + (P_ECHO << 2));
  slow = <f64>load<f32>(params + (P_SLOW << 2));
  if (slowBuffer == 0) {
    // The rate and channel count do not change in a session; buffers are sized for the largest.
    slowLength = <i32>(SLOW_BUFFER_S * sampleRate);
    echoLength = <i32>(0.2 * sampleRate);
    slowBuffer = heap.alloc(<usize>slowLength * MAX_CHANNELS * 4);
    echoBuffer = heap.alloc(<usize>echoLength * MAX_CHANNELS * 4);
  }
  for (let c = 0; c < MAX_CHANNELS; c++) {
    echoDelay[c] = <i32>((c & 1 ? ECHO_R_S : ECHO_L_S) * sampleRate);
  }
  gpufx_reset();
  return 0;
}

export function gpufx_reset(): void {
  written = 0;
  memory.fill(slowBuffer, 0, <usize>slowLength * MAX_CHANNELS * 4);
  memory.fill(echoBuffer, 0, <usize>echoLength * MAX_CHANNELS * 4);
  for (let i = 0; i < z.length; i++) z[i] = 0;
  for (let i = 0; i < echoLow.length; i++) echoLow[i] = 0;
}

export function gpufx_tail_seconds(): f32 {
  return TAIL_S;
}

export function gpufx_process(input: usize, output: usize, frames: i32, clipFrame: i64): i32 {
  if (frames < 0) return 1;
  const echoTone = 1 - Math.exp(-2 * Math.PI * 1200 / sampleRate);
  for (let i = 0; i < frames; i++) {
    const frame = clipFrame + <i64>i;
    if (i == 0 || (frame % COEFF_STEP) == 0) update(frame - frame % COEFF_STEP);
    // The whine: one sine from the clip position, so it is the same however the blocks fall.
    const phase = <f64>(frame % <i64>sampleRate) * ringHz / sampleRate;
    const wobble = 1 + 0.08 * Math.sin(2 * Math.PI * 0.37 * <f64>frame / sampleRate);
    const ring = ringLevel > 0 ? ringLevel * wobble * Math.sin(2 * Math.PI * (phase - Math.floor(phase))) : 0;
    const slot = <i32>(written % <i64>slowLength);
    const echoSlot = <i32>(written % <i64>echoLength);
    for (let c = 0; c < channels; c++) {
      const offset = (<usize>(i * channels + c)) << 2;
      const dry = <f64>load<f32>(input + offset);
      const line = slowBuffer + (<usize>c * <usize>slowLength << 2);
      store<f32>(line + (<usize>slot << 2), <f32>dry);
      // Read the delay line `delayFrames` back, linear interpolation.
      let wet = dry;
      if (delayFrames > 0) {
        const back = Math.floor(delayFrames);
        const frac = delayFrames - back;
        if (<i64>back + 1 <= written) {
          let j0 = slot - <i32>back;
          if (j0 < 0) j0 += slowLength;
          let j1 = j0 - 1;
          if (j1 < 0) j1 += slowLength;
          const s0 = <f64>load<f32>(line + (<usize>j0 << 2));
          const s1 = <f64>load<f32>(line + (<usize>j1 << 2));
          wet = s0 + (s1 - s0) * frac;
        } else {
          wet = 0;
        }
      }
      // Two biquad low-passes in a row (24 dB per octave).
      const k = c * 8;
      let y = b0 * wet + b1 * z[k] + b2 * z[k + 1] - a1 * z[k + 2] - a2 * z[k + 3];
      z[k + 1] = z[k]; z[k] = wet; z[k + 3] = z[k + 2]; z[k + 2] = y;
      const y2 = b0 * y + b1 * z[k + 4] + b2 * z[k + 5] - a1 * z[k + 6] - a2 * z[k + 7];
      z[k + 5] = z[k + 4]; z[k + 4] = y; z[k + 7] = z[k + 6]; z[k + 6] = y2;
      y = y2 * duckGain;
      // A dull feedback echo, different left and right.
      const eline = echoBuffer + (<usize>c * <usize>echoLength << 2);
      let ej = echoSlot - echoDelay[c];
      if (ej < 0) ej += echoLength;
      const delayed = <f64>load<f32>(eline + (<usize>ej << 2));
      echoLow[c] += (delayed - echoLow[c]) * echoTone;
      store<f32>(eline + (<usize>echoSlot << 2), <f32>(y + echoLow[c] * ECHO_FEEDBACK));
      const muffled = y + echoLow[c] * echo;
      const mixed = dry + (muffled - dry) * mix + ring;
      store<f32>(output + offset, <f32>softLimit(mixed));
    }
    written++;
  }
  return 0;
}
