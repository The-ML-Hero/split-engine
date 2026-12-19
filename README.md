# Split engine: sandboxing the cold path of local LLM inference

Research prototype (work in progress). Local LLM apps load model files downloaded from public hubs with the full
rights of the user, and the code that reads those files has a record of memory-safety bugs. This prototype splits
[llama.cpp](https://github.com/ggml-org/llama.cpp) in two:

- **Sandboxed (WebAssembly, Wasmtime):** model file parsing, vocabulary and tokenizer, sampling, KV-cache bookkeeping
  and graph construction.
- **Trusted (native):** tensor maths kernels, plus the host that runs them.

The sandbox has no maths kernels and no direct file access beyond the model folder. It never holds the model
weights: it names byte ranges of the model file and the host reads them after checking the range.

## Status

| Done | Not done |
|---|---|
| Engine logic compiles to Wasm and generates text with all maths on the host | Hardened host interface (the host still uses upstream RPC request handling, which is not safe against a malicious guest) |
| Output identical to the unmodified engine (same kernels) | Containment tests against real malicious model files |
| Generation speed within about 2% of the unmodified engine on 0.5B, 1.5B and 3B models (one laptop) | Process-sandbox, container and whole-engine-in-Wasm baselines |
| Weights read by the host; sandbox memory 85 to 110 MB for 0.5 to 2.1 GB models | Other devices (lab PCs, ARM board, GPU) |

**Do not use this to run untrusted models yet.** See `PLAN.md` for the milestone log and `paper/` for the draft.

## Layout

| Path | Contents |
|---|---|
| `guest/` | Sandboxed side: test program, pipe transport, kernel-less CPU stub device, benign access self-test |
| `host/` | Trusted side: Wasmtime embedding and in-process pipe |
| `patches/` | Scripts that patch upstream llama.cpp (applied by `setup.sh`) and generate the guest and host copies of its RPC code |
| `eval/` | Benchmark scripts, raw results (never edited), analysis, import listing |
| `paper/` | Draft, interface design notes, figure script and figures |
| `PLAN.md` | Milestones, stop conditions, dated log, known gaps |
| `docs/background/` | Literature survey and research notes that led to this direction (November 2026) |

## Reproducing

Linux x86-64. Use a checkout path without spaces.

```
./setup.sh          # pinned llama.cpp + patches, wasi-sdk 34, Wasmtime 50.0.1, three Qwen2.5 GGUF models
./build.sh          # native maths library, Wasm guest, host, native comparison programs
./demo.sh "Explain what WebAssembly is in one sentence."
ROUNDS=12 SWEEP_ROUNDS=5 eval/run_suite.sh && python3 eval/analyze_suite1.py
```

Pinned versions: llama.cpp `54cde7106a6b4013a053f13bb4a5d91683e7338d`, wasi-sdk 34, Wasmtime 50.0.1.
