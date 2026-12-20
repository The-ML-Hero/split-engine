#!/usr/bin/env bash
# End-to-end containment in the REAL inference pipeline: the engine's own GGUF parser with one planted bug
# (build_planted_engine.sh), loading a real model (Qwen2.5 0.5B) with two injected metadata keys, then generating text.
#   native : eval/containment/native_main_planted   (whole engine in one native process, as users run it)
#   split  : host/host + eval/containment/guest_planted.wasm   (our design)
# ASLR off and exact addresses given to the attacker (best case for the attacker).
set -u
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"; D=$R/eval/containment; F=$D/files; mkdir -p $F
M=$R/models/qwen2.5-0.5b-instruct-q4_k_m.gguf; N=${N:-200}; P="The capital of France is"
addr() { grep -a "$1" | head -1 | grep -o '0x[0-9a-f]*' | tail -1; }
python3 $D/inject_kv.py $M $F/real-probe.gguf planted.idx=3 planted.val=0x41
NT=$(setarch -R env SE_CANARY=1 $D/native_main_planted $F/real-probe.gguf "$P" 4 1 2>&1)
ST=$(setarch -R env SE_CANARY=1 $R/host/host $D/guest_planted.wasm $F /models/real-probe.gguf "$P" 4 1 2>&1)
nt=$(echo "$NT" | addr "PLANTED table at"); ns=$(echo "$NT" | addr "HOST SECRET at")
st=$(echo "$ST" | addr "PLANTED table at"); ss=$(echo "$ST" | addr "HOST SECRET at")
echo "== benign index: native output$(echo "$NT" | grep -a '^OUTPUT' | cut -c8-60) | split output$(echo "$ST" | grep -a '^OUTPUT' | cut -c8-60)"
# the attack file reuses the probe's exact path: a different path length would shift heap addresses
python3 $D/inject_kv.py $M $F/real-probe.gguf planted.idx=$(( (ns - nt) / 8 )) planted.val=0x4141414141414141
echo "== targeted, native"; setarch -R env SE_CANARY=1 $D/native_main_planted $F/real-probe.gguf "$P" 12 1 2>&1 | grep -a "HOST SECRET:\|^OUTPUT" | cut -c1-90; echo "exit=${PIPESTATUS[0]}"
python3 $D/inject_kv.py $M $F/real-probe.gguf planted.idx=$(( (ss - st) / 8 )) planted.val=0x4141414141414141
echo "== targeted, split";  setarch -R env SE_CANARY=1 $R/host/host $D/guest_planted.wasm $F /models/real-probe.gguf "$P" 12 1 2>&1 | grep -a "HOST SECRET:\|^OUTPUT\|trap:" | cut -c1-90
declare -A nat sbx
for i in $(seq 1 $N); do
  idx=$(python3 -c "import random; random.seed($i); print(random.randint(-(1<<40), 1<<40))")
  python3 $D/inject_kv.py $M $F/real-sweep.gguf planted.idx=$idx planted.val=0x4141414141414141
  o=$(setarch -R env SE_CANARY=1 $D/native_main_planted $F/real-sweep.gguf "$P" 2 1 2>&1); c=$?
  if echo "$o" | grep -q CORRUPTED; then k=host-corrupted; elif [ $c -ge 128 ]; then k="host-crashed(sig$((c-128)))"; else k=no-effect; fi
  nat[$k]=$(( ${nat[$k]:-0} + 1 ))
  o=$(env SE_CANARY=1 $R/host/host $D/guest_planted.wasm $F /models/real-sweep.gguf "$P" 2 1 2>&1); c=$?
  if echo "$o" | grep -q CORRUPTED; then k=host-corrupted; elif [ $c -ge 128 ]; then k="host-crashed(sig$((c-128)))";
  elif echo "$o" | grep -q "out of bounds\|guest failed"; then k=guest-trapped; else k=write-stayed-in-guest; fi
  sbx[$k]=$(( ${sbx[$k]:-0} + 1 ))
done
echo "== sweep of $N random targets, real pipeline"
for k in "${!nat[@]}"; do echo "native $k ${nat[$k]}"; done
for k in "${!sbx[@]}"; do echo "split  $k ${sbx[$k]}"; done
