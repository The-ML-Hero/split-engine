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

## Results so far

Measured on one laptop (AMD Ryzen 7 5800H). Raw data and scripts are in `eval/`; see `PLAN.md` for the dated log.

| Question | Result |
|---|---|
| Same output? | Logits equal to 6 printed decimals and identical text on 7 models from 5 families (Qwen2.5 0.5B/1.5B/3B, SmolLM2, Gemma 3, Llama 3.2, Phi-3.5) |
| Speed | Generation within about 2% of the unmodified engine on 0.5B, 1.5B and 3B models (12 alternating runs each) |
| What must the host allow? | 15 of ggml's 102 operations cover all 7 models |
| Checker cost | About 150 to 290 microseconds per token |
| Malformed graphs | Same mutations with and without the checker, each in its own process, under AddressSanitizer: without the checker some crash the host or cause memory errors; with it, none so far (campaign in progress, `eval/fuzz2_summary.json`) |
| Memory | About 200 MB more than the unmodified engine with the same kernels; sandbox itself 85 to 110 MB |

The fuzzer found two bugs in the checker itself (unbounded recursion on cyclic graphs, an out-of-range table read while
formatting an error). Both are fixed and covered by the campaign.

## Layout

| Path | Contents |
|---|---|
| `guest/` | Sandboxed side: test program, pipe transport, kernel-less CPU stub device, benign access self-test |
| `host/` | Trusted side: Wasmtime embedding, in-process pipe, graph checker (`se_check.cpp`) |
| `patches/` | Scripts that patch upstream llama.cpp and generate the guest and host copies of its RPC code |
| `eval/` | Benchmarks, operation census, fuzzers, raw results (never edited), analysis scripts |
| `paper/` | Paper (`paper.pdf`, source in `latex/`: `python3 mkfigs_paper.py && cd latex && tectonic paper.tex`), draft, design notes, progress report |
| `docs/background/` | Literature survey that led to this direction |
| `PLAN.md` | Milestones, stop conditions, dated log, known gaps |

## Reproducing

Linux x86-64; use a checkout path without spaces.

```
./setup.sh                 # pinned llama.cpp + patches, wasi-sdk 34, Wasmtime 50.0.1, models
./build.sh                 # native maths library, Wasm guest, host, comparison programs
./demo.sh "Explain what WebAssembly is in one sentence."
eval/run_suite.sh && python3 eval/analyze_suite1.py           # speed
./build.sh asan && eval/run_fuzz_fork.sh && python3 eval/analyze_fuzz.py   # checker fuzzing
```

Pinned versions: llama.cpp `54cde7106a6b4013a053f13bb4a5d91683e7338d`, wasi-sdk 34, Wasmtime 50.0.1.

## Licence and citation

MIT (see `LICENSE`). To cite, see `CITATION.cff`.
