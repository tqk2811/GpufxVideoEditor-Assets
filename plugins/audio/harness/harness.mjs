#!/usr/bin/env node
// Test harness for gpufx audio filter plugins (WASM, ABI v1). Plain Node, no npm packages.
//
//   node harness.mjs <plugin.wasm> [options]
//
//   --param id=value     override a parameter (repeatable)
//   --signal name        pink, speech, music, silence or all (default all)
//   --seconds n          length of each test signal (default 10)
//   --out dir            write <name>-<signal>-in.wav / -out.wav (32-bit float) there
//   --name text          base name of the wav files (default: the module file name)
//   --stateless          also check that a reset in the middle of the clip gives the same samples
//   --allow-over         do not fail when the output peak is above 0 dBFS
//
// It checks the module against ABI v1 (exports and their signatures, no import but env.abort),
// the parameter table, then renders every signal and checks: no NaN or infinity, the same output
// twice, the same output with an irregular block split, the same output after gpufx_reset,
// and (with --stateless) the same samples after a reset in the middle of the clip.
// The exit code is 0 when every check passes.

import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { basename, join } from "node:path";

const SAMPLE_RATE = 48000;
const CHANNELS = 2;
const MAX_FRAMES = 4096;
const PARAM_INFO_SIZE = 44;
const PARAM_ID_SIZE = 32;

// ---------------------------------------------------------------- module structure

const I32 = 0x7f, I64 = 0x7e, F32 = 0x7d, F64 = 0x7c;
const TYPE_NAME = { [I32]: "i32", [I64]: "i64", [F32]: "f32", [F64]: "f64" };

const REQUIRED = {
  gpufx_abi_version: "() -> i32",
  gpufx_param_count: "() -> i32",
  gpufx_param_info: "(i32, i32) -> i32",
  gpufx_alloc: "(i32) -> i32",
  gpufx_init: "(i32, i32, i32, i32) -> i32",
  gpufx_reset: "() -> ()",
  gpufx_process: "(i32, i32, i32, i64) -> i32",
};
const OPTIONAL = { gpufx_tail_seconds: "() -> f32" };
const ALLOWED_IMPORTS = { "env.abort": "(i32, i32, i32, i32) -> ()" };

function signature(type) {
  const list = (values) => values.map((v) => TYPE_NAME[v] ?? `0x${v.toString(16)}`).join(", ");
  return `(${list(type.params)}) -> ${type.results.length === 1 ? list(type.results) : `(${list(type.results)})`}`;
}

/** Read the type, import, function and export sections of a module. */
function parseModule(bytes) {
  let pos = 8;
  const u8 = () => bytes[pos++];
  const uleb = () => {
    let result = 0, shift = 0, byte;
    do { byte = u8(); result += (byte & 0x7f) * 2 ** shift; shift += 7; } while (byte & 0x80);
    return result;
  };
  const name = () => { const n = uleb(); const s = Buffer.from(bytes.subarray(pos, pos + n)).toString("utf8"); pos += n; return s; };
  const limits = () => { const flag = u8(); uleb(); if (flag & 1) uleb(); };
  const types = [], imports = [], functions = [], exports = [];
  if (bytes[0] !== 0 || bytes[1] !== 0x61 || bytes[2] !== 0x73 || bytes[3] !== 0x6d) throw new Error("not a wasm module");
  while (pos < bytes.length) {
    const id = u8();
    const size = uleb();
    const end = pos + size;
    if (id === 1) {
      for (let n = uleb(); n > 0; n--) {
        if (u8() !== 0x60) throw new Error("unsupported type form");
        const params = []; for (let k = uleb(); k > 0; k--) params.push(u8());
        const results = []; for (let k = uleb(); k > 0; k--) results.push(u8());
        types.push({ params, results });
      }
    } else if (id === 2) {
      for (let n = uleb(); n > 0; n--) {
        const module = name(), field = name(), kind = u8();
        const entry = { name: `${module}.${field}`, kind };
        if (kind === 0) { entry.type = uleb(); functions.push(entry.type); }
        else if (kind === 1) { u8(); limits(); }
        else if (kind === 2) limits();
        else if (kind === 3) { u8(); u8(); }
        else uleb();
        imports.push(entry);
      }
    } else if (id === 3) {
      for (let n = uleb(); n > 0; n--) functions.push(uleb());
    } else if (id === 7) {
      for (let n = uleb(); n > 0; n--) exports.push({ name: name(), kind: u8(), index: uleb() });
    }
    pos = end;
  }
  return { types, imports, functions, exports };
}

