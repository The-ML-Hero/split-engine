#!/usr/bin/env bash
# Builds the REAL inference pipeline with one planted bug in llama.cpp's own GGUF parser (gguf.cpp), for the end-to-end
# containment test. The planted parser is a patched COPY compiled into dedicated test binaries only:
#   eval/containment/native_main_planted   the unmodified native engine, linked with the planted parser
#   eval/containment/guest_planted.wasm    the sandboxed engine (guest), linked with the planted parser
# The llama.cpp tree and the normal builds are not touched. Both outputs are gitignored.
#
# The planted bug: after the metadata is parsed, if the keys planted.idx and planted.val are present, the parser writes
# planted.val into a 16-entry heap table at index planted.idx without a bounds check (a metadata-driven out-of-bounds
# heap write, the class of the published vocabulary/tokenizer advisories). Ordinary model files never contain these keys.
set -euo pipefail
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"; L=$R/llama.cpp; D=$R/eval/containment
SDK=$R/toolchain/wasi-sdk-34.0-x86_64-linux
EH="-fwasm-exceptions -mllvm -wasm-use-legacy-eh=false -D_WASI_EMULATED_SIGNAL -D_WASI_EMULATED_MMAN -D_WASI_EMULATED_PROCESS_CLOCKS"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
python3 - "$L/ggml/src/gguf.cpp" "$T/gguf_planted.cpp" <<'PY'
import sys
s = open(sys.argv[1]).read()
anchor = "    // read the tensor info\n"
assert s.count(anchor) == 1
plant = """    {   // PLANTED BUG (containment test build only)
        const int64_t ki = gguf_find_key(ctx, "planted.idx");
        const int64_t kv = gguf_find_key(ctx, "planted.val");
        if (ki >= 0 && kv >= 0) {
            uint64_t * table = (uint64_t *) malloc(16 * sizeof(uint64_t));
            fprintf(stderr, "PLANTED table at 0x%llx\\n", (unsigned long long) (uintptr_t) table);
            table[gguf_get_val_i64(ctx, ki)] = (uint64_t) gguf_get_val_i64(ctx, kv);   // no bounds check
        }
    }
"""
open(sys.argv[2], 'w').write('#include <cstdio>\n#include <cstdlib>\n' + s.replace(anchor, plant + anchor))
PY
# native: same flags as ggml-base's gguf.cpp, object linked ahead of the libraries so it replaces the library's copy
c++ -DGGML_SCHED_MAX_COPIES=4 -DGGML_USE_OPENMP -D_GNU_SOURCE -D_XOPEN_SOURCE=600 -I$L/ggml/src -I$R/build-host/ggml/src -I$L/ggml/include \
    -O3 -DNDEBUG -std=gnu++17 -fopenmp -c $T/gguf_planted.cpp -o $T/gguf_native.o
NL="$R/build-host/src/libllama.a $R/build-host/ggml/src/libggml.a $R/build-host/ggml/src/libggml-cpu.a $R/build-host/ggml/src/libggml-base.a"
g++ -O2 -std=c++17 -DNDEBUG -DSE_NATIVE -I$L/include -I$L/ggml/include -I$L/ggml/src $R/guest/main.cpp $T/gguf_native.o $NL \
    -fopenmp -lpthread -ldl -lm -o $D/native_main_planted
# sandboxed guest
$SDK/bin/clang++ --target=wasm32-wasip1 -DGGML_SCHED_MAX_COPIES=4 -D_XOPEN_SOURCE=600 -I$L/ggml/src -I$R/build-guest/ggml/src -I$L/ggml/include \
    $EH -O3 -DNDEBUG -std=gnu++17 -c $T/gguf_planted.cpp -o $T/gguf_wasm.o
$SDK/bin/clang++ --target=wasm32-wasip1 -O2 -std=c++17 $EH -DNDEBUG -I$L/include -I$L/ggml/include -I$L/ggml/src -I$L/ggml/src/ggml-rpc \
    $R/guest/main.cpp $R/guest/cpu_stub.cpp $R/guest/transport_guest.cpp $R/guest/ggml-rpc-sync.cpp $L/ggml/src/ggml-rpc/log.cpp \
    $T/gguf_wasm.o $R/build-guest/src/libllama.a $R/build-guest/ggml/src/libggml.a $R/build-guest/ggml/src/libggml-base.a \
    -lunwind -ldl -lwasi-emulated-signal -lwasi-emulated-mman -lwasi-emulated-process-clocks -Wl,-z,stack-size=8388608 -o $D/guest_planted.wasm
ls -la $D/native_main_planted $D/guest_planted.wasm
