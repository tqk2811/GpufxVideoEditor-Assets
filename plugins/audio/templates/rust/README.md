# Template: Rust

A gain plugin (ABI v1, one parameter `gain_db`) in Rust, `no_std`, as a `cdylib`.

```sh
rustup target add wasm32-unknown-unknown
cargo build --release   # -> target/wasm32-unknown-unknown/release/gpufx_audio_plugin_gain.wasm
node ../../harness/harness.mjs target/wasm32-unknown-unknown/release/gpufx_audio_plugin_gain.wasm --stateless
```

The module has no import. `core` has no `exp` or `sin` for `f32`; take them from the `libm` crate
(pure Rust, no import) or write them. Keep `panic = "abort"` and the panic handler that traps.
