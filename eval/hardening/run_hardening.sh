#!/usr/bin/env bash
# R1 and R8 checks (20 Dec 2026).
#  R1: scan every byte the guest receives for 8-byte values that point into any host memory mapping (/proc/self/maps),
#      with the pre-R1 host (built from the 20 Dec morning sources, commit a304551) and the current host.
#  R8: a compromised guest (guest/attack_r8.wasm) tries to overwrite the output-norm weights, by a plain tensor write and
#      by a graph whose SCALE node writes over the weights; with R8 on and off.
set -u
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"; M=/models/qwen2.5-0.5b-instruct-q4_k_m.gguf
OLD=${OLD_HOST:-}
echo "== R1 address audit (8 generated tokens)"
[ -n "$OLD" ] && echo "pre-R1 host: $(SE_ADDR_AUDIT=1 $OLD $R/guest/guest.wasm $R/models $M "The capital of France is" 8 1 2>&1 | grep -a addr-audit | tail -1)"
echo "current host: $(SE_ADDR_AUDIT=1 $R/host/host $R/guest/guest.wasm $R/models $M "The capital of France is" 8 1 2>&1 | grep -a addr-audit | tail -1)"
for mode in set graph; do
  echo "== R8 attack: $mode, R8 on";  $R/host/host $R/guest/attack_r8.wasm $R/models $M $mode 2>&1 | grep -a "RESULT\|se_check\|guest failed" | cut -c1-120
  echo "== R8 attack: $mode, R8 off"; SE_NO_R8=1 $R/host/host $R/guest/attack_r8.wasm $R/models $M $mode 2>&1 | grep -a "RESULT\|se_check\|guest failed" | cut -c1-120
done
