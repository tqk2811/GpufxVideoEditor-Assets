// gpufx audio filter plugin, ABI v1: a gain with one parameter.
// Samples are f32, interleaved (L, R, L, R...) for `channels` channels.
// Build with TinyGo for wasm-unknown (no WASI), see build.ps1 / build.sh.
package main

import (
	"math"
	"unsafe"
)

// paramInfo is the description written by gpufx_param_info (44 bytes).
type paramInfo struct {
	id    [32]byte // ASCII, NUL padded
	min   float32
	max   float32
	deflt float32
}

type param struct {
	id              string
	min, max, deflt float32
}

var params = [...]param{
	{"gain_db", -48, 24, 0},
}

// A bump allocator over a static arena: enough for the editor's buffers, never freed.
const arenaSize = 4 << 20

var arena [arenaSize]byte
var arenaUsed uintptr

var channels int32 = 2
var gain float32 = 1

//go:wasmexport gpufx_abi_version
func abiVersion() int32 { return 1 }

//go:wasmexport gpufx_param_count
func paramCount() int32 { return int32(len(params)) }

//go:wasmexport gpufx_param_info
func paramInfoAt(index int32, out uint32) int32 {
	if index < 0 || int(index) >= len(params) {
		return 1
	}
	p := params[index]
	info := (*paramInfo)(unsafe.Pointer(uintptr(out)))
	info.id = [32]byte{}
	copy(info.id[:], p.id)
	info.min, info.max, info.deflt = p.min, p.max, p.deflt
	return 0
}

//go:wasmexport gpufx_alloc
func alloc(bytes int32) uint32 {
	used := (arenaUsed + 15) &^ 15
	if bytes < 0 || uintptr(bytes) > arenaSize-used {
		return 0
	}
	arenaUsed = used + uintptr(bytes)
	return uint32(uintptr(unsafe.Pointer(&arena[used])))
}

//go:wasmexport gpufx_init
func initPlugin(sampleRate, channelCount, maxFrames int32, values uint32) int32 {
	if sampleRate <= 0 || channelCount <= 0 || maxFrames <= 0 {
		return 1
	}
	channels = channelCount
	db := *(*float32)(unsafe.Pointer(uintptr(values)))
	gain = float32(math.Pow(10, float64(db)/20))
	return 0
}

//go:wasmexport gpufx_reset
func reset() {
	// A gain keeps no state.
}

//go:wasmexport gpufx_process
func process(in, out uint32, frames int32, clipFrame int64) int32 {
	count := int(frames * channels)
	src := unsafe.Slice((*float32)(unsafe.Pointer(uintptr(in))), count)
	dst := unsafe.Slice((*float32)(unsafe.Pointer(uintptr(out))), count)
	for i := range dst {
		dst[i] = src[i] * gain
	}
	return 0
}

func main() {}
