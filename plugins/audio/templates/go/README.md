# Template: Go (TinyGo)

A gain plugin (ABI v1, one parameter `gain_db`) in Go, built with TinyGo for `wasm-unknown`
(plain WebAssembly, no WASI).

```sh
./build.sh              # or build.ps1 on Windows -> build/gain.wasm
node ../../harness/harness.mjs build/gain.wasm --stateless
```

Exports use `//export name`, not `//go:wasmexport`: TinyGo makes a `//go:wasmexport` function trap
until `_initialize` has run, and the editor does not call it. With `//export` the module works
without it (`params` and the other globals are in the data segment). `-gc=leaking -scheduler=none -panic=trap`
keep the runtime out: do not allocate on the heap in `gpufx_process`. Pointers cross the ABI as
`uint32` and are turned back with `unsafe.Pointer`. The standard Go compiler (`GOOS=wasip1`)
does not fit: it needs WASI imports.

Checked with TinyGo 0.41.1: `build/gain.wasm` is 5081 bytes, no import; the harness passes with
`--stateless`. It also exports `_initialize`, `fminimum`, `fmaximum`, `fminimumf` and `fmaximumf`,
which the editor ignores. TinyGo 0.41 needs a Go of 1.19 to 1.26 (with Go 1.27 installed, take one
with `GOTOOLCHAIN=go1.26.0 go env GOROOT` and set `GOROOT` and `GOTOOLCHAIN=local`) and `wasm-opt`
of binaryen on the PATH, or in `WASMOPT` (the `wasm-opt` of the AssemblyScript template's
`node_modules/.bin` works).
