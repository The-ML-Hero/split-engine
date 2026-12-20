# Split engine: project plan and log

Started 10 Nov 2026. Goal: a paper showing that an LLM inference engine can be split so that all
model-dependent logic runs in a Wasm sandbox and only a small checked tensor executor plus native maths
kernels is trusted, at close to native speed.

## Layout

- `toolchain/`  wasi-sdk 34, Wasmtime 50.0.1 (CLI and C API). Downloaded, not modified.
- `llama.cpp/`  upstream source at a pinned commit, with our patches kept as separate files in `patches/`.
- `guest/`      the sandboxed side: llama.cpp logic plus our "host" ggml backend, compiled to Wasm.
- `host/`       the trusted side: Wasmtime embedding, request checker, native ggml backends.
- `eval/`       benchmark scripts and raw results. Never edit raw results.
- `paper/`      draft.
- Pilot results and the advisory snapshot: `eval/pilot/`.

## Design in one paragraph

The guest runs GGUF parsing, vocabulary and tokenizer, chat templates, sampling and graph construction.
It has no maths kernels. A small ggml backend in the guest forwards buffer allocation, tensor reads and
writes, and graph computation to the host through imported functions. The host validates every request
(buffer handles, offsets, shapes, operation types and parameters) and then runs the graph on a native ggml
backend (CPU first, GPU later). Model weights are mapped read-only by the host; the guest names tensors by
file offset and never copies weights into its own memory.

## Milestones

| # | Milestone | Pass condition | Status |
|---|---|---|---|
| M1 | Toolchain | C++ with exceptions and mutexes compiles to Wasm and runs in Wasmtime | **done 10 Nov** |
| M2 | Guest build | ggml-base and libllama compile to Wasm without the CPU backend | **done 10 Nov** |
| M3 | First token | Guest generates text with all graph compute on the host | **done 10 Nov** |
| M4 | Speed | In-process split within 10% of native generation speed on 0.5B and 1.5B models | **pass 10 Nov** on one laptop (suite 1); repeat on other machines |
| M5 | Checker | Host rejects malformed requests; replays of the 4 RPC advisories are blocked | **done for graphs 19 Dec**: 0 unsafe of 4,812 fuzzed, vs 827 of 5,400 without; other commands and R1 open |
| M6 | Containment | Public proof-of-concept files for old GGUF bugs are contained by the sandbox | **started 19 Dec**: architecture + one re-injection demo (host survived); working exploits deliberately not built |
| M7 | Baselines | Process sandbox, container, whole-engine-in-Wasm measured on the same workloads | **done 20 Dec**: boundary, startup, per-instance density, and whole-engine-in-Wasm all measured (`eval/baselines/`) |
| M8 | Devices | Lab PCs, Raspberry Pi, laptop GPU | pending |

Stop conditions: M2 not reached after two weeks of effort, or M4 worse than 10%.

## Open questions for the paper

- Why Wasm and not a process sandbox? The pilot showed a separate process costs 0 to 7%. Must be compared fairly (M7).
- What does a compromised guest still control? Its own outputs. State this in the threat model.

## Log

- 10 Nov: pilot done (see `../wsplit-pilot/PILOT-RESULTS.md`). Toolchain download started.
- 10 Nov: M1 done. wasi-sdk 34 target wasm32-wasip1 with `-fwasm-exceptions -mllvm -wasm-use-legacy-eh=false -lunwind`; Wasmtime needs exceptions enabled.
- 10 Nov: M2 done. libllama, ggml-base, ggml compile to Wasm with `-DGGML_CPU=OFF` and WASI emulation defines. One source patch
  (chunked file reads under WASI, `patches/apply_llama_patches.py`).
- 10 Nov: M3 done. Prototype reuses upstream's RPC client in the guest (made synchronous and 32-bit clean by
  `patches/make_guest_rpc.py`) and upstream's RPC server on the host, joined by an in-process byte pipe
  (`guest/transport_guest.cpp`, `host/transport_host.cpp`). The guest has a CPU-type stub device with no kernels (`guest/cpu_stub.cpp`).
  Issues found and fixed: size_t and raw host addresses on the wire (guest is 32-bit), graph node ids copied as 8 bytes from
  4-byte pointers, reconnects needing connect/close events, input embedding table defaulting to the CPU device.
- 10 Nov: M4 preliminary. Same test program (`guest/main.cpp`) built natively (`eval/native_main`) and as the Wasm guest; 9 alternating
  rounds, 251-token prompt, 96 generated tokens, greedy sampling, 8 threads. Raw data: `eval/m4_raw.txt`.
  Median generation speed: 0.5B 79.61 native vs 78.56 split (-1.3%); 1.5B 35.66 vs 34.87 (-2.2%).
  Prompt speed not slower (0.5B +1.6%; 1.5B +16.1%, unexplained, do not claim). Load time is slower (0.27 s vs 0.80 s; 0.75 s vs 1.32 s)
  because weights still pass through the sandbox.
