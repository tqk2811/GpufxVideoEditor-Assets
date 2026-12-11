# Audio filter plugins (WASM)

An audio filter pack can carry its own sound processing as a WebAssembly module: a `wasm` stage in
the item's `chain`, for example `{"kind": "wasm", "module": "shell-shock.wasm", "params": {"ring_hz": 4500}}`.
The module sits in the pack's `wasm/` folder and the editor runs it with wasmtime.

The stage must also list every parameter of the module in `controls`, for the editor's inspector:
`[{"id": "ring_hz", "label": "shell_shock.ring_hz", "min": 3000, "max": 6000, "default": 4500, "step": 10, "unit": "Hz"}, ...]`.
Ids, `min`, `max` and `default` must be exactly those of `gpufx_param_info` (the editor refuses the
pack otherwise), and `params` may only set ids of `controls`. `label` is a key of `params` in the
collection's `i18n/<code>.json` (`i18n/en.json` is required). A plugin that fails in the editor
(cannot start, traps, runs out of fuel, writes a sample that is not finite) is not skipped: its clips
play silence, the user sees the error and must remove the filter before exporting.

| Folder | What |
|---|---|
| `templates/<language>/` | A minimal plugin (a gain with one parameter) and its build command, for AssemblyScript, Rust, C (clang), Zig and Go (TinyGo) |
| `harness/` | `harness.mjs`, a Node test harness (no npm packages): checks the ABI, runs test signals, writes wav files |
| `shell-shock/` | The "shell shock" plugin (AssemblyScript) used by the `shell-shock`, `shell-shock-light` and `daze` filters |

## ABI version 1

Every sample is an `f32`, interleaved stereo (L, R, L, R...), at the editor's mix sample rate.
The module exports:

| Export | Type | Does |
|---|---|---|
| `memory` | memory | The linear memory |
| `gpufx_abi_version()` | `() -> i32` | Returns `1` |
| `gpufx_param_count()` | `() -> i32` | The number of parameters |
| `gpufx_param_info(i, out_ptr)` | `(i32, i32) -> i32` | Writes the description of parameter `i` at `out_ptr` (below); 0 when fine |
| `gpufx_alloc(bytes)` | `(i32) -> i32` | A block of memory the editor writes into (buffers, parameters) |
| `gpufx_init(sample_rate, channels, max_frames, params_ptr)` | `(i32, i32, i32, i32) -> i32` | Starts with an `f32` array of parameter values in `param_info` order; 0 when fine |
| `gpufx_reset()` | `() -> ()` | Clears every state (filters, delay lines...) |
| `gpufx_process(in_ptr, out_ptr, frames, clip_frame)` | `(i32, i32, i32, i64) -> i32` | Processes `frames` frames; `clip_frame` is the clip position of the first frame, for envelopes over time; 0 when fine |
| `gpufx_tail_seconds()` (optional) | `() -> f32` | How long the plugin rings on, for the editor's preroll (3 s when missing) |

The parameter description is 44 bytes, little endian:

| Offset | Type | Field |
|---|---|---|
| 0 | `u8[32]` | id, ASCII `[a-z0-9_]`, NUL padded |
| 32 | `f32` | min |
| 36 | `f32` | max |
| 40 | `f32` | default |

No import is allowed but `env.abort(i32, i32, i32, i32)` (AssemblyScript); no WASI. A plugin must be
deterministic: no clock, no randomness but its own seeded generator, and the same output for the
same input and `clip_frame` however the editor splits the blocks. After `gpufx_reset` it must behave
as if just started.

## Test a plugin

```sh
node harness/harness.mjs path/to/plugin.wasm [--param id=value] [--stateless] [--out folder]
```

It checks the exports and imports, the parameter table, then renders pink noise, a synthetic voice,
music and silence, and checks that the output is finite, at most 0 dBFS, the same twice, the same
with an irregular block split and the same after `gpufx_reset`. `--stateless` also checks that a
reset in the middle of the clip gives the same samples (for a plugin with no memory, like a gain).
`--out` writes the input and output of each signal as 32-bit float wav files.
