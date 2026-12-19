# WebAssembly as an Execution Target for ML / LLM Inference (2023-2026): Performance, Capabilities, Gaps

Source-type legend: [PR] = peer-reviewed venue; [PP] = arXiv preprint / thesis; [BLOG] = vendor/practitioner blog or docs; [REPO] = code repo / spec repo. "Unverified" = seen only in a search snippet or secondary aggregator.

## Q1. Wasm vs native slowdown on ML/DNN/LLM inference (CPU), by runtime

### Takeaway
There is NO rigorous, peer-reviewed study that measures pure-CPU Wasm vs native slowdown for LLM inference (e.g., llama.cpp/ggml compiled to Wasm vs native llama.cpp on the same machine and kernels). DNN evidence comes from browser studies (16.9x average gap on PC CPU, but conflating Wasm codegen with library/SIMD-width differences) and general-runtime studies (AOT runtimes ~1.3-2.4x native on scalar/crypto code; interpreters 10-100x). This is the single largest measurement gap in the area.

### Cited Findings
**DNN in the browser (Wasm CPU backend)**
- [PR, ACM TOSEM 2024; preprint arXiv 2402.05981] Wang et al., "Anatomizing Deep Learning Inference in Web Browsers": 9 models, 50 PC + 20 mobile devices, TF.js and ONNX Runtime Web (ORT.js 1.14). In-browser inference averages 16.9x slower on CPU and 4.9x slower on GPU vs native on PC; 15.8x (mobile CPU) and 7.8x (mobile GPU) — [arXiv](https://arxiv.org/pdf/2402.05981); [ACM DL](https://dl.acm.org/doi/10.1145/3688843)
- Same paper, Wasm backend with SIMD + 4 threads: prediction latency TF.js 3.7-18.4x native TF; ORT.js 2.1-36.4x native ORT; average gap 16.9x — [arXiv](https://arxiv.org/pdf/2402.05981)
- Attributed causes: (1) no AVX2/AVX-512 in browsers — Wasm SIMD is 128-bit vs 256/512-bit, "up to 4x latency gap"; (2) no FMA in (non-relaxed) Wasm, "up to 2x"; (3) Wasm VM overhead; plus browser resource contention and library inefficiency — [arXiv](https://arxiv.org/pdf/2402.05981)
- SIMD reduced average prediction latency 49.1% (TF.js) / 50.7% (ORT.js); multithreading only 10.7% / 31.2% (attributed to message-passing synchronization overhead in Wasm threads); combined 64.7% / 63.4%; memory-intensive ops cap combined acceleration at 2.8x — [arXiv](https://arxiv.org/pdf/2402.05981)
- Memory: in-browser inference sometimes uses >334.6x the model size in memory, partly due to suboptimal memory management; Wasm warmup overhead mainly from memory allocation — [arXiv](https://arxiv.org/pdf/2402.05981)
- Device variance: prediction latency on the Wasm backend varies up to 28.4x across devices (warmup up to 25.3x) — [arXiv](https://arxiv.org/pdf/2402.05981)
- Note: the TF.js Wasm backend supported only 4 of the 9 models; ORT.js Wasm supported all 9 — [arXiv](https://arxiv.org/pdf/2402.05981)
- Older foundational [PR, WWW 2019] Ma et al. "Moving Deep Learning into Web Browser: How Far Can We Go?": TF.js CPU inference averaged 5.8x slower than native TensorFlow (note: largely pre-Wasm-SIMD era, JS/WebGL backends) — [ACM DL](https://dl.acm.org/doi/fullHtml/10.1145/3308558.3313639) (figure from search snippet; unverified against full text)

**LLM in the browser (Wasm + WebGPU, not pure Wasm)**
- [PP, arXiv 2412.15803] WebLLM (MLC): WebLLM retains "up to 80%" of native MLC-LLM decode throughput on the same Apple M3 Max. v1 Table 1: Llama-3.1-8B 41.1 vs 57.7 tok/s (71.2%); Phi-3.5-mini 71.1 vs 89.3 tok/s (79.6%); Chrome Canary 133. Wasm runs CPU-side orchestration (tokenizer, sampling, runtime); compute is WebGPU — [arXiv](https://arxiv.org/abs/2412.15803v1); [v2 html](https://arxiv.org/html/2412.15803v2) (v2, April 2026, cites ~90 tok/s for a 4-bit 3B model on M3; v2 per-model numbers not verified)
- [Thesis, CMU-CS-25-112, 2025] Reports WebLLM retained ~71-80% of native backend throughput — [CMU](http://reports-archive.adm.cs.cmu.edu/anon/2025/CMU-CS-25-112.pdf) (via search snippet)
- [PP, arXiv 2605.20706, May 2026] "Llamas on the Web" (LlamaWeb; Levine, Sorensen et al., UCSC): a WebGPU backend for llama.cpp integrated into wllama. 16 devices / 8 vendors / 10 models / 4 weight formats; 29-33% less memory than existing browser frameworks (WebLLM, Transformers.js); 45-69% higher decode throughput on four GPUs from different vendors; competitive with other llama.cpp backends — [arXiv abs](https://arxiv.org/abs/2605.20706)
  - Llama 3.2 1B q4_k_m on Apple M3: ~52 tok/s on Chrome vs ~1 tok/s on Firefox WebGPU — [arXiv pdf](https://arxiv.org/pdf/2605.20706)
  - Throughput: small models >3k tok/s prefill, ~100 tok/s decode on "high" device cluster; gemma4 (large) 65 tok/s prefill / 30 tok/s decode; low cluster 4-17 tok/s — [arXiv pdf](https://arxiv.org/pdf/2605.20706)
  - Kernel profile (Llama 3.2 1B q4_k_m, M3): matmul 92.6% of prefill time; matrix-vector 89.9% of decode time (at KV depth 0) — [arXiv pdf](https://arxiv.org/pdf/2605.20706)
  - Explicitly states wllama "previously only supported running llama.cpp through WASM on the CPU" — [arXiv pdf](https://arxiv.org/pdf/2605.20706)
- [BLOG] Picovoice "Cross-browser local LLM inference using WebAssembly" exists as a vendor claim of Wasm-CPU LLM inference (numbers not extracted) — [Picovoice](https://picovoice.ai/blog/cross-browser-local-llm-inference-using-webassembly/)
- Unverified aggregator claim: Wasm overhead "can cut performance by 25% to 50% compared with native llama.cpp" for wllama — [everydev.ai](https://www.everydev.ai/tools/wllama) (no methodology; do not cite as fact)

**Standalone runtimes (general compute, informative for kernels)**
- [PR, IISWC 2022 — older/foundational] Characterization of standalone runtimes vs native: ~1.6x Wasmtime, ~1.6x Wasmer, 3.5x WAVM, 7.0x Wasm3, 9.6x WAMR (interpreter config presumably); Wasm runtimes use more memory than native — [IISWC](https://iiswc.org/iiswc2022/IISWC2022_76.pdf) (numbers from search summary)
- [PR (journal), IEEE Access vol. 14, 2026] Khan, Malik, Hasanov, "A Taxonomy and Empirical Evaluation of WebAssembly Runtimes for Performance and Energy Across ML and Arithmetic Workloads": 13 WASI runtimes + native; ML workloads are classical (LogReg, K-Means, Naive Bayes, Decision Tree) + PolyBench-style kernels (MatMul, 2MM, correlation, covariance); energy via external power meter. AOT runtimes (Wasmtime, WasmEdge, Wasmer-LLVM, WAMR AOT) "competitive" with native, sometimes match/exceed on regular arithmetic; interpreters >10x in time and energy. Caveat: native baseline is portable Rust without CPU-specific tuning (i.e., no AVX2/AVX-512 comparison) and no DNN/LLM — [TU Dublin ARROW](https://arrow.tudublin.ie/itbinfo2ro/16/)
- [BLOG, June 2026] Frank Denis libsodium benchmark (AMD Ryzen AI 9 HX 470, 2 GHz fixed), geomean slowdown vs native: Wasmtime 46 2.41x (1.46x with wide_arithmetic proposal), Wasmer 7.1 2.08x (1.33x with wide_arithmetic), WAMR AOT 2.4.4 1.57x, WasmEdge 0.17 1.74x (AOT; accidental interpreter run was far slower), Wazero 4.72x, Node 26 7.95x, Bun 8.77x. simd128 had mixed/noisy effect on this crypto suite — [00f.net](https://00f.net/2026/06/23/webassembly-runtimes-2026/)
- [PP, arXiv 2411.03344] WasmEdge defaults to interpreter mode and is very slow unless AOT-compiled; AOT WasmEdge only marginally slower than Wasmtime — [arXiv](https://arxiv.org/pdf/2411.03344)
- [PP/PR, arXiv 2309.12167] Differential testing of Wasmer, Wasmtime, Wasm3, WasmEdge, WAMR found 7 confirmed performance bugs — [arXiv](https://arxiv.org/pdf/2309.12167); [PP, arXiv 2604.13693, 2026] mutation-based inference for debugging Wasm runtime performance issues (12 real-world issues) — [arXiv](https://arxiv.org/pdf/2604.13693)
- [PR, USENIX ATC 2019 — foundational] "Not So Fast": SPEC CPU in browsers, mean slowdown 1.55x (Chrome) / 1.45x (Firefox), peaks 2.5x / 2.08x — [arXiv](https://arxiv.org/pdf/1901.09056)
- [PP, arXiv 2409.10252] eWAPA: eBPF-based WASI performance analysis; Wasm3 fastest startup; Wasmer and Wasmtime preview2 slower on file writes — [arXiv](https://arxiv.org/html/2409.10252)
- [PP, arXiv 2404.12621] Survey of Wasm runtime research — [arXiv](https://arxiv.org/pdf/2404.12621)

### Inferences
- The 16.9x browser DNN gap mixes three separable factors (vector width/ISA, Wasm codegen/bounds checks, framework/library quality). Nobody has decomposed them with an apples-to-apples kernel library (e.g., same XNNPACK/ggml source built native-SSE4/NEON-128 vs Wasm-SIMD128 vs native-AVX2/AVX-512). A controlled decomposition is itself a publishable measurement contribution.
- For LLM decode (memory-bandwidth-bound matrix-vector), the Wasm CPU penalty may be smaller than for compute-bound prefill (matmul) — plausible but unmeasured.
- Runtime choice and mode (AOT vs interpreter, default flags) dominate results, and defaults are a known pitfall (WasmEdge interpreter default).

### Gaps
- No peer-reviewed tokens/s comparison of llama.cpp-in-Wasm (wllama, WasmEdge Wasm-side ggml) vs native llama.cpp on identical CPUs, for prefill and decode separately, across Wasmtime/WAMR/WasmEdge/Wasmer/V8.
- No study measuring Wasm inference on edge SBCs (Raspberry Pi 5, Jetson CPU, RISC-V boards) for transformer models.
- No energy-per-token measurements for Wasm LLM inference.
- No cold-start / model-load time study (instantiate + weight load) for Wasm LLM inference at the edge.

## Q2. SIMD128, relaxed-SIMD, threads, memory64, flexible vectors: status and measured impact; what blocks native-class GEMM / quantized kernels

### Takeaway
Wasm 3.0 (Sept 2025) standardized memory64 and relaxed SIMD, but the vector width remains 128-bit and there are no matrix/tile ops; flexible (wider) vectors remain a non-shipping proposal. Measured relaxed-SIMD gains (1.5-3x, Chrome) and SIMD gains (~50% latency reduction for DNNs) are documented only by vendors or browser studies; memory64 costs 10-100%+ due to bounds checks.

### Cited Findings
- [BLOG, official] Wasm 3.0 released as the live standard Sept 17, 2025; includes memory64, relaxed SIMD (implementation-dependent results allowed, with a deterministic default profile), among others; shipping in most browsers, Wasmtime support "on track" — [webassembly.org](https://webassembly.org/news/2025-09-17-wasm-3.0/)
- [BLOG, Google I/O 2024] Relaxed SIMD's new dot-product and FMA instructions "speed up existing workloads from 1.5-3 times"; shipped in Chrome 114 (no ML-specific benchmark disclosed) — [Chrome for Developers](https://developer.chrome.com/blog/io24-webassembly-webgpu-1)
- [BLOG, Mozilla, Jan 2025] Memory64 penalty "can range from just 10% to over 100%" because 32-bit memories elide bounds checks via 4GB guard reservations whereas 64-bit memories need explicit checks; JS API caps memories at 16GB because Wasm has no reserve/commit distinction — [SpiderMonkey blog](https://spidermonkey.dev/blog/2025/01/15/is-memory64-actually-worth-using.html)
- [PR, VMIL 2024 (TUM, Engelke et al.)] Software bounds checks on 64-bit Wasm add 109.8% runtime overhead vs no checks; virtual-memory techniques cut this to ~12.7% — [TUM pdf](https://home.cit.tum.de/~engelke/pubs/2410-vmil.pdf) (figures from search summary; verify)
- [Student project, Stanford CS191W 2026] WasmBounds: ~1.2x speedup from eliminating redundant bounds checks (preliminary microbenchmark) — [Stanford](https://cs191w.stanford.edu/projects/Spring2026/_Emma___Sudo_.pdf) (unverified, non-peer-reviewed)
- [PR, TOSEM 2024] 128-bit Wasm SIMD vs 256/512-bit AVX2/AVX-512 implies up to 4x gap; missing FMA up to 2x — [arXiv](https://arxiv.org/pdf/2402.05981)
- [REPO] XNNPACK lists "WebAssembly Relaxed SIMD (experimental)" as a target alongside MVP and SIMD; has QS8 GEMM benchmarks (bench/qs8-gemm.cc) but no published Wasm relaxed-vs-SIMD int8 GEMM numbers found — [XNNPACK mirror](https://chromium.googlesource.com/external/github.com/google/XNNPACK/); [qs8-gemm bench](https://os.unplugged.com/werunplugged/unplugged-vendor/src/branch/main/external/XNNPACK/bench/qs8-gemm.cc)
- [REPO/docs] Flexible-vectors proposal (Penzin & Garfinkel) — phase reported as Phase 3 in some snapshots and Phase 1 in others (conflicting); Wasmtime lists it as unimplemented/off-by-default, tracking issue #9464; Firefox bug 1865164 open — [Wasmtime proposals](https://docs.wasmtime.dev/stability-wasm-proposals.html); [proposal text](https://github.com/penzn/flexible-vectors/blob/416dbcb3c1ccd67b6dd5226564daff8f73453b48/proposals/flexible-vectors/FlexibleVectors.md); [Mozilla bug](https://bugzilla.mozilla.org/show_bug.cgi?id=1865164); [Cranelift dynamic vector RFC](https://github.com/bytecodealliance/rfcs/blob/main/accepted/cranelift-dynamic-vector.md)
- [BLOG] wide_arithmetic proposal (128-bit multiply/add) gave the largest speedup in the 2026 libsodium benchmark (Wasmtime 2.41x -> 1.46x native) but WAMR rejects it — shows how missing ISA-level ops translate to large gaps — [00f.net](https://00f.net/2026/06/23/webassembly-runtimes-2026/)
- [PR, TOSEM 2024] Wasm threads gave far smaller gains than SIMD (10.7-31.2% vs ~50%), attributed to synchronization overheads — [arXiv](https://arxiv.org/pdf/2402.05981)

### Inferences
- Structural blockers for native-class quantized GEMM: fixed 128-bit width (no AVX-512 VNNI / AMX / SVE / SME analog), relaxed-dot is int8xint7 with implementation-defined behavior on x86 (no int4 or mixed int4/int8 primitives), no matrix/tile instructions, bounds-check costs under memory64, and lack of hardware-feature detection to dispatch specialized kernels within a portable module.
- A "matrix/tile extension for Wasm" or a "quantized dot-product extension (int4/int8)" with cost/benefit measured on ARM SDOT/I8MM and x86 VNNI is unclaimed territory, as is a JIT-time kernel specialization approach (runtime lowers 128-bit kernels to 256/512-bit host ops).

### Gaps
- No public, controlled measurement of relaxed-SIMD vs SIMD128 vs native on int8/int4 GEMM (XNNPACK, ggml q4/q8 kernels) in standalone runtimes.
- Current flexible-vectors phase not confirmed from the official proposals repo (sources conflict).
- I did not find any CG proposal for matrix/tensor instructions in Wasm (search not exhaustive).
- Status of relaxed SIMD and memory64 in WAMR/WasmEdge (embedded-relevant runtimes) not verified.

## Q3. wasi-nn: design, backends, runtimes, evaluations, criticisms

### Takeaway
wasi-nn is a Phase 2 WASI proposal implementing a "graph loader" API (load opaque model bytes for a named backend encoding, set input tensors, compute, get outputs); implementations exist in Wasmtime (OpenVINO, ONNX Runtime, others) and WasmEdge (OpenVINO, PyTorch, TFLite, GGML/llama.cpp). Essentially no rigorous independent performance evaluation exists; all compute runs as native host code outside the Wasm sandbox.

### Cited Findings
- [REPO] wasi-nn is a graph-loader API (does not preclude a later builder API); core abstractions are backends (map to frameworks e.g., TensorFlow, ONNX, OpenVINO), graphs, tensors; Phase 2; Phase 4 requires two complete independent implementations — [wasi-nn repo](https://github.com/webassembly/wasi-nn); [spec README](https://cdn.jsdelivr.net/npm/@candlecorp/browser_wasi_shim@0.2.16/wasmtime/crates/wasi-nn/spec/README.md)
- [BLOG, Bytecode Alliance] First Wasmtime implementation backed by OpenVINO — [Implementing wasi-nn in Wasmtime](https://bytecodealliance.org/articles/implementing-wasi-nn-in-wasmtime); [Using wasi-nn in Wasmtime](https://bytecodealliance.org/articles/using-wasi-nn-in-wasmtime)
- [REPO/docs] Wasmtime's load() dispatches by encoding to a registered backend; backend list in wasmtime-wasi-nn crate (v41) — [docs.rs](https://docs.rs/crate/wasmtime-wasi-nn/41.0.2/source/src/lib.rs); [backend module](https://docs.wasmtime.dev/api/wasmtime_wasi_nn/backend/index.html)
- [BLOG/docs] WasmEdge's GGML backend depends on llama.cpp, which it downloads at build time — [WasmEdge docs](https://wasmedge.org/docs/contribute/source/plugin/wasi_nn/)
- [REPO] Only Second State's own benchmark found: wasi-nn vs old wasmedge-tensorflow on TFLite image classification, ~0.12s vs ~0.11s (AOT) — [wasmedge-wasinn-benchmark](https://github.com/second-state/wasmedge-wasinn-benchmark)
- [BLOG, NTT Labs] WASI-NN over gRPC (contributed to WasmEdge 0.14) to offload llama inference from a Lima VM to host GPU: ~1504 ms/token -> ~68 ms/token ("22x faster") — [Medium/NTT Labs](https://medium.com/nttlabs/accelerating-llama-on-lima-with-wasi-nn-rpc-06b84bcbbe5c)
- [PR, WiSec 2026] TinyContainer (Orange/Inria/Cnam) deliberately runs TinyML natively on the host (model code generated by RIOT-ML/TVM) with the container supplying weights/inputs; limitations stated: one model structure per device since model code is preinstalled, and "users must also trust the host with model weights" — [arXiv](https://arxiv.org/html/2606.09225)

### Inferences
- wasi-nn's security model = trust the host's native ML framework; the sandbox protects the host from guest code but not from bugs in OpenVINO/llama.cpp parsing attacker-supplied model bytes, and gives the guest no confidentiality for weights. This "inference escapes the sandbox" trade-off is visible in TinyContainer's stated limitations but I found no paper that quantifies it (e.g., attack surface of backend model parsers, or cost of in-sandbox alternative).
- Opaque, backend-specific encodings (GGUF vs OpenVINO IR vs ONNX) undermine Wasm's portability promise: a wasi-nn module is only portable to hosts with the same backend plugin.
- Clear research opportunity: quantitative comparison of three points in the design space — (a) in-sandbox Wasm kernels, (b) wasi-nn host backend, (c) hybrid (in-sandbox control + host-verified kernels) — on latency, memory, energy, TCB size, and portability, on edge devices.

### Gaps
- No peer-reviewed evaluation of wasi-nn overhead (call/tensor-copy cost vs native framework) for LLMs.
- Current official phase and backend list of wasi-nn as of Nov 2026 not verified against the proposals repo.
- No found published security analysis/critique of wasi-nn.

## Q4. llama.cpp/ggml in Wasm, WebLLM/MLC, ONNX Runtime Web, Transformers.js, TFLM on WAMR: what works, numbers, memory limits

### Takeaway
LLM-in-browser performance today comes almost entirely from WebGPU (WebLLM, LlamaWeb, Transformers.js), with Wasm as glue; pure Wasm-CPU LLM inference (wllama) works for small models but has no published tokens/s benchmarks and hits 2GB/4GB limits. On microcontrollers, Wasm TinyML runs ~100x slower interpreted vs near-native with WAMR AOT.

### Cited Findings
- [REPO] wllama (llama.cpp Wasm binding): Wasm SIMD CPU inference; multi-thread build requires COOP/COEP headers; max single model file 2GB due to ArrayBuffer limit, so models must be split with gguf-split (e.g., 512MB chunks) — [wllama GitHub](https://github.com/ngxson/wllama); [npm README](https://cdn.jsdelivr.net/npm/@wllama/wllama@2.3.7/README.md)
- [Unverified] Safari reportedly unsupported due to lack of Memory64 — [everydev.ai](https://www.everydev.ai/tools/wllama)
- [PP, arXiv 2605.20706] LlamaWeb avoids materializing weights in the Wasm heap: stores in OPFS and streams via four 1MB buffers directly to WebGPU buffers; motivation: "the WASM heap is grow-only, so once memory is allocated by a tab it can't be released during the tab's lifetime"; Safari has especially strict memory limits — [arXiv pdf](https://arxiv.org/pdf/2605.20706)
- [PP] WebLLM: 71-80% of native MLC-LLM decode on M3 Max (see Q1) — [arXiv](https://arxiv.org/abs/2412.15803v1)
- [PR, TOSEM 2024] ORT Web Wasm backend runs all 9 tested models; TF.js Wasm only 4 — [arXiv](https://arxiv.org/pdf/2402.05981)
- [PR, WiSec 2026] TinyContainer on Arduino Nano 33 BLE (Cortex-M4, 64 MHz, 256KB SRAM) and nRF9160-DK (Cortex-M33), RIOT OS, DS-CNN Small keyword spotting: in-container WAMR AoT 442 ms / 497 ms; WAMR interpreter 48,324 ms / 48,130 ms (~100x slower); host-native endpoint 512 / 507 ms (excl. model load). Per-container RAM cost ~9.9KB dominated by CS4WAMR buffer — [arXiv](https://arxiv.org/html/2606.09225)
- [Slides, IETF T2TRG interim 2025] Multi-tenant microcontrollers using Wasm-based containerization — [IETF](https://datatracker.ietf.org/meeting/interim-2025-t2trg-05/materials/slides-interim-2025-t2trg-05-sessa-multi-tenant-microcontrollers-using-webassembly-based-containerization-00)
- [BLOG, aiotwin EU project] On Raspberry Pi Pico, ESP32-C6, nRF5340, Wasm3 used less memory and ran faster than WAMR (interpreter mode) — contrasts with a WAMR evaluation reporting WAMR lower memory overhead than Wasm3 with equal or better performance (conflict likely config-dependent: AOT vs interpreter) — [aiotwin](https://aiotwin.eu/aiotwin/results/blog/webassembly_on_tiny_iot_devices_how_far_can_we_push_portability)
- [PR, ACM 2025] "Benchmarking WebAssembly for Embedded Systems" exists (ACM, DOI 10.1145/3736169) — contents not accessible (403); not verified — [ACM DL](https://dl.acm.org/doi/10.1145/3736169)
- [PP/PR] TFLM interpreter footprint <2KB; MicroFlow (Rust TinyML engine) compared against TFLM but not Wasm — [TFLM](https://arxiv.org/pdf/2010.08678); [MicroFlow](https://arxiv.org/pdf/2409.19432)

### Inferences
- The browser LLM community has effectively routed around Wasm-CPU limitations by moving compute and weights to WebGPU; on GPU-less edge devices (most IoT gateways, MCUs, many SBCs), this escape hatch does not exist, so Wasm-CPU inference quality matters most exactly where it is least studied.
- On MCUs, AOT is mandatory (100x interpreter penalty); AOT Wasm beat the host-native endpoint in TinyContainer, suggesting the sandbox cost on MCUs is dominated by data-movement/endpoint design, not codegen.

### Gaps
- No published tokens/s for wllama or WasmEdge-ggml (Wasm-side) vs native llama.cpp on CPU.
- No in-Wasm small-transformer (e.g., <100M param) evaluation on MCUs/MPUs (Cortex-M55/M85 with Helium, ESP32-S3, RISC-V with RVV) — Wasm SIMD-to-Helium/RVV lowering in WAMR AOT is unmeasured.
- Google AI Edge/MediaPipe LLM Inference (Wasm+WebGPU) numbers were not retrieved.

## Q5. Wasm memory model limits for large models (4GB, grow-only, no mmap, copies) and remedies

### Takeaway
Large-model inference collides with Wasm's memory model: 4GB cap for memory32, 16GB JS API cap for memory64 with 10-100%+ bounds-check overhead, grow-only heaps that cannot return memory, 2GB ArrayBuffer file limits, and no file-backed mapping (weights must be copied into linear memory). The memory-control proposal (memory.map / memory.discard) targets this but is largely unimplemented.

### Cited Findings
- [BLOG, Mozilla] Memory64 slower (10%->100%+) due to bounds checks; 16GB cap in JS API; Wasm lacks reserve vs commit distinction — [SpiderMonkey](https://spidermonkey.dev/blog/2025/01/15/is-memory64-actually-worth-using.html)
- [PP, 2026] Wasm heap grow-only; once a tab allocates memory it can't be released for the tab's lifetime; hence LlamaWeb keeps weights out of the Wasm heap — [arXiv pdf](https://arxiv.org/pdf/2605.20706)
- [REPO] wllama 2GB per-file ArrayBuffer limit — [wllama](https://github.com/ngxson/wllama)
- [REPO/issue] memory-control proposal: finer-grained memory control; memory.map intended to mirror POSIX mmap with fd / MapViewOfFile; memory.discard ~ madvise(MADV_DONTNEED); 2022 plan: discard only on default memory, other instructions on non-zero memory indices (i.e., via multi-memory) — [memory-control](https://awesome.ecosyste.ms/projects/github.com%2Fwebassembly%2Fmemory-control); [design issue 1439](https://github.1485827954.workers.dev/WebAssembly/design/issues/1439)
- [Bug tracker] Firefox implemented memory.discard experimentally (bug 1804310, fixed for Firefox 112) — [Bugzilla](https://bugzilla.mozilla.org/show_bug.cgi?id=1804310)
- [docs] Wasmtime lists memory-control as unimplemented — [Wasmtime proposals](https://docs.wasmtime.dev/stability-wasm-proposals.html)
- [Zulip] Wasmtime discussion on releasing memory with custom allocators (practitioner pain) — [Zulip archive](https://bytecodealliance.github.io/zulip-archive/stream/217126-wasmtime/topic/Releasing.20memory.20with.20custom.20allocators.html)
- [PR, TOSEM 2024] In-browser inference memory up to 334.6x model size, partly due to memory management — [arXiv](https://arxiv.org/pdf/2402.05981)
- [Notes, unverified] Segmented-memory discussion notes — [tamnd notes](https://tamnd.github.io/brain/research/memory-management/runtime/10_wasm_segmented_memory/)

### Inferences
- For edge devices with 2-8GB RAM, double-buffering weights (file -> host buffer -> linear memory) can halve the maximum runnable model size; zero-copy, read-only, file-backed (page-cache-shared) weight mappings into Wasm — shareable across multiple sandboxed tenants — is an unsolved and highly publishable systems problem (cf. native llama.cpp's mmap of GGUF).
- Multi-memory (in Wasm 3.0) + a read-only mapped secondary memory for weights is a plausible design; performance cost of multi-memory accesses (extra base register, bounds checks) for GEMM is unmeasured.
- Grow-only heaps + KV cache growth means long-context inference can permanently pin peak memory; memory.discard-based KV-cache management is unexplored.

### Gaps
- I did not verify Wasmtime copy-on-write (CoW) memory images, shared-everything-threads, or multi-memory performance for ML; these were out of reach in my tool budget (worth a targeted follow-up).
- Current phase of memory-control as of Nov 2026 not verified.
- No study found measuring weight-load copy overhead or peak-RSS of Wasm LLM inference vs native mmap.

## Q6. Academic Wasm runtime performance work generally, and Wasm on MCUs for TinyML

### Takeaway
General Wasm performance research has moved from browser SPEC comparisons (2019) to standalone runtime characterization, performance-bug finding, and energy studies (2022-2026), with AOT runtimes within ~1.3-2.5x of native on scalar code; embedded Wasm research focuses on multi-tenancy/security (TinyContainer, RIOT) rather than ML performance.

### Cited Findings
- See Q1 for: Not So Fast (USENIX ATC'19) [arXiv](https://arxiv.org/pdf/1901.09056); IISWC'22 characterization [pdf](https://iiswc.org/iiswc2022/IISWC2022_76.pdf); IEEE Access 2026 energy/perf taxonomy [ARROW](https://arrow.tudublin.ie/itbinfo2ro/16/); differential testing [arXiv 2309.12167](https://arxiv.org/pdf/2309.12167); runtime perf debugging [arXiv 2604.13693](https://arxiv.org/pdf/2604.13693); eWAPA [arXiv 2409.10252](https://arxiv.org/html/2409.10252); survey [arXiv 2404.12621](https://arxiv.org/pdf/2404.12621); Wasm vs containers in Kubernetes [arXiv 2411.03344](https://arxiv.org/pdf/2411.03344).
- [PR, WiSec 2026] TinyContainer: multi-tenant MCUs with WAMR-based containers on RIOT; TinyML delegated to host — [arXiv](https://arxiv.org/html/2606.09225)
- [PP, arXiv 2606.21919, 2026] "Bringing Managed Language Support to WebAssembly with External Library Linking" (appeared in searches; not reviewed) — [arXiv](https://arxiv.org/pdf/2606.21919)

### Inferences
- The embedded-Wasm literature treats ML as a host service; the in-sandbox TinyML / tiny-transformer performance question (with SIMD lowering to Helium/RVV, AOT, and tight SRAM) is open.

### Gaps
- Full text of ACM "Benchmarking WebAssembly for Embedded Systems" (10.1145/3736169) not accessed.
- No energy-per-inference comparison of Wasm vs native TinyML on MCUs found.

### Cross-cutting candidate research gaps (for synthesis)
1. Controlled decomposition of Wasm-vs-native LLM inference slowdown on edge CPUs (ISA width, bounds checks, codegen, threading), prefill vs decode, across runtimes — none exists.
2. Zero-copy, shared, file-backed read-only weight memory for multi-tenant Wasm inference on memory-constrained edge devices (builds on memory-control / multi-memory; native mmap analog).
3. Quantized-kernel ISA extensions for Wasm (int4/int8 dot, tile ops) or runtime auto-widening of 128-bit kernels, evaluated on ARM SDOT/I8MM, x86 VNNI, RVV.
4. Sandbox-preserving alternative to wasi-nn (in-sandbox kernels vs host backends) with measured TCB/perf trade-offs.
5. Memory reclamation (memory.discard) for KV-cache management in grow-only heaps; long-context edge inference.
6. In-sandbox tiny-transformer inference on MCUs with WAMR AOT + SIMD lowering (Helium/RVV), with energy measurements.
