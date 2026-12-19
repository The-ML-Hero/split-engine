#!/usr/bin/env bash
# Fetches everything the repository does not store: the pinned llama.cpp source (with our patches applied),
# the WebAssembly toolchain, Wasmtime, and three small open models. Then configures the Wasm build of libllama.
# Use a checkout path without spaces (a symlink is fine).
set -euo pipefail
R="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LLAMA_COMMIT=54cde7106a6b4013a053f13bb4a5d91683e7338d
WASI_SDK=34
WASMTIME=v50.0.1

if [ ! -d "$R/llama.cpp" ]; then
  git clone https://github.com/ggml-org/llama.cpp.git "$R/llama.cpp"
  git -C "$R/llama.cpp" checkout "$LLAMA_COMMIT"
fi
python3 "$R/patches/apply_llama_patches.py" "$R/llama.cpp"

mkdir -p "$R/toolchain" && cd "$R/toolchain"
[ -d wasi-sdk-$WASI_SDK.0-x86_64-linux ] || { curl -sSLO https://github.com/WebAssembly/wasi-sdk/releases/download/wasi-sdk-$WASI_SDK/wasi-sdk-$WASI_SDK.0-x86_64-linux.tar.gz; tar xf wasi-sdk-$WASI_SDK.0-x86_64-linux.tar.gz; }
for t in wasmtime-$WASMTIME-x86_64-linux wasmtime-$WASMTIME-x86_64-linux-c-api; do
  [ -d $t ] || { curl -sSLO https://github.com/bytecodealliance/wasmtime/releases/download/$WASMTIME/$t.tar.xz; tar xf $t.tar.xz; }
done

mkdir -p "$R/models" && cd "$R/models"
for m in 0.5B:qwen2.5-0.5b-instruct-q4_k_m 1.5B:qwen2.5-1.5b-instruct-q4_k_m 3B:qwen2.5-3b-instruct-q4_k_m; do
  size=${m%%:*}; name=${m#*:}
  [ -f $name.gguf ] || curl -sSL --fail -o $name.gguf "https://huggingface.co/Qwen/Qwen2.5-$size-Instruct-GGUF/resolve/main/$name.gguf"
done
for u in HuggingFaceTB/SmolLM2-360M-Instruct-GGUF/resolve/main/smollm2-360m-instruct-q8_0.gguf \
         unsloth/gemma-3-1b-it-GGUF/resolve/main/gemma-3-1b-it-Q4_K_M.gguf \
         unsloth/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf \
         bartowski/Phi-3.5-mini-instruct-GGUF/resolve/main/Phi-3.5-mini-instruct-Q4_K_M.gguf; do
  f=$(basename $u); [ -f $f ] || curl -sSL --fail --retry 5 -o $f "https://huggingface.co/$u"
done

SDK=$R/toolchain/wasi-sdk-$WASI_SDK.0-x86_64-linux
EH="-fwasm-exceptions -mllvm -wasm-use-legacy-eh=false -D_WASI_EMULATED_SIGNAL -D_WASI_EMULATED_MMAN -D_WASI_EMULATED_PROCESS_CLOCKS"
cmake -S "$R/llama.cpp" -B "$R/build-guest" -DCMAKE_TOOLCHAIN_FILE=$SDK/share/cmake/wasi-sdk-p1.cmake -DCMAKE_MAKE_PROGRAM=$(command -v make) \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DGGML_CPU=OFF -DGGML_OPENMP=OFF -DGGML_NATIVE=OFF -DLLAMA_BUILD_COMMON=OFF \
  -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_TOOLS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_SERVER=OFF -DLLAMA_BUILD_APP=OFF \
  -DLLAMA_OPENSSL=OFF -DCMAKE_C_FLAGS="$EH" -DCMAKE_CXX_FLAGS="$EH" >/dev/null
cmake --build "$R/build-guest" -j6 --target llama >/dev/null
echo "setup done; next: ./build.sh"
