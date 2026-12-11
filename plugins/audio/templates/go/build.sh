#!/bin/sh
# Build gain.wasm with TinyGo 0.41 (Go 1.19-1.26 and binaryen wasm-opt, see README.md). wasm-unknown: no WASI.
set -e
cd "$(dirname "$0")"
mkdir -p build
tinygo build -target=wasm-unknown -opt=2 -no-debug -gc=leaking -scheduler=none -panic=trap -o build/gain.wasm .
