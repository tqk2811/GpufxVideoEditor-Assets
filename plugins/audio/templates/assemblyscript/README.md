# Template: AssemblyScript

A gain plugin (ABI v1, one parameter `gain_db`) in AssemblyScript.

```sh
npm install
npm run build          # -> build/gain.wasm
node ../../harness/harness.mjs build/gain.wasm --stateless
```

`--runtime stub` keeps the module small with a bump allocator that never frees, enough for the
editor's few buffers. The module imports `env.abort`, which the ABI allows. Do not use
`Math.random` or `Date`: they add imports the editor refuses. `Math.sin`, `Math.exp` and the like
are compiled into the module.
