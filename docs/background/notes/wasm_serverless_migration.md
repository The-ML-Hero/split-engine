# WebAssembly Serverless/Edge Platforms and Wasm State Management (Snapshots, C/R, Migration) for AI Workloads, 2020-2026

Labels: [PR] = peer-reviewed, [PP] = preprint, [WS] = workshop/poster/SRC, [BLOG] = vendor blog or docs, [REPO] = code repository. Research budget was about 15 tool calls, so some items are flagged as unverified.

**Correction to the brief:** arXiv 2410.15894 is **MVVM** ("MVVM: Deploy Your AI Agents - Securely, Efficiently, Everywhere"), not "Wharf." A search snippet says the MVVM repo cites the same work as "Wharf," so the project may have been renamed, but I did not verify this. The arXiv HTML never uses the name "Wharf." — [arXiv 2410.15894](https://arxiv.org/abs/2410.15894); [search snippet re: repo](https://gh.r-mj.com/Multi-V-VM/MVVM)

## Q1: Academic Wasm serverless systems: contributions and evaluations

### Takeaway
Academic Wasm-FaaS work (Faasm 2020, Sledge 2020, WALI 2025, Granny 2025) shows that software-fault isolation (SFI) gives very cheap instances, shared memory regions, and snapshot-based startup. None of these systems targets GPU-backed LLM inference. Their ML evaluations are CPU-only, and the 2024-2026 "Wasm vs X" studies are mostly preprints or workshop papers that find Wasm wins only for lightweight functions.

### Cited Findings
- **Faasm / Faaslets** (Shillaker & Pietzuch, USENIX ATC'20) [PR, foundational]:
  - Faaslets use Wasm SFI to isolate each function's memory, while functions in the same address space can share memory regions, which avoids serialization and copying.
  - Faasm isolates CPU and network with cgroups, exposes a low-level POSIX host interface, and restores Faaslets from already-initialized snapshots (Proto-Faaslets) to cut startup time.
  - Against a container-based platform: about 2x speed-up for ML training with 10x less memory, and about 2x throughput with about 90% lower tail latency for ML inference serving.
  - Source: [USENIX ATC'20](https://www.usenix.org/conference/atc20/presentation/shillaker)
- **Sledge** (Gadepalli, McBride, Peach, Cherkasova, Parmer, Middleware'20) [PR]:
  - A serverless-first Wasm runtime for the edge, built on the aWsm compiler. It targets high-density multi-tenancy, low startup time, and bursty workloads in a single process. — [paper PDF](https://faculty.cs.gwu.edu/gparmer/publications/middleware20sledge.pdf)
  - Runtime binary is about 359KB. It targets everything from servers to Raspberry Pi-class hardware. — [Arm Research blog](https://developer.arm.com/community/arm-research/b/articles/posts/making-faas-awsm-an-efficient-serverless-wasm-runtime-for-the-edge)
  - Follow-ups: SledgeEDF adds admission control and EDF deadline scheduling ([GWU thesis](https://scholarspace.library.gwu.edu/concern/gw_etds/2j62s567f)). An EdgeSys'22 paper adds DAG workflows ([PDF](https://faculty.cs.gwu.edu/gparmer/publications/edgesys22serverless.pdf)). A SEC'25 paper ("sledgescale") adds EDF scheduling plus kernel-bypass RPC ([PDF](https://faculty.cs.gwu.edu/timwood/papers/25-SEC-sledgescale.pdf)).
- **GRANNY** (Segarra, Shillaker, Li, Mappoura, Bruno, Vilanova, Pietzuch; NSDI'25, pp. 205-218) [PR]. This is the Faasm lineage, and "Granules" are its unit:
  - Runs unmodified OpenMP and MPI applications. Each Granule is a sandboxed Wasm module, and all Granules on a VM share one host process.
  - One Wasm abstraction provides both thread and process semantics plus efficient snapshotting. New Granules start from snapshots, and Granules migrate between VMs to defragment.
  - Up to 60% lower makespan for OpenMP and up to 25% less fragmentation for MPI compared with current schedulers.
  - Sources: [USENIX NSDI'25](https://www.usenix.org/conference/nsdi25/presentation/segarra); [PDF](https://lsds.doc.ic.ac.uk/sites/default/files/nsdi25-granny.pdf)
  - A HotOS'25 talk cites systems like Granny as stateful serverless systems that support fast live migration. — [HotOS'25 slides](https://sigops.org/s/conferences/hotos/2025/slides/slides102.pdf)
- **WALI** ("Empowering WebAssembly with Thin Kernel Interfaces", Ramesh, Huang, Titzer, Rowe; EuroSys'25, DOI 10.1145/3689031.3717470) [PR]:
  - About 150 host functions that map almost 1:1 to Linux syscalls, mostly as zero-copy passthrough.
  - Keeps Wasm's guarantees (ISA portability, memory sandboxing, CFI), so it disallows setjmp/longjmp and stack or register access.
  - Also defines WAZI for the Zephyr RTOS and a general design recipe for Wasm kernel interfaces.
  - Sources: [arXiv 2312.03858](https://arxiv.org/abs/2312.03858v4); [EuroSys PDF](https://users.ece.cmu.edu/~agr/resources/publications/WALI_EuroSys_25.pdf)
- **Wasm vs. unikernels at the edge** (arXiv 2509.09400, 2025) [PP]. Limes is a Wasmtime-based runtime compared against Firecracker. Wasm has lower cold start for lightweight functions but does poorly on complex workloads. Firecracker cold starts are higher but stable. — [arXiv](https://arxiv.org/pdf/2509.09400)
- **HybridServe** (WoSC'25) [WS]. Chooses between Wasm and containers at runtime and reports up to 88.1% lower cold start than containers. — [PDF](https://leeky.me/publications/hybridserve.pdf)
- **"Serverless Everywhere"** (arXiv 2512.04089) [PP]. Compares Wasm workflows across browser, edge, and cloud. I could not read its findings. — [arXiv](https://arxiv.org/pdf/2512.04089)
- **"WebAssembly with wasi-nn for Edge ML Inference: Experiences and Lessons Learned"** (Springer chapter, about 2025-26) [PR, venue unverified]:
  - Builds a Rust prototype for "isolated inference at the edge."
  - Finds the wasi-nn ecosystem immature, and that native backend libraries hurt portability.
  - Wasm overhead is "insignificant" because the heavy compute runs in native host libraries.
  - Source: [Springer](https://link.springer.com/chapter/10.1007/978-3-032-02138-0_23)
- Beware of low-quality venues. IJSRA and WJARR "Wasmtime at scale" papers, and an Eduresearchjournal paper claiming "100-1000x" faster cold starts, give unsourced numbers. — [IJSRA](https://ijsra.net/sites/default/files/IJSRA-2024-0093.pdf)

### Inferences
- Across Faasm, the Springer study, and Pie (below), the stable pattern is that **Wasm holds control logic and tensor compute lives on the host**. Wasm's measured overhead on AI work is therefore small, but it also means Wasm's isolation and snapshot properties do not reach the expensive state: weights, KV cache, and GPU memory.
- Faasm's shared regions, Proto-Faaslet snapshots, and Granny's migration together form the closest academic toolkit. None of it handles accelerator-resident state.

### Gaps
- I did not verify any Wasm-FaaS papers at SoCC, ASPLOS, or OSDI from 2022-2026. Search turned up none, which is not proof that none exist.
- Lucet (Fastly's AOT Wasm runtime, which Fastly folded into Wasmtime around 2020) was not researched in this pass. Its repo is archived at [github.com/bytecodealliance/lucet](https://github.com/bytecodealliance/lucet), unverified this session.
- I found no rigorous peer-reviewed Wasm-vs-container density study (instances per host) in 2022-2026.

## Q2: Pie, programmable LLM serving with Wasm inferlets (arXiv 2510.24051, SOSP'25)

### Takeaway
Pie (Gim, Ma, Lee, Zhong; SOSP 2025 per the arXiv comment) runs user "inferlets" as Wasm on Wasmtime. Inferlets drive the generation loop, KV-page allocation, and I/O through 42 host APIs, while all GPU work (forward, embed) runs in a native/PyTorch+FlashInfer inference layer. The evaluation is a single L4 GPU in the cloud. Edge deployment and snapshotting are not discussed, and KV-page migration is listed only as future work.

### Cited Findings
All findings are from [arXiv 2510.24051 abstract](https://arxiv.org/abs/2510.24051) and [HTML](https://arxiv.org/html/2510.24051) [PR per arXiv comment: SOSP'25]. Code: [github.com/pie-project/pie](https://github.com/pie-project/pie).

- **Architecture.** Pie has three layers:
  - **Application layer:** Wasm inferlets on Wasmtime, using WASI for network I/O. Inferlets can be written in Rust or Python compiled to Wasm.
  - **Control layer:** A central controller handles non-GPU calls, virtualizes the Embed and KvPage resources, and runs a batch scheduler for GPU calls.
  - **Inference layer:** Batched GPU handlers built on PyTorch and FlashInfer, with ZeroMQ for IPC. A native C++/CUDA version also exists but is only partly evaluated.
- **API.** There are 42 APIs, 18 of them for LLM execution. Key calls are `forward`, `alloc_kvpage`/`dealloc_kvpage`, `alloc_emb`, `embed_txt`, `get_next_dist` (top-K, default K=256), `mask_kvpage`, `copy_kvpage`, and `export_kvpage`/`import_kvpage`. KvPages hold 8-32 tokens in PagedAttention style, and model capabilities are grouped into traits.
- **What runs where.** Inside Wasm: generation logic, custom KV-cache policy, sampling decisions, and tool or network I/O. Outside Wasm: all tensor compute, physical KV memory, and batching.
- **Multi-tenancy.** Each inferlet gets a virtual resource address space. Inferlets share KvPages through export/import, with the control layer mapping virtual to physical pages.
- **Startup.** Wasmtime's pooling allocator supports up to 1,000 concurrent instances. Launch takes about 10-50 ms warm and 35-81 ms cold, with up to 896 simultaneous launches.
- **Hardware and baselines.** GCP g2-standard-32 with one NVIDIA L4 (24GB), running Llama 3 1B, 3B, and 8B in BF16. Baselines are vLLM 0.6.0, SGLang 0.4.4, LMQL 0.7.3, and StreamingLLM.
- **Results:**
  - Standard tasks: 3-12% latency overhead. On 8B, TPOT is 65.59 ms vs. vLLM's 64.06 ms (+2.39%). The gap is +5.64% at 3B and +11.41% at 1B.
  - Agentic workflows: 1.3-3.4x higher throughput.
  - Attention sink: over 30x higher throughput than StreamingLLM.
  - Adaptive batching: up to 17x the throughput of eager execution.
  - Per-call overhead: under 30 µs for control-layer calls and 10-300 µs for inference-layer calls.
  - The largest overhead is the lack of pipelined GPU sampling, about 1.32 ms per token.
- **Stated limitations.**
  - Security (side channels, DoS, logit exposure) is out of scope.
  - A single centralized scheduler feeds one backend.
  - When KvPages run out, the FCFS policy kills the most recently created inferlet.
  - Only Transformer models are supported, and the handlers only cover the Llama family.
- **Stated future work.**
  - Multi-node coordination and cache-aware placement.
  - **KvPage placement and migration across nodes** and fault tolerance.
  - Per-inferlet quotas, SLO-aware preemption, and **CPU/GPU KvPage swapping**.
  - Capability-based I/O and rate limits, and limiting or obfuscating logit exposure.

### Inferences
- Pie's inferlet state has two parts: Wasm linear memory plus virtual handles to host KvPages. Snapshotting or migrating an inferlet therefore requires co-checkpointing the host-side KvPages it references. Pie does not do this, and no Wasm C/R system (Q4) does either.
- Pie's response to KvPage pressure is to kill the inferlet. That is an obvious hook for suspend/resume: snapshot the Wasm instance, swap its pages to CPU or disk, and restore it later.
- Pie is evaluated on one datacenter GPU with no edge, heterogeneous, or multi-node setup.

### Gaps
- The last ~4.5k characters of the HTML (likely references and appendix) were not read.

## Q3: Production platforms: how inference is exposed

### Takeaway
In every production platform examined, the model runs **host-side**, in native or GPU engines outside the sandbox. Wasm or isolate guests call it through an import or binding: wasi-nn, Spin's `llm` interface, or Cloudflare's AI binding. No platform runs the transformer inside Wasm linear memory, and none snapshots or migrates inference state.

### Cited Findings
- **Cloudflare Workers AI / Infire** [BLOG, 27 Aug 2025]:
  - Infire is a Rust inference engine run as a "trusted bare-metal process," not Wasm. It exposes an OpenAI-compatible HTTP server built on hyper.
  - Hardware is Nvidia Hopper (H100 NVL). Infire is up to 7% faster than vLLM 0.10.0 when unloaded.
  - On ShareGPT at concurrency 200: about 40.9 req/s and 17,224 tok/s at 25% CPU, vs. vLLM at 38.4 req/s and 16,164 tok/s at 140% CPU. vLLM under gVisor used 250% CPU.
  - Cold start: weights are fetched from R2 and cached on the edge node, loaded with pinned memory and multi-stream async copies, and kernels are JIT-compiled in parallel. Llama-3-8B starts in just under 4 seconds from disk. Production GPU utilization is above 80%.
  - Source: [Cloudflare blog](https://blog.cloudflare.com/cloudflares-most-efficient-ai-inference-engine/)
  - The sandboxing angle is that gVisor CPU overhead was a stated motivation for Infire.
- **Cloudflare large models (2026)** [BLOG]. For Kimi K2.5, Cloudflare uses the Mooncake Transfer Engine and Store to move KV cache across GPUs. — [Cloudflare blog](https://blog.cloudflare.com/high-performance-llms/)
  - Disaggregated prefill and decode pools are reported only by a secondary source. — [secondary](https://site-one-liart-13.vercel.app/en/2026-05-04/cloudflare-infire-inference)
- **Fermyon Spin Serverless AI** [BLOG/docs]:
  - Launched in Sept 2023. The guest calls a host `llm` interface (`infer`, `generate-embeddings`, formerly `llm_infer`). — [Fermyon blog](https://www.fermyon.com/blog/introducing-fermyon-serverless-ai); [Spin docs](https://spinframework.dev/serverless-ai-api-guide)
  - On Fermyon Cloud, Civo supplied the GPUs. — [devclass](https://devclass.com/2023/09/06/fermyon-previews-new-spin-on-serverless-ai-via-wasm)
- **Akamai + Fermyon** [BLOG/news]:
  - Akamai acquired Fermyon, reported as December 2025. Spin stays open source, and SpinKube stays a CNCF project.
  - Akamai pitches "Fermyon Wasm Functions" running at the edge and routing to GPU inference in Akamai Inference Cloud (NVIDIA Blackwell). This is marketing language, not verified architecture.
  - Sources: [Akamai blog](https://www.akamai.com/blog/cloud/2025/nov/building-distributed-apps-akamai-fermyon-changing-game); [Akamai customer story](https://www.akamai.com/site/en/documents/customer-story/2025/fermyon.pdf); [The New Stack](https://thenewstack.io/akamai-edge-ai-inference/)
  - Note the date inconsistency: Akamai's blog URL is dated Nov 2025, while a report says the acquisition was Dec 2025.
- **WasmEdge / LlamaEdge** [REPO/docs]:
  - A Rust app compiled to Wasm calls wasi-nn. The WasmEdge GGML plugin embeds llama.cpp natively, with CUDA, Metal, or OpenBLAS builds.
  - The model is preloaded on the host via `--nn-preload default:GGML:AUTO:<model>.gguf`.
  - The plugin tracks llama.cpp upstream (e.g., build b1656 at one point).
  - Sources: [LlamaEdge repo](https://github.com/LlamaEdge/LlamaEdge); [WasmEdge docs](https://wasmedge.org/docs/develop/rust/wasinn/llm_inference); [Second State](https://www.secondstate.io/articles/wasmedge-ggml-plugin/)
- **wasmCloud / Fastly Compute.** Not researched in depth this session, so treat as gaps. Fastly's Lucet heritage is now in Wasmtime.

### Inferences
- The interface boundary is the same everywhere: guest code plus a host inference API. Weights are host-cached per node (Cloudflare's R2-to-node cache, LlamaEdge preload). They are not in guest memory, which is why sharing weights across sandboxes is "free" today, but only because the sandbox does not own them.
- No platform exposes KV-cache handles to guests (Pie does, in research). Session state for multi-turn or agentic use is therefore lost or recomputed when a Worker or Spin instance is evicted or rescheduled.

### Gaps
- I found no public docs on the internals of the Cloudflare AI binding (Worker-to-GPU routing), or on whether Akamai today runs Spin `llm` on edge GPUs or a central GPU pool.
- I found nothing on wasmCloud's wasi-nn provider or on any Fastly AI inference product.

## Q4: Wasm checkpoint/restore, live migration, snapshots and pre-initialization

### Takeaway
Wasm C/R now spans compiler instrumentation (Wanco, MVVM on WAMR AOT), self-hosted interpreters (Chiwawa), and runtime snapshots (Faasm, Granny). These systems are portable across ISAs and smaller or faster than CRIU. MVVM is the only one that claims to move LLM workspace state (KV-cache sync). It is an unrefereed preprint with internal inconsistencies, and none of these systems checkpoints GPU-resident state through a principled guest/host co-snapshot.

### Cited Findings
- **Wanco** (Raiki Tamura, Kyoto University) [WS + PR-workshop]:
  - An LLVM-based Wasm AOT compiler that instruments code to save and restore state in an ISA-independent snapshot format. It uses stackmaps to convert between machine state and Wasm state.
  - Supports ARMv8 and x86-64 Linux. Checkpoint is triggered with SIGUSR1, and snapshots are stored as JSON.
  - MPLR'25 reports about 36% average overhead (per the search summary). The IPSJ'24 paper reports smaller snapshots and faster save/restore than CRIU.
  - Sources: [MPLR'25](https://conf.researchr.org/details/icfp-splash-2025/mplr-2025-papers/1/Bringing-Together-Cross-ISA-Checkpoint-Restoration-and-AOT-Compilation-of-WebAssembly); [POPL'25 SRC](https://popl25.sigplan.org/details/POPL-2025-student-research-competition/25/Wanco-WebAssembly-AOT-Compiler-that-supports-Live-Migration); [AsiaLLVM'25 slides](https://www.llvm.org/devmtg/2025-06/slides/lightning-talk/tamura-webassembly.pdf)
- **MVVM** (Yang, Hu, Zheng, Zhao, Zhang, Xiang, Chu, Zhang, Quinn; arXiv 2410.15894 v2, Sept 2025) [PP]. Built on WAMR, about 15k LoC of C++ with about 500 LoC of AOT compiler changes.
  - **What it checkpoints:** State-saving code is injected at stable points. It checkpoints the Wasm stack, locals, linear memory, and instruction pointer.
  - **LLM state:** KV-cache preservation with incremental sync of about 12% of KV state (~50MB). Weights are loaded lazily, encrypted at rest, and decrypted in an enclave (TDX). Inference runs via wasi-nn on CPU, GPU, or TPU.
  - **Hardware:** M3 Max laptop, Xeon Gold 5418Y, and Xeon 6 with H100.
  - **Overheads:** 1.08x vs. native with TDX and 1.87x without, compared with 2.45x for hcontainer. Multi-threaded overhead is 1.17x for function-level and 1.34x for loop-level checkpointing.
  - **Migration:** 1.94x faster than CRIU and 18.71x faster than QEMU snapshots.
  - **4GB workspace:** About 900MB compressed. Checkpoint 2.1s, transfer 7.2s at 1Gbps, restore 1.8s, about 11s total.
  - **Replication:** Failover in about 200ms. Speculative execution gives up to 8.9x.
  - **Inconsistencies:** The model is described as 1.5B in one place and 7B in another, and the abstract's 94.2% figure does not match Table 3. There is no limitations section. How GPU or accelerator state and file descriptors are captured is not described.
  - Sources: [arXiv abs](https://arxiv.org/abs/2410.15894); [HTML v2](https://arxiv.org/html/2410.15894v2)
- **Chiwawa** (oss-fun) [REPO + talk]:
  - A self-hosted Wasm runtime (Wasm running on Wasm) that does checkpoint/restore and instrumentation regardless of the host's execution mode (interpreter, JIT, or AOT), so it can migrate across runtimes like Wasmtime and WasmEdge.
  - Run with `--cr`, trigger a checkpoint by creating a `checkpoint.trigger` file, and restore with `--restore`.
  - The author admits significant overhead and aims for 1.3-1.4x of interpreter speed. The slide benchmark numbers were ambiguous in the snippet.
  - Sources: [repo](https://github.qingwei-s.workers.dev/oss-fun/chiwawa); [slides](https://speakerdeck.com/chikuwait/wasm-meetup-jp)
- Other C/R prototypes:
  - WAMR checkpoint/restore discussion — [Zulip](https://bytecodealliance.github.io/zulip-archive/stream/290350-wamr/topic/checkpoint-restore.html)
  - `csegarragonz/wamr-cr`, a WAMR C/R proof of concept by the Granny author — [index](https://awesome.ecosyste.ms/projects/github.com%2Fcsegarragonz%2Fwamr-cr)
  - wazero has an experimental checkpoint API — [code mirror](https://git.secluded.site/crush-mirror/blob/enhanced-keeb/vendor/github.com/tetratelabs/wazero/experimental/checkpoint.go)
- **Agent sandbox C/R (non-Wasm), adjacent:**
  - Crab (arXiv 2604.28138) is a semantics-aware host-side C/R runtime for agent sandboxes. It reports that over 75% of agent turns produce no recovery-relevant state. — [summary](https://chatpaper.com/de/chatpaper/paper/274071)
  - arXiv 2608.22928 studies when agents can safely checkpoint, fork, restore, or merge. — [arXiv](https://arxiv.org/pdf/2608.22928)
  - These suggest that semantic, selective checkpointing of agent state is an active 2026 topic.
- **Snapshot and pre-initialization:**
  - Faasm Proto-Faaslets restore from initialized snapshots. — [ATC'20](https://www.usenix.org/conference/atc20/presentation/shillaker)
  - Granny spawns Granules from snapshots. — [NSDI'25](https://www.usenix.org/conference/nsdi25/presentation/segarra)
  - Wasmtime's pooling allocator pre-reserves memories, tables, and stacks for N instances, which requires a very large virtual address space reservation. It is off by default. — [Wasmtime docs](https://docs.wasmtime.dev/examples-fast-instantiation.html); [PoolingAllocationConfig](https://docs.wasmtime.dev/api/wasmtime/struct.PoolingAllocationConfig.html)
  - Wasmtime's CoW memory images defer copying data segments until first write (memfd/madvise-based, PR #3697, 2022). — [Wasmtime docs](https://docs.wasmtime.dev/examples-fast-instantiation.html); [PR 3697](https://github.com/bytecodealliance/wasmtime/pull/3697)
  - CVE-2022-39393: a reused pooled linear memory could leak the previous instance's initial heap snapshot. This is an isolation hazard of slot reuse. — [CVE](https://www.miggo.io/vulnerability-database/cve/CVE-2022-39393)
  - Wizer pre-initialization snapshots the state of an instance after init into a new Wasm module. — [Wizer repo](https://github.com/bytecodealliance/wizer) (repo not fetched this session)

### Inferences
- **What the closest prior work does NOT do:**
  1. Wanco and Chiwawa migrate only pure Wasm state, with no host resources or accelerators.
  2. MVVM claims KV sync but gives no mechanism for guest/host-consistent snapshots of wasi-nn graph or context state, and it is unrefereed.
  3. Pie virtualizes KV pages behind handles, which makes co-migration possible, but it neither snapshots nor migrates.
  4. Faasm and Granny snapshot Wasm and migrate Granules, but only for CPU HPC/MPI workloads.
- That leaves an open space: **a consistent cut across Wasm guest state and host-owned inference state** (KV pages, sampler RNG, partially decoded tokens), with heterogeneous edge-to-cloud restore (different GPUs, quantizations, or page sizes).
- Wasmtime's CoW images and pooling give microsecond-scale guest instantiation. The cold-start bottleneck for AI is therefore host weight loading (Cloudflare: about 4s for 8B), not the sandbox.

### Gaps
- I did not obtain Wasmtime's exact CoW and pooling instantiation microbenchmark numbers (PR 3697 tables).
- I did not verify Wanco's 36% overhead baseline (relative to what?).
- I found no work that migrates wasi-nn execution contexts, or that evaluates cross-GPU-vendor KV restore.

## Q5: Memory sharing between Wasm instances and model-weight sharing

### Takeaway
Faasm-style shared regions and Pie's KvPage export/import are the only systems-research mechanisms for sharing large state across Wasm sandboxes. I found no study that measures model-weight or KV dedup density across Wasm sandboxes. Production platforms sidestep the problem by keeping weights host-side.

### Cited Findings
- Faaslets share memory regions between functions in the same address space while SFI isolates private memory. This yields 10x less memory for ML training. — [ATC'20](https://www.usenix.org/conference/atc20/presentation/shillaker)
- Granny runs all Granules on a VM in a single host process, and one Wasm abstraction supports thread semantics (shared memory) and process semantics. — [NSDI'25](https://www.usenix.org/conference/nsdi25/presentation/segarra)
- Pie lets inferlets share KvPages through export/import, with the control layer mapping virtual to physical pages. — [arXiv HTML](https://arxiv.org/html/2510.24051)
- Browser context: Mozilla.ai lists "shared model weights across WASM instances" and SharedWorker multi-tab model sharing as goals, not measured results. — [Mozilla.ai blog](https://blog.mozilla.ai/3w-for-in-browser-ai-webllm-wasm-webworkers/)
- Non-Wasm analogue: SeSeMI (serverless inference in SGX enclaves) has threads in one enclave share model pages, while separate sandboxes each hold their own copy. — [arXiv 2412.11640](https://arxiv.org/pdf/2412.11640)

### Inferences
- An opening exists for a **Wasm-native, CPU/edge-resident weight store**: read-only, CoW-mapped weights shared across many tenant sandboxes, for example via multi-memory or a host-mapped read-only memory, with per-tenant KV pages. This matters most for CPU and NPU edge nodes, where host-side GPU engines like Infire are not available.
- The CVE-2022-39393 class of bugs shows the isolation risk of slot or page reuse. Any shared weight or KV design needs a scrubbing or attestation story, since Pie flags side channels and logit leakage as open.

### Gaps
- I did not research the status of the multi-memory, shared-everything-threads, or component-model resource-sharing proposals in this session.
- I found no quantitative density study (tenants per GB) for Wasm-hosted LLM inference.

## Q6: Open problems stated by these works, and research gaps

### Takeaway
Stated future work points to KV placement and migration, swapping, multi-node scheduling, and security of logit and I/O exposure (Pie), along with portable C/R at lower overhead (Wanco, Chiwawa). Unstated but clear gaps are guest/host co-checkpointing of inference state, edge heterogeneity, and weight and KV density across sandboxes.

### Cited Findings
- **Pie future work:** distributed coordination, cache-aware placement, KvPage migration across nodes, fault tolerance, CPU/GPU KvPage swapping, quotas, SLO preemption, and capability-based I/O with logit obfuscation. — [arXiv HTML](https://arxiv.org/html/2510.24051)
- **Pie limitations:** a single centralized scheduler, the most recent inferlet killed under KV pressure, and only the Llama family supported. — [arXiv HTML](https://arxiv.org/html/2510.24051)
- **Chiwawa:** significant overhead remains. — [slides](https://speakerdeck.com/chikuwait/wasm-meetup-jp)
- **Wasm vs. Firecracker:** Wasm loses on complex workloads. — [arXiv 2509.09400](https://arxiv.org/pdf/2509.09400)
- **wasi-nn study:** the ecosystem is immature, and native backends hurt portability. — [Springer](https://link.springer.com/chapter/10.1007/978-3-032-02138-0_23)
- **MVVM:** checkpoints happen only at instrumented points, and attestation of accelerator computation is only conceptual. — [arXiv HTML v2](https://arxiv.org/html/2410.15894v2)
- **Crab:** most agent turns need no checkpoint, which motivates semantic or selective C/R. — [summary](https://chatpaper.com/de/chatpaper/paper/274071)

### Inferences
These are candidate research ideas and gaps, my synthesis rather than cited claims:
1. **Suspend/resume inferlets instead of killing them.** Co-snapshot Wasm linear memory with the referenced KV pages (spilled to host or disk) to replace Pie's kill-on-pressure policy. Evaluate on memory-constrained edge GPUs or NPUs.
2. **Edge-to-cloud live migration of LLM sessions with a consistent cut.** Combine ISA-independent Wasm snapshots (Wanco or Chiwawa style) with a portable KV representation. Handle the fallback when the target has a different model quantization or attention kernel: recompute prefill vs. transfer KV, chosen by bandwidth. MVVM gestures at this but without rigor.
3. **Density via shared read-only weights plus per-tenant KV in Wasm on CPU edge nodes.** Measure tenants per GB vs. containers and gVisor (Cloudflare documented gVisor CPU cost).
4. **Proto-inferlet snapshots.** Use Wizer-style pre-initialized inferlets and shared prefix-KV snapshots (a system prompt prefilled once and CoW-shared) to hide cold start, analogous to Proto-Faaslets but for KV state.
5. **Semantic selective checkpointing for agentic Wasm workloads.** Apply Crab's insight to Pie or MVVM-style inferlets.

### Gaps
- I did not confirm that no 2025-2026 SOSP, OSDI, or EuroSys paper already does guest+KV co-migration for Wasm. A targeted search of 2026 proceedings (OSDI'26, ATC'26, EuroSys'26, SoCC'26) is recommended before claiming novelty.
- I did not check other Pie follow-ups or citing papers from 2026.
