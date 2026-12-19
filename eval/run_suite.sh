#!/usr/bin/env bash
# Benchmark suite 1 (10 Nov 2026). Appends raw lines to eval/suite1_raw.txt. Never edit that file.
# Part A: three models, 8 threads, modes native / native_same / split, alternating, ROUNDS rounds.
# Part B: thread sweep on the 1.5B model (1 and 4 threads), native_same vs split.
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; MD="${SE_MODELS:-$R/models}"; P="The quick brown fox jumps over the lazy dog. "
OUT=$R/eval/suite1_raw.txt; META=$R/eval/suite1_meta.txt
{ echo "started $(date -Is)"; uname -r; grep -m1 "model name" /proc/cpuinfo; uptime; free -m | sed -n 2,3p
  echo "llama.cpp $(git -C $R/llama.cpp log -1 --format=%h)"; $R/toolchain/wasmtime-v50.0.1-x86_64-linux/wasmtime --version
  cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null
  echo "background processes by CPU:"; ps -eo pcpu,comm --sort=-pcpu | head -8; } > $META
run() { # model mode threads round
  local M=$1 mode=$2 T=$3 round=$4 line hostline
  case $mode in
    native)      line=$(SE_THREADS=$T $R/eval/native_main "$MD/$M.gguf" "$P" 96 25 2>/dev/null | grep RESULT) ;;
    native_same) line=$(SE_NOEXTRA=1 SE_THREADS=$T $R/eval/native_main "$MD/$M.gguf" "$P" 96 25 2>/dev/null | grep RESULT) ;;
    split)       local all; all=$(SE_THREADS=$T $R/host/host $R/guest/guest.wasm "$MD" /models/$M.gguf "$P" 96 25 2>&1 | grep -E "^RESULT|^host: wasm")
                 line=$(echo "$all" | grep RESULT); hostline=$(echo "$all" | grep "^host: wasm") ;;
  esac
  echo "$(date +%T) model=$M mode=$mode threads=$T round=$round $line $hostline" >> $OUT
}
for round in $(seq 1 ${ROUNDS:-12}); do
  for M in qwen2.5-0.5b-instruct-q4_k_m qwen2.5-1.5b-instruct-q4_k_m qwen2.5-3b-instruct-q4_k_m; do
    for mode in native native_same split; do run $M $mode 8 $round; done
  done
done
for round in $(seq 1 ${SWEEP_ROUNDS:-5}); do
  for T in 4 1; do for mode in native_same split; do run qwen2.5-1.5b-instruct-q4_k_m $mode $T $round; done; done
done
{ echo "finished $(date -Is)"; uptime; } >> $META
echo finished
