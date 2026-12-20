#!/usr/bin/env bash
# Builds the native compute library, the Wasm guest and the host. Run ./setup.sh first.
set -euo pipefail
R="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SDK=$R/toolchain/wasi-sdk-34.0-x86_64-linux
WT=$R/toolchain/wasmtime-v50.0.1-x86_64-linux-c-api
L=$R/llama.cpp
EH="-fwasm-exceptions -mllvm -wasm-use-legacy-eh=false -D_WASI_EMULATED_SIGNAL -D_WASI_EMULATED_MMAN -D_WASI_EMULATED_PROCESS_CLOCKS"

if [ "${1:-all}" = all ] || [ "$1" = hostlib ]; then
  cmake -S $L -B $R/build-host -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DGGML_RPC=OFF -DLLAMA_BUILD_COMMON=OFF \
    -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_TOOLS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_SERVER=OFF -DLLAMA_BUILD_APP=OFF -DLLAMA_OPENSSL=OFF >/dev/null
  cmake --build $R/build-host -j6 --target ggml >/dev/null
fi

if [ "${1:-all}" = all ] || [ "$1" = guest ]; then
  cmake --build $R/build-guest -j6 --target llama >/dev/null   # libllama for Wasm (configured by setup.sh)
  python3 $R/patches/make_guest_rpc.py $L/ggml/src/ggml-rpc/ggml-rpc.cpp $R/guest/ggml-rpc-sync.cpp
  $SDK/bin/clang++ --target=wasm32-wasip1 -O2 -std=c++17 $EH -DNDEBUG \
    -I$L/include -I$L/ggml/include -I$L/ggml/src -I$L/ggml/src/ggml-rpc \
    $R/guest/main.cpp $R/guest/cpu_stub.cpp $R/guest/transport_guest.cpp $R/guest/ggml-rpc-sync.cpp $L/ggml/src/ggml-rpc/log.cpp \
    $R/build-guest/src/libllama.a $R/build-guest/ggml/src/libggml.a $R/build-guest/ggml/src/libggml-base.a \
    -lunwind -ldl -lwasi-emulated-signal -lwasi-emulated-mman -lwasi-emulated-process-clocks \
    -Wl,-z,stack-size=8388608 -o $R/guest/guest.wasm
  ls -la $R/guest/guest.wasm
fi

if [ "${1:-all}" = all ] || [ "$1" = host ]; then
  python3 $R/patches/make_host_rpc.py $L/ggml/src/ggml-rpc/ggml-rpc.cpp $R/host/ggml-rpc-host.cpp
  g++ -O2 -std=c++17 -DNDEBUG -I$WT/include -I$L/ggml/include -I$L/ggml/src -I$L/ggml/src/ggml-rpc \
    $R/host/main.cpp $R/host/transport_host.cpp $R/host/ggml-rpc-host.cpp $R/host/se_check.cpp $L/ggml/src/ggml-rpc/log.cpp \
    $R/build-host/ggml/src/libggml.a $R/build-host/ggml/src/libggml-cpu.a $R/build-host/ggml/src/libggml-base.a \
    $WT/lib/libwasmtime.a -fopenmp -lpthread -ldl -lm -o $R/host/host
  ls -la $R/host/host
fi

if [ "${1:-all}" = all ] || [ "$1" = native ]; then
  # The same test program (guest/main.cpp) built as an ordinary native program, for comparison.
  cmake --build $R/build-host -j6 --target llama >/dev/null
  NL="$R/build-host/src/libllama.a $R/build-host/ggml/src/libggml.a $R/build-host/ggml/src/libggml-cpu.a $R/build-host/ggml/src/libggml-base.a"
  g++ -O2 -std=c++17 -DNDEBUG -DSE_NATIVE -I$L/include -I$L/ggml/include -I$L/ggml/src $R/guest/main.cpp $NL \
    -fopenmp -lpthread -ldl -lm -o $R/eval/native_main
  # Native client talking to upstream's unmodified RPC server over TCP (numeric cross-check only).
  g++ -O2 -std=c++17 -DNDEBUG -I$L/include -I$L/ggml/include -I$L/ggml/src -I$L/ggml/src/ggml-rpc \
    $R/guest/main.cpp $R/guest/cpu_stub.cpp $L/ggml/src/ggml-rpc/ggml-rpc.cpp $L/ggml/src/ggml-rpc/transport.cpp $L/ggml/src/ggml-rpc/log.cpp \
    $NL -fopenmp -lpthread -ldl -lm -o $R/eval/native_rpc_main
  ls -la $R/eval/native_main $R/eval/native_rpc_main