// ---------------------------------------------------------------- checks

const failures = [];
const fail = (message) => { failures.push(message); console.log(`  FAIL ${message}`); };
const ok = (message) => console.log(`  ok   ${message}`);

function checkStructure(bytes) {
  const { types, imports, functions, exports } = parseModule(bytes);
  console.log("ABI:");
  for (const entry of imports) {
    const allowed = ALLOWED_IMPORTS[entry.name];
    const sig = entry.kind === 0 ? signature(types[entry.type]) : `kind ${entry.kind}`;
    if (allowed === undefined) fail(`import ${entry.name} ${sig} is not allowed`);
    else if (allowed !== sig) fail(`import ${entry.name} is ${sig}, expected ${allowed}`);
    else ok(`import ${entry.name} ${sig}`);
  }
  if (imports.length === 0) ok("no imports");
  const byName = new Map(exports.map((e) => [e.name, e]));
  const memory = byName.get("memory");
  if (!memory || memory.kind !== 2) fail("export memory (a memory) is missing");
  else ok("export memory");
  for (const [table, required] of [[REQUIRED, true], [OPTIONAL, false]]) {
    for (const [field, expected] of Object.entries(table)) {
      const entry = byName.get(field);
      if (!entry) { if (required) fail(`export ${field} is missing`); continue; }
      if (entry.kind !== 0) { fail(`export ${field} is not a function`); continue; }
      const sig = signature(types[functions[entry.index]]);
      if (sig !== expected) fail(`export ${field} is ${sig}, expected ${expected}`);
      else ok(`export ${field} ${sig}`);
    }
  }
  return imports.map((i) => i.name);
}

// ---------------------------------------------------------------- plugin instance

class Plugin {
  constructor(module) {
    const env = {
      abort: (message, file, line, column) => { throw new Error(`plugin abort at ${line}:${column}`); },
    };
    this.instance = new WebAssembly.Instance(module, { env });
    this.e = this.instance.exports;
  }
  f32(ptr, count) { return new Float32Array(this.e.memory.buffer, ptr, count); }
  params() {
    const out = this.e.gpufx_alloc(PARAM_INFO_SIZE);
    const list = [];
    for (let i = 0, n = this.e.gpufx_param_count(); i < n; i++) {
      const status = this.e.gpufx_param_info(i, out);
      const bytes = new Uint8Array(this.e.memory.buffer, out, PARAM_INFO_SIZE);
      const end = bytes.indexOf(0);
      const id = Buffer.from(bytes.subarray(0, end < 0 || end > PARAM_ID_SIZE ? PARAM_ID_SIZE : end)).toString("ascii");
      const [min, max, def] = Array.from(this.f32(out + PARAM_ID_SIZE, 3), (v) => Number(v.toPrecision(7)));
      list.push({ id, min, max, def, status });
    }
    return list;
  }
  init(values) {
    const ptr = this.e.gpufx_alloc(Math.max(4, values.length * 4));
    this.f32(ptr, values.length).set(values);
    const status = this.e.gpufx_init(SAMPLE_RATE, CHANNELS, MAX_FRAMES, ptr);
    if (status !== 0) throw new Error(`gpufx_init returned ${status}`);
    this.inPtr = this.e.gpufx_alloc(MAX_FRAMES * CHANNELS * 4);
    this.outPtr = this.e.gpufx_alloc(MAX_FRAMES * CHANNELS * 4);
    if (this.inPtr === this.outPtr) throw new Error("gpufx_alloc returned the same block twice");
  }
  /** Process input (interleaved) from clip frame `start`, in blocks whose sizes come from `sizes`. */
  render(input, start, sizes) {
    const frames = input.length / CHANNELS;
    const output = new Float32Array(input.length);
    let done = 0, k = 0;
    while (done < frames) {
      const n = Math.min(sizes[k++ % sizes.length], MAX_FRAMES, frames - done);
      this.f32(this.inPtr, n * CHANNELS).set(input.subarray(done * CHANNELS, (done + n) * CHANNELS));
      const status = this.e.gpufx_process(this.inPtr, this.outPtr, n, BigInt(start + done));
      if (status !== 0) throw new Error(`gpufx_process returned ${status} at frame ${start + done}`);
      output.set(this.f32(this.outPtr, n * CHANNELS), done * CHANNELS);
      done += n;
    }
    return output;
  }
}

