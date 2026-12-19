# Working draft (v0, 10 Nov 2026)

Status: skeleton with the parts that are already supported by evidence. Every number in this file comes from a
file in `eval/` or `../wsplit-pilot/`. Anything marked **[TODO]** is not done; anything marked **[VERIFY]** is
believed but not yet checked against a primary source. Do not remove those marks without doing the work.

Working title: **Sandboxing the Cold Path: Containing Untrusted Model Files in Local LLM Inference**

## Abstract (draft)

Local LLM applications load model files downloaded from public hubs with the full privileges of the user. The
code that parses and interprets these files has a steady record of memory-safety vulnerabilities. We observe that
this vulnerable code is not where inference time is spent: in llama.cpp, the engine behind several popular local
LLM applications, none of the 13 published security advisories is in the tensor maths kernels. We use this to
split the engine. Model parsing, tokenization, templating, sampling and graph construction run inside a
WebAssembly sandbox; only tensor kernels and a small request checker remain trusted. In a prototype built on
llama.cpp and Wasmtime, the split engine produces output identical to the unmodified engine and generates text
**[TODO: final number; preliminary 2 to 3% slower on a laptop CPU]**. **[TODO: containment results, comparison
with process and container sandboxes, other devices.]**

## 1. Introduction

- People run LLMs locally through applications that bundle one engine, llama.cpp **[VERIFY: list of applications
  and how they bundle it]**. Models come from public hubs as GGUF files.
- A model file is untrusted input. It carries metadata, a vocabulary, a chat template and tensor descriptors that
  the engine parses and interprets, in C and C++, in the user's process.
- The engine's own security policy tells users to run untrusted models in a sandbox and says there are no reliable
  methods to detect malicious models (`llama.cpp/SECURITY.md`). The sandboxing is left to the user.
- Whole-engine sandboxing in WebAssembly is slow because the maths kernels lose wide vector instructions and
  hardware acceleration **[VERIFY with our own whole-engine-in-Wasm baseline, milestone M7]**. Host-side inference
  interfaces such as wasi-nn keep speed but run the whole engine, including the parsers, outside the sandbox.
