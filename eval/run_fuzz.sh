#!/usr/bin/env bash
# Fuzz campaign for the host checker (M5). Each session replays the first graph the guest submits FUZZ times with one
# field of one tensor description changed, under AddressSanitizer and UndefinedBehaviorSanitizer (alignment excluded:
# upstream parses graph messages from unaligned buffers). Raw logs: eval/fuzz/. Summary lines: eval/fuzz_raw.txt.
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; MD="${SE_MODELS:-$R/models}"
mkdir -p $R/eval/fuzz
export ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=suppressions=$R/eval/ubsan.supp:print_stacktrace=1
for seed in $(seq 1 ${SEEDS:-5}); do
  for M in ${MODELS:-qwen2.5-0.5b-instruct-q4_k_m smollm2-360m-instruct-q8_0 gemma-3-1b-it-Q4_K_M Llama-3.2-1B-Instruct-Q4_K_M}; do
    log=$R/eval/fuzz/$M-seed$seed.log
    SE_FUZZ=${FUZZ:-400} SE_FUZZ_SEED=$seed timeout 3600 $R/host/host-asan $R/guest/guest.wasm "$MD" /models/$M.gguf "The capital of France is" 2 1 > $log 2>&1
    echo "$(date +%T) model=$M seed=$seed exit=$? asan_errors=$(grep -c 'ERROR: AddressSanitizer' $log) ubsan=$(grep -c 'runtime error' $log) asserts=$(grep -c 'GGML_ASSERT' $log) $(grep -o 'host: fuzz.*' $log)" >> $R/eval/fuzz_raw.txt
  done
done
echo finished
