# Split engine: sandboxing the model-file logic of local LLM inference

Local LLM apps (Ollama, LM Studio, Jan) run the [llama.cpp](https://github.com/ggml-org/llama.cpp) engine, which reads
model files downloaded from public hubs with the full rights of the user. The code that reads those files has a record
of memory-safety vulnerabilities: of llama.cpp's 13 published security advisories, 8 are in model loading, vocabulary
and tokenizer code, 4 in its remote-compute interface, 1 in its web server, and **none in the maths kernels**.

This project splits the engine along that line:

- **Sandboxed (WebAssembly, Wasmtime):** model-file parsing, vocabulary and tokenizer, sampling, KV-cache bookkeeping
  and graph construction. No maths kernels; file access limited to the model folder, read-only.
- **Trusted (native):** the tensor maths kernels, plus a **checker** that validates every compute graph the sandbox
  submits before it runs. Model weights never enter the sandbox: it names byte ranges of the model file, and the host
  checks and reads them.

> **Status: research prototype.** The graph checker is built and fuzzed; other host commands, host-address hiding and
> tests with real malicious model files are still in progress. Do not rely on it to run untrusted models yet.

## Results

Measured on one laptop (AMD Ryzen 7 5800H, RTX 3060 Laptop GPU). Raw data and scripts are in `eval/`; see `PLAN.md` for the
dated log and `paper/paper.pdf` for the write-up.

| Question | Result |
|---|---|
| Same output? | Identical text on 7 models from 5 families on CPU (logits equal to 6 decimals), and on 3 models on the GPU |
| Speed (`eval/bench2/`) | CPU (20 rounds): 2.7-3.7% slower on 0.5B/1.5B, 5.8% faster on 3B (unexplained). GPU (6 rounds): 5.6-8.5% slower |
| vs a process split | llama.cpp's own RPC split, end to end: about 8% slower than native on CPU (0.5B/1.5B), 8.4-13.7% on GPU; private memory per loaded tenant 51-55 MB vs 34-36 MB for a Wasm guest |
| Interface fuzzing (`eval/fuzz3_summary.json`) | 827 of 5,400 malformed graphs unsafe without the checker, 0 with it |
| R1 / R8 (`eval/hardening/`) | Host pointers seen by the guest 6 -> 0; two weight-overwrite attacks: 896/896 values overwritten -> both refused |
| Containment (`eval/containment/`) | Bug planted in llama.cpp's own GGUF parser, full engine, real model: native overwrites a host secret and still answers correctly; sandboxed it traps. 200 random targets: 200 native host crashes, 0 host crashes or corruption sandboxed |
| Allow-list | 14 of ggml's 102 operations (plus graph inputs) cover all 7 models |
| Checker cost | 0.10-0.15 ms per graph on CPU, about 0.05 ms on GPU |
| Memory | Sandbox 34-36 MB resident (85-110 MB reserved) regardless of model size; whole process about 210-220 MB more than native on CPU |

The fuzzer found six flaws in earlier versions of the checker; all are fixed. `eval/containment/planted.cpp` is a deliberately
vulnerable test program used only to measure containment; it is not part of the engine.

## Layout

| Path | Contents |
|---|---|
| `guest/` | Sandboxed side: test program, pipe transport, kernel-less CPU stub device, benign access self-test |
| `host/` | Trusted side: Wasmtime embedding, in-process pipe, graph checker (`se_check.cpp`) |
| `patches/` | Scripts that patch upstream llama.cpp and generate the guest and host copies of its RPC code |
| `eval/` | Benchmarks, operation census, fuzzers, raw results (never edited), analysis scripts |
| `paper/` | Paper: ACM version `paper.pdf` (source `latex/`) and IEEE version `paper-ieee.pdf` (source `ieee/`, same figures). Build: `python3 mkfigs_paper.py && cd latex && tectonic paper.tex` |
| `docs/background/` | Literature survey that led to this direction |
| `PLAN.md` | Milestones, stop conditions, dated log, known gaps |

## Reproducing

Linux x86-64; use a checkout path without spaces.

```
./setup.sh                 # pinned llama.cpp + patches, wasi-sdk 34, Wasmtime 50.0.1, models
./build.sh                 # native maths library, Wasm guest, host, comparison programs
./demo.sh "Explain what WebAssembly is in one sentence."
eval/run_suite.sh && python3 eval/analyze_suite1.py           # speed
./build.sh asan && FUZZDIR=fuzz3 eval/run_fuzz_fork.sh && python3 eval/analyze_fuzz3.py eval/fuzz3   # checker fuzzing
./build.sh vulkan && python3 eval/bench2/bench2.py eval/bench2/bench2.json 6   # CPU/GPU, native vs Wasm split vs process split
eval/hardening/run_hardening.sh && eval/containment/run_containment.sh         # R1/R8 and planted-bug containment
```

Pinned versions: llama.cpp `54cde7106a6b4013a053f13bb4a5d91683e7338d`, wasi-sdk 34, Wasmtime 50.0.1.

## Licence and citation

MIT (see `LICENSE`). To cite, see `CITATION.cff`.
