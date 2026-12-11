# Template: Zig

A gain plugin (ABI v1, one parameter `gain_db`) in Zig, for `wasm32-freestanding`.

```sh
./build.sh              # or build.ps1 on Windows -> build/gain.wasm
node ../../harness/harness.mjs build/gain.wasm --stateless
```

`-fno-entry -rdynamic` keeps every `export fn` and needs no `_start`; `-fstrip` drops the debug info (650 KB without it). Zig's own `@exp`, `@sin` and
the like come from compiler_rt inside the module, so there is no import.

Checked with Zig 0.17.1: `build/gain.wasm` is 1502 bytes, no import; the harness passes with
`--stateless`. Zig changes its syntax between versions: 0.17 refuses `[_]u8{0} ** 32`, so the
template uses `@splat(0)`.
