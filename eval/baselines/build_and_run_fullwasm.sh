#!/usr/bin/env bash
# Builds the WHOLE engine (CPU tensor kernels included, 128-bit SIMD) to WebAssembly and runs inference standalone in
# Wasmtime. This is the baseline that justifies keeping kernels native (Section 7.7 / density_and_fullwasm.md).
set -euo pipefail
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
L=$R/llama.cpp; SDK=$R/toolchain/wasi-sdk-34.0-x86_64-linux; WT=$R/toolchain/wasmtime-v50.0.1-x86_64-linux
EH="-fwasm-exceptions -mllvm -wasm-use-legacy-eh=false -msimd128 -D_WASI_EMULATED_SIGNAL -D_WASI_EMULATED_MMAN -D_WASI_EMULATED_PROCESS_CLOCKS"
cmake -S $L -B $R/build-fullwasm -DCMAKE_TOOLCHAIN_FILE=$SDK/share/cmake/wasi-sdk-p1.cmake -DCMAKE_MAKE_PROGRAM=$(command -v make) \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DGGML_CPU=ON -DGGML_OPENMP=OFF -DGGML_NATIVE=OFF -DGGML_BACKEND_DL=OFF \
  -DLLAMA_BUILD_COMMON=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_TOOLS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_SERVER=OFF \
  -DLLAMA_BUILD_APP=OFF -DLLAMA_OPENSSL=OFF -DCMAKE_C_FLAGS="$EH" -DCMAKE_CXX_FLAGS="$EH" >/dev/null 2>&1
cmake --build $R/build-fullwasm -j6 --target llama ggml-cpu >/dev/null 2>&1
echo 'extern "C" bool se_set_tensor_from_file(void*,unsigned long long,unsigned long long){return false;}' > /tmp/se_stub.cpp
$SDK/bin/clang++ --target=wasm32-wasip1 -O2 -std=c++17 $EH -DNDEBUG -DSE_NATIVE -I$L/include -I$L/ggml/include -I$L/ggml/src \
  $R/guest/main.cpp /tmp/se_stub.cpp $R/build-fullwasm/src/libllama.a $R/build-fullwasm/ggml/src/libggml.a \
  $R/build-fullwasm/ggml/src/libggml-cpu.a $R/build-fullwasm/ggml/src/libggml-base.a \
  -lunwind -ldl -lwasi-emulated-signal -lwasi-emulated-mman -lwasi-emulated-process-clocks -Wl,-z,stack-size=8388608 \
  -o $R/eval/baselines/fullwasm.wasm
M=${1:-qwen2.5-0.5b-instruct-q4_k_m}
echo "whole engine in Wasm, $M, single thread:"
SE_THREADS=1 $WT/wasmtime run -W exceptions=y,simd=y --dir "$R/models::/models" $R/eval/baselines/fullwasm.wasm \
  /models/$M.gguf "The quick brown fox jumps over the lazy dog." 32 1 2>/dev/null | grep RESULT
