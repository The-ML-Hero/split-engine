#!/usr/bin/env bash
# Line counts (wc -l) of the code the paper names, at the pinned upstream commit 54cde71 (before our patches).
set -euo pipefail
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; G="git -C $R/llama.cpp"; C=54cde71
count() { local n=0; for f in $($G ls-tree -r --name-only $C -- "$@" | grep -E '\.(c|cc|cpp|h|hpp)$'); do n=$((n + $($G show $C:$f | wc -l))); done; echo $n; }
echo "GGUF parser (ggml/src/gguf.cpp)                         $(count ggml/src/gguf.cpp)"
echo "Model loader (src/llama-model-loader.*)                 $(count src/llama-model-loader.cpp src/llama-model-loader.h)"
echo "Vocabulary and tokenizer (src/llama-vocab.*, unicode*)  $(count src/llama-vocab.cpp src/llama-vocab.h src/unicode.cpp src/unicode.h src/unicode-data.cpp src/unicode-data.h)"
echo "Sampling and grammar (src/llama-sampler.*, grammar.*)   $(count src/llama-sampler.cpp src/llama-sampler.h src/llama-grammar.cpp src/llama-grammar.h)"
echo "Chat templates (src/llama-chat.*)                       $(count src/llama-chat.cpp src/llama-chat.h)"
echo "All of libllama (src/, compiled into the guest)         $(count src)"
echo "CPU kernel backend (ggml/src/ggml-cpu/, all arches)     $(count ggml/src/ggml-cpu)"
echo "CPU kernel backend, x86 build (excl. other arch/)       $($G ls-tree -r --name-only $C -- ggml/src/ggml-cpu | grep -E '\.(c|cc|cpp|h|hpp)$' | grep -v -E '/arch/(arm|loongarch|powerpc|riscv|s390|wasm)/|kleidiai|spacemit|amx' | while read f; do $G show $C:$f | wc -l; done | awk "{s+=\$1} END {print s}")"
