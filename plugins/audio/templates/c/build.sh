#!/bin/sh
# Build gain.wasm with clang (LLVM 15 or later). No libc, no WASI, no imports.
set -e
cd "$(dirname "$0")"
mkdir -p build
clang --target=wasm32 -nostdlib -O3 -fno-builtin -mbulk-memory \
  -Wl,--no-entry -Wl,--strip-all \
  -o build/gain.wasm gain.c
