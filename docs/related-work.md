# Related work and novelty (literature read, 20 Dec 2026)

About sixteen targeted web searches across this project, plus a six-track survey earlier. Not an exhaustive review, but
enough to place the work. No paper found does the same split (trusted compute kernels, untrusted model-file parser in
WebAssembly, with a checked tensor-graph interface) for an LLM inference engine.

## Closest neighbours

| Work | What it does | Distance from us |
|---|---|---|
| RLBox (USENIX Security 2020) | Sandboxes a risky C/C++ library in Wasm; caller validates tainted data crossing back | Same **mechanism**. Applied to browser libraries (fonts, images), not AI engines; no tensor-graph interface. |
| Gobi (arXiv 1912.02285) | Wasm as a practical path to library sandboxing; argues lower IPC overhead than process isolation | The mechanism and the "why in-process" argument we measure in `eval/baselines/`. Not ML-specific. |
| LiSa-LLM PR #4 (community, unmerged) | The network server never parses the model; a separate **process** parses it | Closest in **intent**. Process-based not Wasm; Linux-only; a small project PR, not a system or evaluation. |
| wasi-nn, LlamaEdge, Spin | Run the inference engine on the host; Wasm holds only control logic | **Opposite split**: the parser (where the bugs are) stays trusted/native. |
| WebLLM (arXiv 2412.15803) | Whole engine in the browser (Wasm + WebGPU), isolated from the UI thread | Different goal (browser); no parser/kernel split, no checked boundary. |
| Pie (SOSP 2025) | User "inferlets" in Wasm drive a host-side GPU engine | Inference stays outside the sandbox; control-plane programmability, not parser isolation. |

## Honest novelty read

- **Mechanism: not new.** Isolating a risky library in Wasm and checking the boundary is RLBox/Gobi, ~2019 to 2020.
- **Application: new.** Every ML-in-Wasm system found puts the *kernels* in Wasm (or on the host) and leaves the *parser*
  trusted. We invert that: the parser is sandboxed, the kernels stay native and trusted. No prior system does this for an
  LLM engine; the only comparable attempt (LiSa-LLM) is a process-based, Linux-only, unmerged PR.
- **Interface: new.** The thing crossing our boundary is a tensor compute graph, not a font or image. The 14-operation
  allow-list built from a census of real models, re-deriving shapes from the kernels' own rules, and the fuzzing of that
  interface (827 unsafe to 0) have no direct precedent found.
- **Evidence: new.** The motivating measurement that every published advisory in llama.cpp sits outside the maths kernels
  was not found elsewhere.

A reviewer's first challenge will be "isn't this RLBox on llama.cpp?" The answer is: the mechanism is RLBox's, but the
application (parser-side split of an inference engine), the interface to secure (tensor graphs), and the evidence are the
contribution. This is a common and acceptable shape for a systems-security paper, provided the framing leads with the
inference-specific parts, not with "we used WebAssembly."

## Sources
- RLBox: https://www.usenix.org/conference/usenixsecurity20/presentation/narayan
- Gobi: https://arxiv.org/pdf/1912.02285
- LiSa-LLM PR: https://github.com/Yog-Sotho/LiSa-LLM/pull/4
- wasi-nn: https://github.com/WebAssembly/wasi-nn
- WebLLM: https://arxiv.org/html/2412.15803v2
- Pie: https://arxiv.org/html/2510.24051
- Wasm container resource-isolation attack surface: https://arxiv.org/pdf/2509.11242
- Segue/ColorGuard (Wasm density/overhead): https://cseweb.ucsd.edu/~dstefan/pubs/narayan:2025:segue.pdf