// ---------------------------------------------------------------- test signals

function rng(seed) {
  let s = seed >>> 0 || 1;
  return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 2 ** 32 * 2 - 1; };
}

function pink(frames) {
  const out = new Float32Array(frames * CHANNELS);
  for (let c = 0; c < CHANNELS; c++) {
    const white = rng(1234 + c);
    let b0 = 0, b1 = 0, b2 = 0, b3 = 0, b4 = 0, b5 = 0, b6 = 0;
    for (let i = 0; i < frames; i++) {
      const w = white();
      b0 = 0.99886 * b0 + w * 0.0555179; b1 = 0.99332 * b1 + w * 0.0750759;
      b2 = 0.969 * b2 + w * 0.153852; b3 = 0.8665 * b3 + w * 0.3104856;
      b4 = 0.55 * b4 + w * 0.5329522; b5 = -0.7616 * b5 - w * 0.016898;
      out[i * CHANNELS + c] = (b0 + b1 + b2 + b3 + b4 + b5 + b6 + w * 0.5362) * 0.05;
      b6 = w * 0.115926;
    }
  }
  return out;
}

/** A voice-like sound: a gliding pulse train through three moving formants, in syllables with pauses. */
function speech(frames) {
  const out = new Float32Array(frames * CHANNELS);
  const noise = rng(99);
  const vowels = [[700, 1200, 2600], [300, 2300, 3000], [500, 900, 2400], [400, 2000, 2600], [600, 1000, 2500]];
  const res = vowels[0].map(() => ({ y1: 0, y2: 0 }));
  let phase = 0;
  for (let i = 0; i < frames; i++) {
    const t = i / SAMPLE_RATE;
    const syllable = Math.floor(t * 4);
    const local = t * 4 - syllable;
    const word = Math.floor(t / 2.5);
    const speaking = (t % 2.5) < 1.9;
    const env = speaking ? Math.sin(Math.PI * local) ** 2 : 0;
    const f0 = 120 + 30 * Math.sin(2 * Math.PI * 0.7 * t + word) + 15 * (1 - local);
    phase += f0 / SAMPLE_RATE;
    let excite = 0;
    if (phase >= 1) { phase -= 1; excite = 1; }
    excite += noise() * 0.02;
    const v = vowels[(syllable * 3 + word) % vowels.length];
    let sum = 0;
    for (let k = 0; k < 3; k++) {
      const r = Math.exp(-Math.PI * 80 / SAMPLE_RATE);
      const theta = 2 * Math.PI * v[k] / SAMPLE_RATE;
      const y = excite + 2 * r * Math.cos(theta) * res[k].y1 - r * r * res[k].y2;
      res[k].y2 = res[k].y1; res[k].y1 = y;
      sum += y * (k === 0 ? 1 : 0.5 / k);
    }
    const s = sum * env * 0.02;
    out[i * CHANNELS] = s;
    out[i * CHANNELS + 1] = s;
  }
  return out;
}

