#!/usr/bin/env bash
# Fuzz comparison (M5): the same malformed graphs, with and without the host checker. Every malformed graph runs in its
# own child process (SE_FUZZ_FORK) under AddressSanitizer and UBSan (alignment excluded), so each gets its own outcome:
# upstream-refused, checker-refused, ran, memory-error, abort (GGML_ASSERT), segfault.
# Logs: eval/fuzz2/. One line per outcome: "[fuzz-outcome] <outcome> | <field> | tensor <i> '<name>' op <op>".
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; MD="${SE_MODELS:-$R/models}"
OUT=$R/eval/${FUZZDIR:-fuzz2}; mkdir -p $OUT
export ASAN_OPTIONS=detect_leaks=0:exitcode=99 UBSAN_OPTIONS=suppressions=$R/eval/ubsan.supp
for seed in ${SEED_LIST:-$(seq 1 ${SEEDS:-3})}; do
  for M in ${MODELS:-smollm2-360m-instruct-q8_0 qwen2.5-0.5b-instruct-q4_k_m gemma-3-1b-it-Q4_K_M}; do
    for mode in ${MODES:-check nocheck}; do
      E="SE_X=1"; [ $mode = nocheck ] && E="SE_NOCHECK=1"
      env $E SE_THREADS=1 SE_FUZZ_FORK=1 SE_FUZZ=${FUZZ:-300} SE_FUZZ_SEED=$seed timeout 7200 \
        $R/host/host-asan $R/guest/guest.wasm "$MD" /models/$M.gguf "The capital of France is" 2 1 > $OUT/$M-$mode-seed$seed.log 2>&1
      echo "$(date +%T) $M $mode seed=$seed exit=$?" >> $OUT/progress.txt
    done
  done
done
echo finished
