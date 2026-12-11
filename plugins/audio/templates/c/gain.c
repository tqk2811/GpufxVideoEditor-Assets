/* gpufx audio filter plugin, ABI v1: a gain with one parameter.
 * Samples are f32, interleaved (L, R, L, R...) for `channels` channels.
 * No libc: build with clang --target=wasm32 -nostdlib (see build.ps1 / build.sh). */

#define EXPORT(name) __attribute__((export_name(#name)))

typedef unsigned char u8;
typedef unsigned int u32;
typedef long long i64;

/* Parameter description written by gpufx_param_info (44 bytes). */
typedef struct {
    char id[32];   /* ASCII, NUL padded */
    float min;
    float max;
    float def;
} ParamInfo;

static const ParamInfo PARAMS[] = {
    {"gain_db", -48.0f, 24.0f, 0.0f},
};
#define PARAM_COUNT ((int)(sizeof(PARAMS) / sizeof(PARAMS[0])))

/* A bump allocator over a static arena: enough for the editor's buffers, never freed. */
#define ARENA_SIZE (4u << 20)
static _Alignas(16) u8 arena[ARENA_SIZE];
static u32 arena_used;

static int channels = 2;
static float gain = 1.0f;

EXPORT(gpufx_abi_version) int gpufx_abi_version(void) { return 1; }

EXPORT(gpufx_param_count) int gpufx_param_count(void) { return PARAM_COUNT; }

EXPORT(gpufx_param_info) int gpufx_param_info(int index, ParamInfo *out) {
    if (index < 0 || index >= PARAM_COUNT) return 1;
    *out = PARAMS[index];
    return 0;
}

EXPORT(gpufx_alloc) void *gpufx_alloc(int bytes) {
    u32 used = (arena_used + 15u) & ~15u;
    if (bytes < 0 || (u32)bytes > ARENA_SIZE - used) return 0;
    arena_used = used + (u32)bytes;
    return arena + used;
}

/* 10^(db/20) without libm: e^x by squaring a short series. */
static float db_to_gain(float db) {
    float x = db * (2.302585093f / 20.0f) / 64.0f;
    float e = 1.0f + x * (1.0f + x * (0.5f + x * (1.0f / 6.0f + x / 24.0f)));
    for (int k = 0; k < 6; k++) e *= e;
    return e;
}

EXPORT(gpufx_init) int gpufx_init(int sample_rate, int channel_count, int max_frames, const float *params) {
    if (sample_rate <= 0 || channel_count <= 0 || max_frames <= 0) return 1;
    channels = channel_count;
    gain = db_to_gain(params[0]);
    return 0;
}

EXPORT(gpufx_reset) void gpufx_reset(void) {
    /* A gain keeps no state. */
}

EXPORT(gpufx_process) int gpufx_process(const float *in, float *out, int frames, i64 clip_frame) {
    (void)clip_frame;
    int count = frames * channels;
    for (int i = 0; i < count; i++) out[i] = in[i] * gain;
    return 0;
}

/* clang may turn struct copies or loops into memcpy/memset calls; with -nostdlib they must exist here,
 * or the module would import them. */
__attribute__((visibility("hidden"))) void *memcpy(void *dst, const void *src, unsigned long n) {
    u8 *d = dst; const u8 *s = src;
    while (n--) *d++ = *s++;
    return dst;
}
__attribute__((visibility("hidden"))) void *memset(void *dst, int c, unsigned long n) {
    u8 *d = dst;
    while (n--) *d++ = (u8)c;
    return dst;
}
