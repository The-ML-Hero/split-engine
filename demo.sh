#!/usr/bin/env bash
# One-command demo of the split engine. Usage: ./demo.sh "your question" [model]
R="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; MD="${SE_MODELS:-$R/models}"
Q="${1:-Explain what WebAssembly is in one sentence.}"
M="${2:-qwen2.5-1.5b-instruct-q4_k_m}"
P="<|im_start|>system
You are a helpful assistant.<|im_end|>
<|im_start|>user
$Q<|im_end|>
<|im_start|>assistant
"
echo "=== 1. Everything the sandboxed engine can call outside itself"
python3 $R/eval/list_imports.py $R/guest/guest.wasm | fold -s -w 110
echo
echo "=== 2. What code inside the sandbox may access"
$R/host/host $R/guest/selftest.wasm "$MD" /models/$M.gguf 2>/dev/null
echo
echo "=== 3. Question answered by the split engine (logic in Wasm sandbox, maths native)"
echo "Model: $M"
echo "Q: $Q"
S=$($R/host/host $R/guest/guest.wasm "$MD" /models/$M.gguf "$P" 120 1 2>/dev/null)
echo "A:$(echo "$S" | sed -n 's/^OUTPUT://p')"
echo
echo "=== 4. Same question, same program built the normal way (no sandbox)"
# SE_NOEXTRA=1 turns off a CPU-only weight repacking step so both builds run the same maths kernels.
N=$(SE_NOEXTRA=1 $R/eval/native_main "$MD/$M.gguf" "$P" 120 1 2>/dev/null)
echo "A:$(echo "$N" | sed -n 's/^OUTPUT://p')"
if [ "$(echo "$S" | sed -n 's/^OUTPUT://p')" = "$(echo "$N" | sed -n 's/^OUTPUT://p')" ]; then echo "Answers are identical, token for token."; else echo "Answers DIFFER."; fi
echo
sp=$(echo "$S" | grep -o 'gen_tps=[0-9.]*' | cut -d= -f2); na=$(echo "$N" | grep -o 'gen_tps=[0-9.]*' | cut -d= -f2)
echo "=== 5. Speed in this run (tokens per second; a single run is noisy)"
echo "split engine: $sp    normal engine: $na"
