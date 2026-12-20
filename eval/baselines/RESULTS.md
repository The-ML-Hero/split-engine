# Why in-process WebAssembly, and not a separate process or a container? (measured)

Updated 20 Dec 2026. All numbers measured on the Ryzen 7 5800H laptop. Microbenchmark: `eval/baselines/boundary_bench.c`.
Instantiation: `SE_BENCH_INSTANTIATE=N ./host/host ...`. Startup of processes/containers: `/bin/true` and `docker run alpine true`.

## The honest summary

For this workload the per-token overhead of a separate process is small, so the case for WebAssembly is **not** "it is
faster per token." The real advantages are **instantiation speed / density** and **portability with uniform isolation**.
A separate-process split (as in the LiSa-LLM community PR) is a legitimate alternative for a single-tenant desktop app,
and the paper should say so.

## 1. Per-token boundary cost

Inference crosses the host boundary about **7.9 times per generated token** (measured from the host's send/recv counters;
the compute graph is cached after the first token, so later tokens send a small recompute request plus a few tensor
transfers, not the whole 825-node graph). Cost of one crossing:

| Boundary | ns per crossing | Added ms per token (7.9 crossings) | At ~80 tok/s (0.5B) |
|---|---|---|---|
| In-process call (our Wasm import) | 1.7 | ~0.00001 | ~0% |
| Separate process, pipe | 8,682 | +0.069 | +0.5% |
| Separate process, Unix socket | 10,184 | +0.081 | +0.6% |
| Separate process, TCP loopback | 21,045 | +0.167 | +1.3% |

So a process split would add under ~1.3% per token here, consistent with the earlier TCP pilot (0 to 7%, noisier). This
is a weak differentiator: **in-process Wasm and a separate process are close on per-token overhead.**

## 2. Instantiation and density (per tenant)

| Isolation unit | Time to create one | Relative |
|---|---|---|
| WebAssembly instance (precompiled module, fresh store) | **0.020 ms** | 1x |
| Separate process (`fork`+`exec`) | 0.64 ms | 32x |
| Container (`docker run`, warm image) | 514 ms | ~25,000x |

The Wasm module compiles once (0.52 s here; ahead-of-time cacheable), after which each tenant instance costs 20 us. This
is the decisive Wasm advantage: spinning up many isolated sandboxes is 32x cheaper than a process and four orders of
magnitude cheaper than a container, which matters for a multi-tenant or edge server. A container per tenant is impractical
at any scale or for fast, frequent model loads.

## 3. Portability and uniform isolation (qualitative, not benchmarked)

- One `.wasm` runs on every OS and CPU architecture. A native parser process must be built and shipped per platform; a
  cross-platform app (Ollama, LM Studio ship on Windows, macOS, Linux across x86 and ARM) would carry one sandboxed
  parser artifact instead of many.
- A process sandbox needs a different mechanism on each OS (seccomp and namespaces on Linux, sandbox profiles on macOS,
  job objects on Windows). The LiSa-LLM PR is Linux-namespaces only. WebAssembly's capability model is uniform and part
  of the host process, with no per-OS sandbox configuration.
- In-process means no second binary to ship and keep in version-step, and no IPC transport to secure.

This matches the published argument for Wasm library sandboxing (Gobi, arXiv 1912.02285): lower IPC overhead than
process isolation and no separate address space to manage, while giving fine-grained, capability-based confinement.