- 10 Nov: demo (`demo.sh`), benign sandbox access self-test (`guest/selftest.cpp`: 8 of 8 checks as intended) and import listing
  (`eval/list_imports.py`: the guest imports 23 functions, 19 WASI and 4 of ours).
- 10 Nov: correctness check. Split and default native outputs differed. Cause found: the default native CPU path repacks weights
  (`use_extra_bufts`), the offloaded path does not. With repacking off (`SE_NOEXTRA=1`), native logits equal split logits to all 6 printed
  decimals on both models, and unmodified upstream RPC (64-bit client over TCP, `eval/native_rpc_main`) gives the same values as the split.
  Consequence: the M4 speed comparison was split without repacking vs native with repacking. Add a native-without-repacking baseline.
- 10 Nov: M4b like-for-like speed, 10 alternating rounds (`eval/run_m4b.sh`, raw `eval/m4b_raw.txt`). Median generation tokens/s:
  0.5B native 79.03, native without repacking 79.72, split 77.98 (split -2.2% vs same kernels); 1.5B 34.97, 35.40, 34.44 (-2.7%).
  Prompt: split +1.9% (0.5B) and -1.8% (1.5B) vs same kernels. The earlier unexplained +16% prompt result is explained: repacking makes
  the default native build slower on 1.5B prompts (171.5 vs 200.3). Laptop still noisy.
- 10 Nov: host-side weight reading. New command SET_TENSOR_FILE: the guest names a byte range of the model file, the host (which opened
  the file itself) checks it against file size, tensor size and buffer bounds and reads it. Generated host copy: `patches/make_host_rpc.py`;
  loader patch in `patches/apply_llama_patches.py`. Single run each: logits identical to before; bytes sent by the guest 486.5 MB -> 1.0 MB
  (0.5B) and 1112.5 MB -> 1.0 MB (1.5B); guest memory high-water 187.5 -> 85.4 MB and 234.3 -> 94.8 MB; load 1.02 -> 0.68 s and 1.88 -> 1.13 s.
  `SE_NO_HOSTREAD=1` restores the old path.
- 10 Nov: added Qwen2.5 3B; split logits equal native (same kernels) to 6 printed decimals; guest memory high-water 110.3 MB.
- 10 Nov: suite 1 (`eval/run_suite.sh`, raw `eval/suite1_raw.txt`, metadata `eval/suite1_meta.txt`, summary `eval/suite1_summary.json`).
  Other apps closed; CPU governor powersave. 12 alternating rounds, 3 models, 8 threads; thread sweep 4 and 1 threads on 1.5B, 5 rounds.
  Split vs native with the same kernels, median generation, bootstrap 95% interval of the ratio of medians:
  0.5B -2.2% (-3.3 to -0.1); 1.5B +1.0% (-5.1 to +10.9); 3B +2.2% (-5.2 to +6.4).
  Prompt: 0.5B +1.2% (-5.3 to +3.6); 1.5B +6.8% (-25.8 to +30.5); 3B -15.9% (-27.1 to -4.4), not explained yet.
  Load: 0.20 vs 0.57 s; 0.31 vs 1.25 s; 0.34 vs 3.42 s. Guest memory 85, 95, 110 MB. Figures: `paper/mkfigs.py` -> `paper/figs/`.
- 19 Dec: repository prepared (`setup.sh` fetches pinned llama.cpp, toolchain and models; script paths made relative).
  Rebuilt from scratch on the new mount path; demo output identical between split and native.
- 19 Dec: four more model families (SmolLM2 360M, Gemma 3 1B, Llama 3.2 1B, Phi-3.5 mini). Split logits equal native (same kernels)
  to 6 printed decimals for all seven models.
- 19 Dec: operation census (`SE_CENSUS`, raw `eval/census_raw*.tsv`, summary `eval/census_summary.txt`). Across 7 models and
  5 families the host runs 14 operations (15 counting the two GLU variants) out of 102, in 27 operation and type combinations.
- 19 Dec: reading the CPU kernels: row-index checks are GGML_ASSERT (abort the process); several shape invariants are plain assert(),
  removed in release builds. Nodes run only if the guest sets GGML_TENSOR_FLAG_COMPUTE. Cached graphs are re-run without re-checking
  buffers (upstream advisory CVE-2026-39909 is a use-after-free there).
