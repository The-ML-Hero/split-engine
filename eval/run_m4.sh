#!/usr/bin/env bash
# M4: same program, native vs split, alternating runs. Appends raw RESULT lines to eval/m4_raw.txt.
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; MD="${SE_MODELS:-$R/models}"; P="The quick brown fox jumps over the lazy dog. "
OUT=$R/eval/m4_raw.txt
for round in $(seq 1 ${ROUNDS:-5}); do
  for M in qwen2.5-0.5b-instruct-q4_k_m qwen2.5-1.5b-instruct-q4_k_m; do
    n=$($R/eval/native_main "$MD/$M.gguf" "$P" 96 25 2>/dev/null | grep RESULT)
    echo "$(date +%T) $M native round=$round $n" >> $OUT
    s=$($R/host/host $R/guest/guest.wasm "$MD" /models/$M.gguf "$P" 96 25 2>/dev/null | grep RESULT)
    echo "$(date +%T) $M split round=$round $s" >> $OUT
  done
done
