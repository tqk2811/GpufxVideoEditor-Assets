# Template: Go (TinyGo)

A gain plugin (ABI v1, one parameter `gain_db`) in Go, built with TinyGo for `wasm-unknown`
(plain WebAssembly, no WASI).

```sh
./build.sh              # or build.ps1 on Windows -> build/gain.wasm
node ../../harness/harness.mjs build/gain.wasm --stateless
```

Exports use `//go:wasmexport` (TinyGo 0.34 or later). `-gc=leaking -scheduler=none -panic=trap`
keep the runtime out: do not allocate on the heap in `gpufx_process`. Pointers cross the ABI as
`uint32` and are turned back with `unsafe.Pointer`. The standard Go compiler (`GOOS=wasip1`)
does not fit: it needs WASI imports.