fi

if [ "${1:-}" = vulkan ]; then
  # GPU (Vulkan) variants of the host and of the native baseline. Needs SPIRV-Headers (setup in toolchain/spirv-headers).
  cmake -S $L -B $R/build-host-vk -DCMAKE_PREFIX_PATH=$R/toolchain/spirv-headers -DCMAKE_CXX_FLAGS="-I$R/toolchain/spirv-headers/include" \
    -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DGGML_VULKAN=ON -DGGML_RPC=OFF -DLLAMA_BUILD_COMMON=OFF -DLLAMA_BUILD_TESTS=OFF \
    -DLLAMA_BUILD_TOOLS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_SERVER=OFF -DLLAMA_BUILD_APP=OFF -DLLAMA_OPENSSL=OFF >/dev/null
  cmake --build $R/build-host-vk -j6 --target ggml llama >/dev/null
  VK="$R/build-host-vk/ggml/src/libggml.a $R/build-host-vk/ggml/src/ggml-vulkan/libggml-vulkan.a $R/build-host-vk/ggml/src/libggml-cpu.a $R/build-host-vk/ggml/src/libggml-base.a"
  python3 $R/patches/make_host_rpc.py $L/ggml/src/ggml-rpc/ggml-rpc.cpp $R/host/ggml-rpc-host.cpp
  g++ -O2 -std=c++17 -DNDEBUG -I$WT/include -I$L/ggml/include -I$L/ggml/src -I$L/ggml/src/ggml-rpc \
    $R/host/main.cpp $R/host/transport_host.cpp $R/host/ggml-rpc-host.cpp $R/host/se_check.cpp $L/ggml/src/ggml-rpc/log.cpp \
    $VK $WT/lib/libwasmtime.a -lvulkan -fopenmp -lpthread -ldl -lm -o $R/host/host-vk
  g++ -O2 -std=c++17 -DNDEBUG -DSE_NATIVE -I$L/include -I$L/ggml/include -I$L/ggml/src $R/guest/main.cpp $R/build-host-vk/src/libllama.a $VK \
    -lvulkan -fopenmp -lpthread -ldl -lm -o $R/eval/native_main_vk
  ls -la $R/host/host-vk $R/eval/native_main_vk
fi

if [ "${1:-}" = asan ]; then
  # Host and maths library built with AddressSanitizer, for fuzzing the checker (eval/run_fuzz.sh).
  AS="-fsanitize=address,undefined -fno-sanitize=alignment -fsanitize-recover=address -fno-omit-frame-pointer -g"
  cmake -S $L -B $R/build-host-asan -DCMAKE_BUILD_TYPE=RelWithDebInfo -DBUILD_SHARED_LIBS=OFF -DGGML_RPC=OFF -DLLAMA_BUILD_COMMON=OFF \
    -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_TOOLS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_SERVER=OFF -DLLAMA_BUILD_APP=OFF -DLLAMA_OPENSSL=OFF \
    -DGGML_OPENMP=OFF -DCMAKE_C_FLAGS="$AS" -DCMAKE_CXX_FLAGS="$AS" >/dev/null
  cmake --build $R/build-host-asan -j6 --target ggml >/dev/null
  python3 $R/patches/make_host_rpc.py $L/ggml/src/ggml-rpc/ggml-rpc.cpp $R/host/ggml-rpc-host.cpp
  g++ -O1 -std=c++17 $AS -I$WT/include -I$L/ggml/include -I$L/ggml/src -I$L/ggml/src/ggml-rpc \
    $R/host/main.cpp $R/host/transport_host.cpp $R/host/ggml-rpc-host.cpp $R/host/se_check.cpp $L/ggml/src/ggml-rpc/log.cpp \
    $R/build-host-asan/ggml/src/libggml.a $R/build-host-asan/ggml/src/libggml-cpu.a $R/build-host-asan/ggml/src/libggml-base.a \
    $WT/lib/libwasmtime.a -lpthread -ldl -lm -o $R/host/host-asan
  ls -la $R/host/host-asan
fi
