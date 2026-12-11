# Build gain.wasm with Zig 0.12 or later. Freestanding: no WASI, no imports.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force build | Out-Null
zig build-exe gain.zig -target wasm32-freestanding -fno-entry -rdynamic -fstrip -O ReleaseFast '-femit-bin=build/gain.wasm'
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
