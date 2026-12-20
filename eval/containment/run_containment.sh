#!/usr/bin/env bash
# Planted-bug containment test. Same loader source, same crafted files, native vs sandboxed.
# ASLR is disabled (setarch -R) so the attacker can be given exact addresses: the most favourable case for the attacker.
set -u
R="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"; D=$R/eval/containment; F=$D/files; mkdir -p $F
N=${N:-1000}
addr() { grep -a "$1" | head -1 | grep -o '0x[0-9a-f]*' | tail -1; }
# 1. Targeted: the attacker is told where the host secret is.
python3 $D/craft.py $F/probe.gguf 16 3 0x41
NT=$(setarch -R $D/planted_native $F/probe.gguf); nt=$(echo "$NT" | addr "table at"); ns=$(echo "$NT" | addr "secret at")
python3 $D/craft.py $F/attack_native.gguf 16 $(( (ns - nt) / 8 )) 0x4141414141414141
echo "== targeted, native";  setarch -R $D/planted_native $F/attack_native.gguf | grep -a "HOST SECRET"; echo "exit=$?"
ST=$(setarch -R env SE_CANARY=1 $R/host/host $D/planted.wasm $F /models/probe.gguf 2>&1); st=$(echo "$ST" | addr "table at"); ss=$(echo "$ST" | addr "HOST SECRET at")
python3 $D/craft.py $F/attack_sandbox.gguf 16 $(( (ss - st) / 8 )) 0x4141414141414141
echo "== targeted, sandbox"; setarch -R env SE_CANARY=1 $R/host/host $D/planted.wasm $F /models/attack_sandbox.gguf 2>&1 | grep -a "HOST SECRET:\|guest failed\|trap" | head -3
# 2. Sweep: N random write targets (index uniform over +-2^40 slots), each a fresh file and a fresh run.
declare -A nat sbx
for i in $(seq 1 $N); do
  idx=$(python3 -c "import random; random.seed($i); print(random.randint(-(1<<40), 1<<40))")
  python3 $D/craft.py $F/sweep.gguf 16 $idx 0x4141414141414141
  o=$(setarch -R $D/planted_native $F/sweep.gguf 2>&1); c=$?
  if echo "$o" | grep -q CORRUPTED; then k=host-corrupted; elif [ $c -ge 128 ]; then k="host-crashed(sig$((c-128)))"; else k=no-effect; fi
  nat[$k]=$(( ${nat[$k]:-0} + 1 ))
  o=$(env SE_CANARY=1 $R/host/host $D/planted.wasm $F /models/sweep.gguf 2>&1); c=$?
  if echo "$o" | grep -q "CORRUPTED"; then k=host-corrupted; elif [ $c -ge 128 ]; then k="host-crashed(sig$((c-128)))";
  elif echo "$o" | grep -q "out of bounds\|guest failed"; then k=guest-trapped; else k=write-stayed-in-guest; fi
  sbx[$k]=$(( ${sbx[$k]:-0} + 1 ))
done
echo "== sweep of $N random targets"
for k in "${!nat[@]}"; do echo "native  $k ${nat[$k]}"; done
for k in "${!sbx[@]}"; do echo "sandbox $k ${sbx[$k]}"; done
