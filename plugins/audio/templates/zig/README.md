# Template: Zig

A gain plugin (ABI v1, one parameter `gain_db`) in Zig, for `wasm32-freestanding`.

```sh
./build.sh              # or build.ps1 on Windows -> build/gain.wasm
node ../../harness/harness.mjs build/gain.wasm --stateless
```

`-fno-entry -rdynamic` keeps every `export fn` and needs no `_start`. Zig's own `@exp`, `@sin` and
the like come from compiler_rt inside the module, so there is no import.