- 19 Dec: M5 graph checker (`host/se_check.cpp`), run before every graph execution including re-runs. Allow-list of the 15 operations [correction 20 Dec: 14 operations plus graph inputs (op NONE); 15 counted NONE],
  per-operation shape and type rules from ggml's constructors, canonical strides for computed tensors, view extents and offsets
  (views record the outermost tensor as parent), overflow-safe bounds against live session buffers, index values for row gather and
  scatter. Operation rules and index checks apply to nodes that will run (COMPUTE flag); memory checks apply to every tensor.
  All seven models pass with identical output. Cost: 152 us per graph on 0.5B (about 1.3% of a token), 160 us on Phi-3.5.
  A rejected graph ends the session: the host drops the connection and the guest traps (tested with `SE_TEST_REJECT_AT`).
  Fixed on the way: end-of-connection signals are tagged by session, because the guest reconnects several times at start-up.
- 19 Dec: fuzzer (`SE_FUZZ`, `eval/run_fuzz.sh`): replays each submitted graph with one field of one tensor changed, under
  AddressSanitizer and UBSan (`./build.sh asan`). Trial of 50: 12 refused by upstream parsing, 37 by the checker, 1 accepted; no
  AddressSanitizer errors. Upstream parses graph messages from unaligned buffers (UBSan alignment reports, suppressed, not ours).
- 19 Dec: improved checker after fuzzing found 6 more flaws (missing sources, output/input overlap, overwriting a row-index
  table before it is read, non-zero unused parameter slots switching a kernel). Fixed. Full run: 0 unsafe of 4,812 malformed
  graphs with the checker; 827 of 5,400 without (725 asserts, 102 memory errors). Figure `paper/figs/fuzz.png`. Checker cost
  rose to about 220 to 540 us per token with the aliasing checks.
- 19 Dec: containment (M6). Reversible bug re-injection (`eval/attacks/reinject.py`, restores to git tag se-baseline) plus a
  malformed-GGUF crafter (`eval/attacks/craft_gguf.py`). For the GGUF integer-overflow family: patched engine rejects it;
  vulnerable native is stopped by a downstream bounds check; vulnerable parser in the sandbox faults with 0 host memory errors
  (host survived). Working exploits that bypass the engine's other defences were deliberately not built; see `eval/attacks/RESULTS.md`
  for the honest scope. Engine restored to baseline after the experiment.
- 20 Dec: literature read (~16 searches) and novelty writeup `docs/related-work.md`. No paper found doing the parser-side
  split for an inference engine; mechanism is RLBox/Gobi (2019-2020); closest intent is the LiSa-LLM process-based PR.
- 20 Dec: baseline measurement `eval/baselines/RESULTS.md`. Per-token boundary cost: ~7.9 crossings/token; a process split
  adds +0.07 to +0.17 ms/token (under ~1.3%), so process and in-process Wasm are close on overhead. Instantiation:
  Wasm 0.020 ms vs fork+exec 0.64 ms vs docker 514 ms. Honest conclusion: the Wasm case is density + portability + uniform
  isolation, not per-token speed; a process split is a fair alternative for single-tenant desktop use.
- 20 Dec: whole-engine-in-WebAssembly baseline (`eval/baselines/build_and_run_fullwasm.sh`, `density_and_fullwasm.md`). Built the
  entire engine incl. CPU kernels (SIMD128) to Wasm. Single-thread generation: split within a few percent of native; whole engine
  in Wasm 2.3x (0.5B) to 3.8x (1.5B) slower; prompt (compute-bound) 4.4x-6.4x slower. Justifies keeping kernels native.
- 20 Dec: per-instance density (`SE_BENCH_HOLD` in the host). An empty Wasm guest instance adds ~0.01 MB host RSS (50 and 200 held);
  a forked process ~5 MB; instantiation 0.02 vs 0.64 ms. Multi-tenant density is the why-Wasm argument; full concurrent server is future work.
- 20 Dec: paper rewritten as two-column submission format with both experiments (`paper/make_paper.py` -> `paper/paper.pdf`).

## Known gaps in the prototype (must be fixed before any claim in the paper)

- Graphs are now checked (M5), but the other commands (buffer allocation, tensor reads and writes, copies) still use upstream's checks only.
- Weight buffers are writable by graphs (R8 open).
- Raw host addresses still cross to the guest inside the patched client (remote_base). The final interface must use handles and offsets.
- Weights are now read by the host, but copied (pread) rather than mapped. Mapping would cut load time and allow sharing between sandboxes.
- Chat templates (the `common` library) are not yet built into the guest.
- Measurements so far are from one busy laptop.
