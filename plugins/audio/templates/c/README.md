# Template: C (clang)

A gain plugin (ABI v1, one parameter `gain_db`) in C, with no libc.

```sh
./build.sh              # or build.ps1 on Windows -> build/gain.wasm
node ../../harness/harness.mjs build/gain.wasm --stateless
```

`clang --target=wasm32 -nostdlib` needs LLVM 15 or later with the WebAssembly target (the LLVM
release for Windows has it). Exports are marked with `export_name`. With no libc there is no
`math.h` either: `__builtin_sqrtf`, `__builtin_fabsf` and the like compile to wasm instructions, but
`sinf`, `expf` and `powf` must be written in the plugin, or they become imports the editor refuses.
`memcpy`/`memset` are defined in `gain.c` for the same reason. C++ works the same with `extern "C"`
and `-fno-exceptions -fno-rtti`.

Checked with clang 23.1.7 (LLVM release for Windows): `build/gain.wasm` is 861 bytes, no import;
the harness passes with `--stateless`.
