#!/bin/sh
# Build gain.wasm with Zig 0.12 or later. Freestanding: no WASI, no imports.
set -e
cd "$(dirname "$0")"
mkdir -p build
zig build-exe gain.zig -target wasm32-freestanding -fno-entry -rdynamic -fstrip -O ReleaseFast -femit-bin=build/gain.wasm
