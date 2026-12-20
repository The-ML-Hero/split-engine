# Two experiments that turn the short paper into a full one (20 Dec 2026)

Measured on the Ryzen 7 5800H laptop. These answer the two questions a reviewer leans on: why keep the kernels native
(whole-engine-in-WebAssembly baseline) and why WebAssembly over a process (multi-tenant density).

## A. Whole engine in WebAssembly: why the kernels stay native

We built the entire engine, including the CPU tensor kernels with 128-bit SIMD, to WebAssembly (`build-fullwasm`,
`eval/baselines/fullwasm.wasm`) and ran inference standalone in Wasmtime. All three configurations below are single-thread
for a fair comparison (WebAssembly threading is not enabled). `native_main` and the split use the same native kernels.

| Model | Native | Split (ours) | Whole engine in Wasm | Whole-Wasm slowdown |
|---|---|---|---|---|
| Qwen2.5 0.5B, generation | 29.4 tok/s | 29.0 tok/s (-1.4%) | 12.7 tok/s | 2.3x |
| Qwen2.5 1.5B, generation | 14.7 tok/s | 14.0 tok/s (-5%) | 3.86 tok/s | 3.8x |
| Qwen2.5 0.5B, prompt (compute-bound) | 75.7 tok/s | - | 17.3 tok/s | 4.4x |
| Qwen2.5 1.5B, prompt (compute-bound) | 32.7 tok/s | - | 5.11 tok/s | 6.4x |

The split tracks native within a few percent, while putting the kernels in WebAssembly costs 2.3-3.8x on generation and
4.4-6.4x on the compute-bound prompt, with the gap widening on the larger, more compute-bound model. This is the
quantitative reason the design keeps the kernels native and sandboxes only the cold path. The whole-Wasm figures are a
lower bound on the penalty: multi-threaded native would widen the gap further, since WebAssembly does not thread here.

## B. Multi-tenant density: why WebAssembly over a process

The marginal cost of a tenant in this design is one guest instance; weights and kernels are shared on the host. We
measured the fixed per-sandbox overhead (an empty, freshly instantiated unit, before any model is loaded) and the
instantiation time.

| Isolation unit | Fixed memory per instance | Create one |
|---|---|---|
| WebAssembly instance (held in one host process) | ~0.01 MB (10 kB) | 0.020 ms |
| Separate process (fork) | ~5 MB (and a distinct address space) | 0.64 ms |
| Container (docker) | tens of MB (namespaces, cgroups) | 514 ms |

An empty WebAssembly sandbox adds about 10 kB of real host memory, measured as the host process's RSS growth while
holding 50 and 200 instances live (`SE_BENCH_HOLD`). A separate process costs on the order of megabytes even when it does
nothing, two to three orders of magnitude more, and is created 32x slower; a container is four orders of magnitude slower
to start. For a server holding many idle or suspended tenant sessions, WebAssembly packs far more per gigabyte and spins
them up far faster.

**Honest caveat.** This is the fixed per-sandbox overhead and startup cost. When a tenant is actively generating, its
working set (KV cache, graph scratch) is tens of megabytes regardless of the isolation mechanism, so the density
advantage is in the per-sandbox floor and in instantiation, not in the active working set. Concurrent multi-tenant
serving in one host process is implemented only as this microbenchmark; a full multi-tenant server is future work.
