# Pilot: cost of separating engine logic from tensor compute (10 Nov 2026)

Machine: Ryzen 7 5800H laptop, 8 threads, CPU backend, llama.cpp commit 54cde71. The laptop was in normal use (noisy).

Method: `llama-bench`, prompt 256 tokens, generate 96 tokens, 5 repetitions. "Split" means the llama.cpp RPC
backend talking to a `ggml-rpc-server` on 127.0.0.1 (TCP loopback), which runs all tensor compute in a separate process.

| Model (Q4_K_M) | Mode   | Prompt tok/s    | Generation tok/s |
|----------------|--------|-----------------|------------------|
| Qwen2.5 0.5B   | direct | 424.92 +- 2.62  | 91.64 +- 0.54    |
| Qwen2.5 0.5B   | split  | 418.68 +- 1.84  | 85.23 +- 1.65    |
| Qwen2.5 1.5B   | direct | 170.59 +- 2.57  | 36.26 +- 2.64    |
| Qwen2.5 1.5B   | split  | 175.71 +- 24.45 | 37.50 +- 0.14    |

A second round was disturbed by other load on the laptop (for example direct 0.5B prompt 300.94 +- 59.78) and is not used.
An earlier single run on the 0.5B model gave direct 426.42 / 91.37 and split 436.77 / 85.36.

Reading: about 7% slower generation on the 0.5B model, no measurable difference on the 1.5B model.
This is a rough upper bound on the boundary cost (TCP plus serialization). It is not a rigorous result:
one machine, one clean round, and the logic side was native code, not Wasm.

## Advisory count

Source: GitHub API, `ggml-org/llama.cpp` published security advisories, 13 unique as of this date (raw data in `adv1.json`).

| Component | Advisories |
|---|---|
| GGUF parser, model load, vocabulary, tokenizer | 8 |
| RPC tensor interface | 4 |
| HTTP server | 1 |
| CPU maths kernels | 0 |

Classification was done by advisory title only, not by reading each advisory.