/** A few plucked chords, slightly different left and right. */
function music(frames) {
  const out = new Float32Array(frames * CHANNELS);
  const chords = [[220, 277.18, 329.63], [196, 246.94, 293.66], [174.61, 220, 261.63], [196, 246.94, 329.63]];
  for (let i = 0; i < frames; i++) {
    const t = i / SAMPLE_RATE;
    const bar = Math.floor(t / 1.25);
    const local = t - bar * 1.25;
    const env = Math.exp(-local * 3) * Math.min(1, local * 200);
    const chord = chords[bar % chords.length];
    let l = 0, r = 0;
    chord.forEach((f, k) => {
      for (let h = 1; h <= 6; h++) {
        const a = Math.sin(2 * Math.PI * f * h * t) / (h * h);
        l += a * (k === 2 ? 0.6 : 1);
        r += a * (k === 0 ? 0.6 : 1);
      }
    });
    const kick = local < 0.15 ? Math.sin(2 * Math.PI * (50 + 80 * Math.exp(-local * 30)) * local) * Math.exp(-local * 25) : 0;
    out[i * CHANNELS] = l * env * 0.08 + kick * 0.3;
    out[i * CHANNELS + 1] = r * env * 0.08 + kick * 0.3;
  }
  return out;
}

const SIGNALS = { pink, speech, music, silence: (frames) => new Float32Array(frames * CHANNELS) };

// ---------------------------------------------------------------- wav

function writeWav(path, samples) {
  const data = Buffer.from(samples.buffer, samples.byteOffset, samples.byteLength);
  const header = Buffer.alloc(44);
  header.write("RIFF", 0); header.writeUInt32LE(36 + data.length, 4); header.write("WAVE", 8);
  header.write("fmt ", 12); header.writeUInt32LE(16, 16); header.writeUInt16LE(3, 20);
  header.writeUInt16LE(CHANNELS, 22); header.writeUInt32LE(SAMPLE_RATE, 24);
  header.writeUInt32LE(SAMPLE_RATE * CHANNELS * 4, 28); header.writeUInt16LE(CHANNELS * 4, 32);
  header.writeUInt16LE(32, 34); header.write("data", 36); header.writeUInt32LE(data.length, 40);
  writeFileSync(path, Buffer.concat([header, data]));
}

// ---------------------------------------------------------------- main

function same(a, b) {
  const x = new Uint32Array(a.buffer, a.byteOffset, a.length), y = new Uint32Array(b.buffer, b.byteOffset, b.length);
  for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) return i;
  return -1;
}

const peakDb = (samples) => {
  let peak = 0;
  for (const s of samples) peak = Math.max(peak, Math.abs(s));
  return peak > 0 ? 20 * Math.log10(peak) : -Infinity;
};

