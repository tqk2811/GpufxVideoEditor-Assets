# Build gain.wasm with TinyGo 0.34 or later. wasm-unknown: no WASI.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force build | Out-Null
tinygo build -target=wasm-unknown -opt=2 -no-debug -gc=leaking -scheduler=none -panic=trap -o build/gain.wasm .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
