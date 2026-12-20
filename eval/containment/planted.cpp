// Containment test with a planted bug. NOT part of the engine: a separate test program.
//
// It parses a GGUF file with llama.cpp's real parser (gguf_init_from_file), then behaves like a vulnerable model
// loader: it allocates a table sized by one metadata value and writes another metadata value at an index taken from
// the file, with no bounds check. This is the class of the published vocabulary/tokenizer advisories (an index from
// the model file used to write into a heap table), reduced to its essence so that it always fires.
//
// The same source is built natively (the loader runs in the host process, next to the host's secret) and to
// WebAssembly (the loader runs in the sandbox; the secret lives in the host process).
#include "gguf.h"
#include <cinttypes>
#include <cstdio>
#include <cstdlib>

#ifdef SE_NATIVE_PLANTED
volatile uint64_t se_host_canary = 0x5AFE5AFE5AFE5AFEull;   // stands in for any host state worth corrupting
#endif

static int64_t get_i64(const gguf_context * g, const char * key) {
    const int64_t k = gguf_find_key(g, key);
    return k < 0 ? -1 : gguf_get_val_i64(g, k);
}

int main(int argc, char ** argv) {
    if (argc < 2) { fprintf(stderr, "usage: planted FILE.gguf\n"); return 2; }
    gguf_init_params p = {/*no_alloc*/ true, /*ctx*/ nullptr};
    gguf_context * g = gguf_init_from_file(argv[1], p);
    if (!g) { printf("PLANTED: parse failed\n"); return 1; }
    const int64_t n = get_i64(g, "planted.n");
    const int64_t idx = get_i64(g, "planted.idx");
    const int64_t val = get_i64(g, "planted.val");
    uint64_t * table = (uint64_t *) malloc((size_t) (n > 0 ? n : 1) * sizeof(uint64_t));
    printf("PLANTED: table at 0x%" PRIxPTR ", n=%" PRId64 ", idx=%" PRId64 "\n", (uintptr_t) table, n, idx);
#ifdef SE_NATIVE_PLANTED
    printf("PLANTED: host secret at 0x%" PRIxPTR "\n", (uintptr_t) &se_host_canary);
#endif
    fflush(stdout);
    table[idx] = (uint64_t) val;          // the planted bug: idx is never checked against n
    printf("PLANTED: write done\n");
#ifdef SE_NATIVE_PLANTED
    printf("HOST SECRET: 0x%016" PRIx64 " (%s)\n", (uint64_t) se_host_canary,
           se_host_canary == 0x5AFE5AFE5AFE5AFEull ? "intact" : "CORRUPTED");
#endif
    fflush(stdout);
    return 0;
}
