#!/usr/bin/env bash
# M4b: like-for-like speed comparison. Three modes, alternating, raw lines appended to eval/m4b_raw.txt.
#   native        default engine (with CPU weight repacking)
#   native_same   default engine with repacking off, so it runs the same kernels as the split engine
#   split         logic in Wasm sandbox, maths on host
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; MD="${SE_MODELS:-$R/models}"; P="The quick brown fox jumps over the lazy dog. "
OUT=$R/eval/m4b_raw.txt
for round in $(seq 1 ${ROUNDS:-10}); do
  for M in qwen2.5-0.5b-instruct-q4_k_m qwen2.5-1.5b-instruct-q4_k_m; do
    echo "$M native round=$round $($R/eval/native_main "$MD/$M.gguf" "$P" 96 25 2>/dev/null | grep RESULT)" >> $OUT
    echo "$M native_same round=$round $(SE_NOEXTRA=1 $R/eval/native_main "$MD/$M.gguf" "$P" 96 25 2>/dev/null | grep RESULT)" >> $OUT
    echo "$M split round=$round $($R/host/host $R/guest/guest.wasm "$MD" /models/$M.gguf "$P" 96 25 2>/dev/null | grep RESULT)" >> $OUT
  done
done
echo finished