function main() {
  const args = process.argv.slice(2);
  const options = { params: {}, signal: "all", seconds: 10, out: null, name: null, stateless: false, allowOver: false };
  let file = null;
  for (let i = 0; i < args.length; i++) {
    const a = args[i];
    if (a === "--param") { const [k, v] = args[++i].split("="); options.params[k] = Number(v); }
    else if (a === "--signal") options.signal = args[++i];
    else if (a === "--seconds") options.seconds = Number(args[++i]);
    else if (a === "--out") options.out = args[++i];
    else if (a === "--name") options.name = args[++i];
    else if (a === "--stateless") options.stateless = true;
    else if (a === "--allow-over") options.allowOver = true;
    else if (!file) file = a;
    else throw new Error(`unknown argument ${a}`);
  }
  if (!file) { console.error("usage: node harness.mjs <plugin.wasm> [--param id=value] [--signal name] [--seconds n] [--out dir] [--stateless]"); process.exit(2); }
  const bytes = readFileSync(file);
  console.log(`${file} (${bytes.length} bytes)`);
  checkStructure(bytes);
  if (failures.length) return finish();
  const module = new WebAssembly.Module(bytes);

  console.log("Parameters:");
  const probe = new Plugin(module);
  if (probe.e.gpufx_abi_version() !== 1) fail(`gpufx_abi_version() is ${probe.e.gpufx_abi_version()}, expected 1`);
  const params = probe.params();
  const ids = new Set();
  for (const p of params) {
    const text = `${p.id} [${p.min}, ${p.max}] default ${p.def}`;
    if (p.status !== 0) fail(`gpufx_param_info(${p.id}) returned ${p.status}`);
    else if (!/^[a-z0-9_]+$/.test(p.id)) fail(`parameter id '${p.id}' is not [a-z0-9_]+`);
    else if (ids.has(p.id)) fail(`parameter id '${p.id}' is listed twice`);
    else if (![p.min, p.max, p.def].every(Number.isFinite) || !(p.min <= p.def && p.def <= p.max)) fail(`parameter ${text} is out of order`);
    else ok(text);
    ids.add(p.id);
  }
  for (const [id, value] of Object.entries(options.params)) {
    const p = params.find((q) => q.id === id);
    if (!p) fail(`--param ${id}: no such parameter`);
    else if (!(value >= p.min && value <= p.max)) fail(`--param ${id}=${value} is outside [${p.min}, ${p.max}]`);
  }
  if (failures.length) return finish();
  const values = params.map((p) => options.params[p.id] ?? p.def);
  if (probe.e.gpufx_tail_seconds) ok(`gpufx_tail_seconds() = ${probe.e.gpufx_tail_seconds()}`);

  const fresh = () => { const p = new Plugin(module); p.init(values); return p; };
  const frames = Math.round(options.seconds * SAMPLE_RATE);
  const names = options.signal === "all" ? Object.keys(SIGNALS) : [options.signal];
  const base = options.name ?? basename(file).replace(/\.wasm$/, "");
  if (options.out) mkdirSync(options.out, { recursive: true });
  for (const signal of names) {
    console.log(`Signal ${signal} (${options.seconds} s):`);
    const input = SIGNALS[signal](frames);
    const started = performance.now();
    const a = fresh().render(input, 0, [MAX_FRAMES]);
    const ms = performance.now() - started;
    const bad = a.findIndex((s) => !Number.isFinite(s));
    if (bad >= 0) fail(`${signal}: sample ${bad} is ${a[bad]}`);
    const peak = peakDb(a);
    const peakText = `peak in ${peakDb(input).toFixed(2)} dBFS, out ${peak.toFixed(2)} dBFS; ${(options.seconds * 1000 / ms).toFixed(0)}x real time`;
    if (peak > 0 && !options.allowOver) fail(`${signal}: ${peakText}`); else ok(peakText);
    let d = same(a, fresh().render(input, 0, [MAX_FRAMES]));
    if (d >= 0) fail(`${signal}: a second run differs at sample ${d}`); else ok("same output twice");
    d = same(a, fresh().render(input, 0, [1, 37, 4096, 480, 1000, 3, 2048]));
    if (d >= 0) fail(`${signal}: an irregular block split differs at sample ${d}`); else ok("same output with irregular blocks");
    const reused = fresh();
    reused.render(input.subarray(0, Math.min(input.length, SAMPLE_RATE * CHANNELS)), 0, [MAX_FRAMES]);
    reused.e.gpufx_reset();
    d = same(a, reused.render(input, 0, [MAX_FRAMES]));
    if (d >= 0) fail(`${signal}: after gpufx_reset the output differs at sample ${d}`); else ok("same output after gpufx_reset");
    if (options.stateless) {
      const middle = Math.floor(frames / 2);
      const p = fresh();
      p.render(input.subarray(0, 1000 * CHANNELS), 0, [MAX_FRAMES]);
      p.e.gpufx_reset();
      const tail = p.render(input.subarray(middle * CHANNELS), middle, [MAX_FRAMES]);
      d = same(a.subarray(middle * CHANNELS), tail);
      if (d >= 0) fail(`${signal}: a reset in the middle of the clip differs at sample ${d}`); else ok("stateless: a reset in the middle gives the same samples");
    }
    if (options.out) {
      writeWav(join(options.out, `${base}-${signal}-in.wav`), input);
      writeWav(join(options.out, `${base}-${signal}-out.wav`), a);
    }
  }
  finish();
}

function finish() {
  console.log(failures.length ? `FAILED: ${failures.length} check(s)` : "PASSED");
  process.exit(failures.length ? 1 : 0);
}

main();