- Observation: the vulnerable code and the expensive code are different parts of the engine.
- Contributions:
  1. A study of published vulnerabilities in LLM inference engines by component (Section 2). **[TODO: extend beyond
     llama.cpp to Ollama's loader and at least one other engine.]**
  2. A split design that sandboxes all model-dependent logic and trusts only tensor kernels behind a checked
     interface (Sections 3 and 4).
  3. A prototype on llama.cpp and Wasmtime that is output-identical to the unmodified engine (Section 5).
  4. An evaluation of speed, memory and containment on commodity and edge hardware (Section 6). **[TODO]**

## 2. Motivation: where the vulnerabilities are

Source: GitHub security advisories for `ggml-org/llama.cpp`, fetched 10 Nov 2026 (`../wsplit-pilot/adv1.json`).
13 unique published advisories. Classified by advisory title only **[TODO: read each advisory and the fixing
commit; record file and function]**.

| Component | Advisories | Runs in our design |
|---|---|---|
| GGUF parsing, model loading, vocabulary, tokenizer | 8 | Sandbox |
| RPC tensor interface | 4 | Replaced by the checked interface |
| HTTP server | 1 | Sandbox **[TODO: server not yet built into the guest]** |
| CPU maths kernels | 0 | Trusted |

Severity: 4 critical, 12 high, 8 medium, 2 low across the 26 API entries, which list each of the 13 advisories twice
**[TODO: recount per unique advisory]**.

Code size at commit 54cde71 (line counts, `wc -l`): GGUF parser 1,755; model loading 9,369; vocabulary and
tokenizer 17,663; sampling and grammar 6,017; chat templates 11,363; all of `src/` 116,771. CPU backend 30,191.
**[TODO: measure the share of run time spent outside tensor compute with a profiler.]**

The four RPC advisories matter for a second reason. They show that an interface that accepts tensor descriptors
from an untrusted peer is hard to get right. Our checked interface must be designed against that record.

## 3. Threat model

- The attacker controls the model file and any prompt.
- The attacker's goal is to run code on the host, read or change files, or reach the network.
- Trusted: the host program, the WebAssembly runtime, the tensor kernels, the request checker, the operating system.
- Out of scope: the content of the model's output. A compromised sandbox controls the text that model produces.
  Side channels and denial of service are also out of scope **[TODO: decide on resource limits]**.
- The WebAssembly runtime is part of the trusted base and has had sandbox-escape advisories of its own
  **[VERIFY and cite]**. We claim confinement relative to that base.

## 4. Design

- **Guest (sandbox):** GGUF parsing, model metadata, vocabulary and tokenizer, chat templates **[TODO]**, sampling,
  KV-cache bookkeeping and graph construction. It contains no maths kernels: its only CPU-type device is a stub that
  aborts if asked to compute.
- **Host (trusted):** embeds the WebAssembly runtime, opens the model file, owns all tensor memory and runs
  compute graphs on a native backend.
- **Interface:** the guest allocates buffers, describes tensors and submits graphs. The host validates each request
  before acting. **[TODO: this is the main design section. Current prototype reuses upstream's RPC message handling,
  which is not hardened. Final interface: opaque handles and offsets, no host addresses in the guest, an explicit
  list of allowed operations, and bounds checks on every tensor view.]**
- **Weights:** the guest never holds weights. It names a byte range of the model file; the host checks the range
  against the file size, the tensor's size and its buffer bounds, then reads it. This also removes the 4 GB limit of
  a 32-bit guest for weights.
- **Why in-process:** the two sides exchange messages for every token. **[TODO: quantify against a process
  sandbox. The pilot showed a separate process over TCP costs 0 to 7%, so this argument needs data, and the case
  for WebAssembly may rest on portability across operating systems instead.]**

## 5. Implementation (prototype status)

- llama.cpp commit 54cde71, wasi-sdk 34 (target wasm32-wasip1, new-style exception handling), Wasmtime 50.0.1.
- Guest: libllama, ggml-base and ggml compiled to WebAssembly with the CPU backend disabled. Two small source
  patches (chunked file reads under WASI; host-side tensor reads). The upstream RPC client is reused, made
  synchronous and 32-bit clean by a generated patch.
- Host: C++ program embedding Wasmtime; upstream RPC server code plus one new command for file-backed tensors;
  native ggml CPU backend.
- The guest module imports 23 functions: 19 WASI functions and 4 of ours (`eval/list_imports.py`).
- Issues found while porting: the upstream wire format assumes client and server have the same pointer size and
  passes host addresses to the client.

## 6. Evaluation

### 6.1 Correctness

With CPU weight repacking disabled in the unmodified engine (so both run the same kernels), the logits after the
prompt are equal to all six printed decimals on the 0.5B, 1.5B and 3B models, and greedy outputs are identical.
Unmodified upstream RPC gives the same values. **[TODO: automated test over many prompts and all models.]**

### 6.2 Speed

**[TODO: fill from `eval/suite1_raw.txt` (three models, 12 rounds, thread sweep).]**
Preliminary, busy laptop, 10 rounds (`eval/m4b_raw.txt`), median generation tokens/s, same kernels:
0.5B 79.72 vs 77.98 (-2.2%); 1.5B 35.40 vs 34.44 (-2.7%).

### 6.3 Memory and load time

Single runs (see `PLAN.md` log): with host-side reads, the guest sends 1.0 MB instead of 486.5 MB (0.5B) or
1,112.5 MB (1.5B); guest memory high-water 85.4 MB and 94.8 MB; 110.3 MB on the 3B model.
**[TODO: repeated measurements; host memory; map the file instead of copying.]**

### 6.4 Confinement

Benign access self-test from inside the sandbox (`guest/selftest.cpp`): reading the given model file is allowed;
creating files, reading a system file, listing the home folder or root, and leaving the model folder are denied
(8 of 8 as intended). **[TODO: evaluation against real vulnerabilities, designed with the advisor; checker tests.]**

### 6.5 Baselines **[TODO]**

Unmodified engine; whole engine in WebAssembly; host-side inference (wasi-nn style); process sandbox with the same
split; container.

### 6.6 Devices **[TODO]**

Lab PCs, a Raspberry Pi-class board, the laptop GPU.

## 7. Related work **[TODO: read each in full before citing]**

- Library sandboxing with WebAssembly: RLBox (Firefox).
- WebAssembly and ML: wasi-nn; WebLLM (engine in WebAssembly, kernels on WebGPU, in the browser); Pie (user programs
  in WebAssembly controlling a host-side engine).
- Model file safety: safetensors; pickle scanners; reports of malicious models on public hubs.
- Privilege separation and compartmentalization in general.
- Closest practice found: a community pull request that parses models in a separate sandboxed process.

## 8. Limitations (current)

- The host interface is not hardened yet; no claim of containment against a malicious guest can be made today.
- Chat templates and the server are not in the guest yet.
- All measurements are from one laptop.
- The default native engine uses CPU weight repacking, which the split engine does not use yet.
