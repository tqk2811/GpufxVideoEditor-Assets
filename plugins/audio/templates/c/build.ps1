# Build gain.wasm with clang (LLVM 15 or later). No libc, no WASI, no imports.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force build | Out-Null
$clang = (Get-Command clang -ErrorAction SilentlyContinue).Source
if (-not $clang) { $clang = 'C:\Program Files\LLVM\bin\clang.exe' }
& $clang --target=wasm32 -nostdlib -O3 -fno-builtin -mbulk-memory `
  '-Wl,--no-entry' '-Wl,--strip-all' `
  -o build/gain.wasm gain.c
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
