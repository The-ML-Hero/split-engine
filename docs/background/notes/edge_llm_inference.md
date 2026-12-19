# Edge / Resource-Constrained LLM and DNN Inference Systems (2023-2026), with Multi-Tenancy

Scope note: about 17 searches and fetches. Venue labels are **[PR: venue]** for peer-reviewed work confirmed in this session, **[Preprint]** for arXiv-only work, and **[venue unverified]** where a venue is recalled from prior knowledge and was not confirmed here. Numbers are the authors' own claims unless stated otherwise.

## 1. On-device LLM inference beyond memory (flash/SSD offload, sparsity, KV offload, MoE)

### Takeaway
"Model bigger than RAM" inference is a crowded, fast-moving area. Most work exploits activation sparsity or layer-wise prefetching, comes mostly from the IPADS/SJTU, Apple and CityU groups plus Jetson/smartphone studies, and is built on llama.cpp. Single-tenant weight offload is largely solved. What remains open is (a) KV-cache offload for long context, (b) behavior when several processes compete for the same page cache, and (c) offload inside sandboxed runtimes such as Wasm, which have linear memory and no mmap. None of the papers found evaluate (b) or (c).

### Cited Findings
- **LLM in a flash (Apple)**: arXiv 2312.11514. It stores weights in flash and loads them on demand, using "windowing" and "row-column bundling" to read larger contiguous chunks. — [arXiv](https://arxiv.org/pdf/2312.11514). Venue: often cited as ACL 2024 [venue unverified; the search did not confirm it].
- **PowerInfer-2** (SJTU IPADS): smartphone inference with neuron-cluster granularity and I/O pipelining. It reports a 48.97x prefill speedup over LLMFlash on a OnePlus 12 with 512-token prompts and positions itself as fixing LLMFlash's limits on mobile. — [alphaxiv 2406.06282](https://www.alphaxiv.org/abs/2406.06282); [ResearchGate](https://www.researchgate.net/publication/381307075_PowerInfer-2_Fast_Large_Language_Model_Inference_on_a_Smartphone). [Preprint; I recall no peer-reviewed venue.] The original PowerInfer (consumer GPU, hot/cold neurons) is commonly cited as SOSP 2024 [venue unverified].
- **FlexInfer** [PR: EuroMLSys '25, ACM DOI 10.1145/3721146.3721961]: an offloading framework built on llama.cpp (828 LoC C/C++). It combines asynchronous prefetching, balanced memory locking and flexible tensor preservation. The evaluation simulates constrained devices with **cgroups and taskset**, which matches the student's setup. The default prefetch window is 3 layers, and the paper claims up to 12.5x over existing methods. — [arXiv 2503.03777](https://arxiv.org/pdf/2503.03777); [EuroMLSys PDF](https://euromlsys.eu/pdf/euromlsys25-38.pdf); [ACM](https://dl.acm.org/doi/pdf/10.1145/3721146.3721961)
- **NeuroPrefetcher** [Preprint, arXiv 2608.22643, 2026]: after layer 0, a single predictor forecasts the active-neuron masks for all downstream MLP layers, so the full I/O schedule is known up front. This contrasts with DejaVu-style per-layer predictors. On a Jetson AGX Orin with a Samsung 990 PRO SSD it reports 7.9-12.0x over llama.cpp (3.22 vs 0.34 tok/s at mem=14G). — [arXiv html](https://arxiv.org/html/2608.22643)
- **KVSwap** [PR: APSys '25 (ACM SIGOPS Asia-Pacific Workshop on Systems); arXiv 2511.11907] by Zhang, Xia and Wang. It offloads the full KV cache to disk on unified-memory mobile and embedded devices. A compact in-memory structure predicts which entries to preload, disk I/O overlaps with compute, and read patterns are reshaped to reduce NAND read amplification. Motivation: a 4B model with batched inputs over 16K tokens already overflows device memory. A secondary source says it is built on FlexGen and compared against ShadowKV (lower confidence). — [arXiv](https://arxiv.org/abs/2511.11907); [ACM](https://dl.acm.org/doi/10.1145/3745756.3809234); [Lacuna summary](https://lacuna.tiptreesystems.com/work/kvswap-disk-aware-kv-cache-offloading-for-long-context-on-device-inference/wrk_fdb457e095503ebeccccdb05ff2f995c)
- **FLINT** [Preprint, arXiv 2608.25062]: uses high-bandwidth flash for capacity-scalable LLM inference. This shows flash offload is moving toward hardware co-design. — [arXiv](https://arxiv.org/pdf/2608.25062)
- **MoE offloading**: MoE-Infinity (arXiv 2401.14361; a later title is "Efficient MoE inference on personal machines with sparsity-aware expert cache") [venue unverified]. ProMoE (arXiv 2410.22134) uses proactive expert caching. MoE-Lightning (arXiv 2411.11217) targets memory-constrained GPUs. EStream (arXiv 2609.06551) does MoE prefill via "expert virtualization" on mobile NPUs. SeqMoE (arXiv 2609.12978) does predictive, graph-compatible MoE offloading. EdgeMoE appears under two titles ("Fast On-Device Inference of MoE-based LLMs" / "Empowering Sparse LLMs on Mobile Devices") and its venue was not confirmed. — [ProMoE](https://arxiv.org/pdf/2410.22134); [MoE-Lightning](https://arxiv.org/pdf/2411.11217); [EStream](https://arxiv.org/pdf/2609.06551); [SeqMoE](https://arxiv.org/pdf/2609.12978)
- **Counterpoint study**: "Does Mixture-of-Experts Actually Help Inference on Consumer and Edge Hardware? An Empirical Study" [Preprint, arXiv 2606.21428]. Its title signals skepticism about MoE gains on consumer and edge hardware; I did not read the content. — [arXiv](https://arxiv.org/pdf/2606.21428)
- **llama.cpp mmap under memory pressure**: I found no peer-reviewed study. Anecdotal evidence:
  - Mapped pages get evicted and thrash when RAM is short. — [GoPenAI blog](https://blog.gopenai.com/running-oversized-gguf-llms-on-low-ram-hardware-using-system-memory-mapping-da11e2db6106)
  - On a DGX Spark, loading gpt-oss-120b took 1m44s with mmap vs 56s with --no-mmap. — [NVIDIA forum](https://forums.developer.nvidia.com/t/very-slow-mmap-on-dgx-spark-that-affects-model-loading-questions-to-nvidia/349886)
  - A llama.cpp fork claims stock mmap evicts hot MoE expert pages and that madvise prefetch hints give about 2.4x (0.57 vs 0.24 tok/s on an 8GB MacBook). — [Expert Sniper page](https://good23hfaccelerating.pages.dev/waltgrace/llama-cpp-expert-sniper)
  - The original rationale for mmap is in Justine Tunney's 2023 post. — [justine.lol/mmap](https://justine.lol/mmap)
  - prima.cpp notes that llama.cpp pins only small KV and compute buffers, and that page-cache memory is reclaimable, so footprint numbers overstate real pressure. — [prima.cpp arXiv](https://arxiv.org/pdf/2504.08791)
- **Measurement**: "Are We There Yet? A Measurement Study of Efficiency for LLM Applications on Mobile Devices" (arXiv 2504.00002). — [arXiv](https://arxiv.org/pdf/2504.00002). "Cloud to Edge: Benchmarking LLM Inference on Hardware-Accelerated Single-Board Computers" (arXiv 2604.24785) covers Pi-class hardware. — [arXiv](https://arxiv.org/pdf/2604.24785)

### Inferences
- Every system above assumes one model in one native process with direct mmap/O_DIRECT access. Wasm linear memory cannot mmap files in standard WASI. As a result, weight streaming or offload "inside a Wasm sandbox" (or across the host boundary via wasi-nn) is an unexplored design point. It is CPU-feasible and maps onto FlexInfer's cgroup-based evaluation method.
- FlexInfer (EuroMLSys) and KVSwap (APSys) show that workshop-tier venues accept llama.cpp-extension papers of under 1K LoC. That is a realistic 3-month target.

### Gaps
- I could not confirm venues for LLM in a flash, PowerInfer, PowerInfer-2, EdgeMoE or MoE-Infinity in this session.
- No rigorous study of llama.cpp mmap behavior when *several* processes or tenants share the page cache.

## 2. Multi-tenant / multi-model edge inference, LoRA serving, LLM-as-a-system-service, isolation

### Takeaway
Multi-tenancy on edge is studied as a scheduling and memory problem: model swapping, adapter caching and KV-context swapping. Security and performance isolation between tenants is almost never addressed. Systems either share one process (EdgeLoRA on llama.cpp slots, LLMaaS as an OS service) or rely on containers. This is the clearest opening for a Wasm-based angle.

### Cited Findings
- **Edge-MultiAI** [Preprint arXiv 2211.07130; peer-reviewed venue unverified] by Zobaed, Mokhtari, Champati, Kourouma and Salehi. It loads quantized vs high-precision models dynamically and proactively, and claims at least 2x multi-tenancy and about 60% more warm starts with no major accuracy loss. — [arXiv](https://arxiv.org/abs/2211.07130)
- **SwapLess** (DCOSS-IoT 2026): "Collaborative Processing for Multi-Tenant Inference on Memory-Constrained Edge TPUs", an adaptive TPU-CPU collaborative inference system. A queueing-model controller handles dynamic multi-tenant workloads and avoids host-accelerator swapping, since naive CPU/TPU partitioning can worsen latency. A LinkedIn profile reports a Best Paper Award. Only a secondary source (the LinkedIn profile) was found; no official proceedings page was found. — [LinkedIn](https://www.linkedin.com/in/ayush-a-gupta/)
- **Model swapping**:
  - SwapNet [PR: IEEE TMC 2024] swaps DNN blocks for edge AI. — [PDF](https://www.cs.cityu.edu.hk/~zhenjili/2024-TMC-SwapNet.pdf)
  - FusedInf [Preprint, arXiv 2410.21120] fuses multiple models into one DAG for faster swapping in serverless edge inference. — [arXiv](https://arxiv.org/html/2410.21120)
  - Engine-agnostic LLM hot-swapping [PR: CANOPIE-HPC 2025]. — [PDF](https://www.dpss.inesc-id.pt/~rbruno/papers/rstoyanov-canoppie25.pdf)
  - Energy-aware EdgeAI model swapping. — [ResearchGate](https://www.researchgate.net/publication/385836183_Towards_Low-Cost_and_Energy-Aware_Inference_for_EdgeAI_Services_via_Model_Swapping)
- **EdgeLoRA** [PR: MobiSys 2025] (Shen, He et al., UMD): multi-tenant LoRA serving on edge, built on llama.cpp's slot-based batching. It combines an adaptive adapter router, a heterogeneous memory pool and batched LoRA. It reports 2-4x throughput over llama.cpp (figure from a secondary summary). — [arXiv 2507.01438](https://arxiv.org/pdf/2507.01438); [MobiSys 2025 accepted papers](https://www.sigmobile.org/mobisys/2025/accepted_papers/). Follow-on code addresses adapter-loading and LoRA output-accumulation bottlenecks on Jetson. — [GitHub](https://github.com/sco-edge/EdgeLoRA-Bottleneck-Mitigation). POLAR [Preprint arXiv 2604.16583] uses online learning for LoRA adapter caching and routing in edge serving. — [arXiv](https://arxiv.org/pdf/2604.16583)
- **LLM as a System Service (LLMS)** (Yin, Xu, Li, Liu; arXiv 2403.11805): treats the KV cache as persistent per-app context and decouples it from app memory. It uses chunk-wise, globally optimized KV compression and swapping, tolerance-aware compression and IO-recompute pipelined loading. It claims up to 2 orders of magnitude lower context-switch latency. — [arXiv](https://arxiv.org/abs/2403.11805). Venue: commonly cited as MobiCom 2024 [venue unverified].
- **Libra / "An Efficient Context Management System for On-Device LLMaaS"** [PR: ACM, DOI 10.1145/3774906.3800479; exact venue unconfirmed]: global per-app limits on the number of contexts and on context length. — [ACM](https://dl.acm.org/doi/10.1145/3774906.3800479)
- **ELMS, Elastic On-Device LLM Service** (arXiv 2409.09071): each app sends an SLO with its prompt, and the service adapts model size and prompt length to meet it. — [arXiv](https://arxiv.org/pdf/2409.09071). Venue: commonly cited as MobiCom 2025 [venue unverified].
- **Isolation evidence**:
  - The llama.cpp server has no built-in multi-tenant isolation, so isolation has to come from containers or processes (secondary blog). — [markaicode](https://markaicode.com/architecture/llamacpp-architecture/)
  - A CEUR-WS deployment paper recommends one llama.cpp server process per agent, with CPU affinity and NUMA pinning. — [CEUR Vol-4164](https://ceur-ws.org/Vol-4164/paper11.pdf)
  - A tool for automating multi-tenancy performance evaluation on edge compute nodes. — [UCY PDF](https://linc.ucy.ac.cy/assets/files/publications/pdfs/Georgiou25.pdf)
- **Wasm isolation for inference**:
  - "WebAssembly with wasi-nn for Edge ML Inference: Experiences and Lessons Learned" [PR: ECSA 2025, Springer]. It builds a Rust prototype for "isolated inference at the edge", finds the wasi-nn ecosystem immature and dependent on native libraries (which hurts portability), and finds Wasm overhead insignificant because wasi-nn calls native backends. — [Springer](https://link.springer.com/chapter/10.1007/978-3-032-02138-0_23)
  - WASMBOX [PR: IEEE Trans. (computer.org EC 2025)] is a Wasm runtime for multi-tenant embedded systems. — [CSDL](https://www.computer.org/csdl/journal/ec/2025/02/10562203/1XSjAMXshig)
  - "Exploring and Exploiting the Resource Isolation Attack Surface of WebAssembly Containers" [Preprint arXiv 2509.11242]; content not read. — [arXiv](https://arxiv.org/pdf/2509.11242)
  - WAVEN [PR: NDSS 2025] does Wasm memory virtualization in enclaves. — [NDSS PDF](https://www.ndss-symposium.org/wp-content/uploads/2025-746-paper.pdf)
  - "Serverless Everywhere: Wasm workflows across browser/edge/cloud" [Preprint arXiv 2512.04089]. — [arXiv](https://arxiv.org/pdf/2512.04089)
- **WebLLM** [Preprint arXiv 2412.15803]: in-browser LLM using WebGPU for GPU work and Wasm for the CPU path. It retains about 80% of native MLC-LLM decode throughput on an M3 Max. — [arXiv](https://arxiv.org/abs/2412.15803)

### Inferences
- There is a gap between two literatures:
  - Edge LLM multi-tenancy (EdgeLoRA, LLMaaS, ELMS) is efficient but has weak isolation: shared process or OS service.
  - Wasm isolation work (wasi-nn ECSA'25, WASMBOX) has strong isolation but is not LLM-aware: no KV, adapter or weight sharing.

  A "Wasm-isolated multi-tenant LLM/adapter serving on CPU edge nodes" system would combine them. Example design: tenants in Wasm sandboxes share read-only base weights through the host and a wasi-nn backend, with per-tenant KV/LoRA quotas and fair scheduling. I found no paper doing this.
- The ECSA'25 finding that "overhead is insignificant because the backend is native" means the research question is *not* raw Wasm speed. It is resource accounting and isolation across the host boundary: memory, CPU time and KV attributed to each tenant.

### Gaps
- No primary source for SwapLess (paper PDF or proceedings) was found.
- Venues for LLMS, ELMS and Edge-MultiAI not confirmed.
- No paper found measuring cross-tenant side channels or performance interference for LLMs inside Wasm.

## 3. CPU-based LLM serving, scheduling and interference

### Takeaway
CPU LLM serving is under-studied compared to GPU serving. There are a few configuration and scheduling papers (Sandwich) and characterizations of host-CPU interference in GPU serving. A study of interference between co-located llama.cpp instances on shared consumer CPUs (memory bandwidth, LLC, cgroup quota effects) appears to be missing. It is cheap to do on a Ryzen 5800H plus lab PCs.

### Cited Findings
- **Sandwich** [Preprint arXiv 2507.18454]: joint configuration search and hot-switching for CPU LLM serving. It cites llama.cpp as a baseline and identifies prefill-decode interference between co-located instances. — [arXiv](https://arxiv.org/pdf/2507.18454)
- **Host-CPU co-location interference in single-GPU LLM serving** [Preprint arXiv 2609.05425]: covers eight CPU workloads, OS-level protections, three LLMs and two frameworks. Co-location badly hurts serving even without GPU memory oversubscription, and no single protection strategy wins on every metric. — [arXiv](https://arxiv.org/html/2609.05425)
- **CPU-induced slowdowns in multi-GPU LLM inference** [Preprint arXiv 2603.22774]: tokenization and IPC become bottlenecks when cores are contended in multi-tenant clusters. — [arXiv](https://arxiv.org/html/2603.22774v1)
- **CPU-only llama.cpp deployment** [PR: CEUR-WS workshop]: practical guidance (process per agent, pinning). — [CEUR](https://ceur-ws.org/Vol-4164/paper11.pdf)
- FlexInfer's use of cgroups/taskset to emulate constrained devices is accepted methodology at a peer-reviewed workshop. — [EuroMLSys PDF](https://euromlsys.eu/pdf/euromlsys25-38.pdf)

### Inferences
- Decode on CPU is memory-bandwidth-bound, so co-located tenants interfere mainly through DRAM bandwidth and LLC rather than cores. CPU quotas (cgroup cpu.max) may therefore poorly predict per-tenant tokens/s. This is a hypothesis to test, not a sourced result.

### Gaps
- No peer-reviewed characterization of multi-instance llama.cpp interference or cgroup-quota effects on consumer CPUs was found.

## 4. Distributed inference across multiple weak edge devices

### Takeaway
Pipeline and hybrid parallelism across LAN devices is an active, increasingly crowded area. Three lines exist: Galaxy (INFOCOM'24) for heterogeneity-aware planning, EdgeShard for sharding, and prima.cpp for home clusters with disk offload. Weak spots are fault tolerance and churn (devices leaving or joining), multi-tenant sharing of the cluster, and portability across heterogeneous ISAs (x86 + ARM). A Wasm runtime could plausibly address all three.

### Cited Findings
- **Galaxy** [PR: IEEE INFOCOM 2024]: pools idle resources on heterogeneous devices using hybrid model parallelism and heterogeneity-aware planning. Up to 2.5x end-to-end latency reduction. — [arXiv 2405.17245](https://arxiv.org/pdf/2405.17245); [Semantic Scholar](https://www.semanticscholar.org/paper/Galaxy:-A-Resource-Efficient-Collaborative-Edge-AI-Ye-Du/4047a1a6bca0d13ad185b4e425de011b99300511)
- **EdgeShard** (arXiv 2405.14371): shards an LLM across collaborative edge devices. Up to 50% lower latency and about 2x throughput on Llama2. — [arXiv](https://arxiv.org/abs/2405.14371). Venue: commonly cited as IEEE IoT Journal [venue unverified].
- **prima.cpp** [Preprint arXiv 2504.08791]: runs 30-70B models on heterogeneous, low-resource home clusters. It uses "pipelined-ring parallelism" to overlap disk I/O (mmap) with compute and a heterogeneity-aware layer assignment. It claims 5-17x lower TPOT than llama.cpp, exo and distributed-llama, and reports that exo and dllama do not support 14-65B and hit OOM at 70B. — [arXiv](https://arxiv.org/abs/2504.08791)
- **CoFormer** [Preprint arXiv 2508.20375]: collaborates with heterogeneous edge devices for scalable transformer inference. — [arXiv](https://arxiv.org/html/2508.20375). A communication-efficient multi-device transformer inference paper [Preprint arXiv 2505.19342] targets the network bottleneck. — [arXiv](https://arxiv.org/html/2505.19342v1)
- **EdgeSpec**: distributed speculative decoding at the edge. — [ResearchGate](https://www.researchgate.net/publication/398561659_EdgeSpec_Distributed_Speculative_Decoding_for_Large_Language_Models_at_Edges). **Federated Attention** [Preprint arXiv 2511.02647] covers collaborative LLM inference over edge networks. — [arXiv](https://arxiv.org/pdf/2511.02647)
- **DeTransformer**: secondary sources say it restructures Transformer blocks for distributed execution; venue not confirmed. exo and distributed-llama are open-source projects that appear mainly as baselines in prima.cpp. — [prima.cpp](https://arxiv.org/pdf/2504.08791)

### Inferences
- The student's roughly 10 weak lab PCs plus a Pi plus a laptop form exactly a heterogeneous "home cluster". prima.cpp and exo are reproducible baselines.
- Candidate contributions:
  - fault tolerance: re-planning layers when a node dies, or checkpointing and migrating KV between pipeline stages;
  - x86/ARM heterogeneity with one portable binary (Wasm);
  - multi-tenant sharing of one pipeline cluster across many users.

  The search found none of these covered by the papers above.

### Gaps
- Fault tolerance and churn handling are not covered in any paper found, though I did not search deeply for it.
- Network bottleneck quantification on 1 GbE vs Wi-Fi was not extracted from the papers.

## 5. Edge handover / LLM session (KV) migration

### Takeaway
This is a brand-new (2026) cluster of preprints framed in RAN and telecom terms (AI-RAN, backhaul). All three use GPU and vLLM-style setups and are framed as network optimization. CPU-edge, sandbox-level live migration of an LLM session (KV + runtime state) is open. Wasm's portable, snapshot-able state makes it a natural fit.

### Cited Findings
- **ImpactHO** [Preprint arXiv 2608.10545] (Kim et al.): importance-ordered partial KV transfer during simultaneous multi-user handovers. Over 93.7% average accuracy within a 500 ms transfer window, within 0.5 pp of the full-cache ceiling. — [arXiv](https://arxiv.org/abs/2608.10545)
- **Pallas** [Preprint arXiv 2608.16477] (Ding et al.): proactive KV migration for AI-RAN. The target rebuilds the stable prefix by local prefill while the source streams KV for the recent suffix. It uses a vLLM prototype and reduces interruption time vs target-side recovery. — [arXiv](https://arxiv.org/abs/2608.16477)
- **ctHO** [Preprint arXiv 2603.28018] (Lee et al.): jointly picks prefill length and schedules backhaul KV delivery to minimize worst-user handover delay. — [arXiv](https://arxiv.org/abs/2603.28018)

### Inferences
- All three treat recompute-vs-transfer as the core trade-off. On CPU edge nodes prefill is slow, which shifts that trade-off: transfer is favored more often than on GPUs. Wasm snapshots could migrate the full session, not just the KV. This is a plausible small-paper niche, but it overlaps with Section 2's LLMaaS context swapping.

### Gaps
- No peer-reviewed versions yet. No CPU-only or real-testbed (non-simulated) handover study was found.

## 6. Open problems named in 2025-2026 surveys

### Takeaway
The surveys name similar open problems: heterogeneity, multi-device collaboration limits, multi-model/multi-tenant serving, security/privacy, and energy. None of the surveys checked mentions WebAssembly or tenant isolation explicitly.

### Cited Findings
- **"Network Edge Inference for LLMs: Principles, Techniques, and Opportunities"** [Preprint arXiv 2604.22906, Apr 2026] (Chen, Zhu, Wang, Shin, Nallanathan, Niyato). Its directions are "scalable serving for multi-model and multimodal LLMs", "secure and privacy-preserving execution" and "green inference". It names device heterogeneity as a distinctive challenge and says multi-user edge settings are rarely covered by prior surveys. WebAssembly, CPU-only inference and fault tolerance are not mentioned in the first half; only the first ~100K of ~192K characters were read. — [arXiv](https://arxiv.org/html/2604.22906v1)
- **"Efficient Inference for Edge LLMs: A Survey"** [PR: Tsinghua Science and Technology, 2025]: single-device vs multi-device taxonomy, with open challenges including limits of multi-device collaboration. — [SciOpen PDF](https://www.sciopen.com/local/article_pdf/10.26599/TST.2025.9010166.pdf)
- **"GenAI at the Edge: Comprehensive Survey"** [Preprint arXiv 2502.15816]: names personalization and security across distributed edge nodes as persistent challenges. — [arXiv](https://arxiv.org/html/2502.15816v1)
- **"Empowering Edge Intelligence: Survey on On-Device AI Models"** [Preprint arXiv 2503.06027]. — [arXiv](https://arxiv.org/abs/2503.06027)
- **"Collaborative Inference and Learning between Edge SLMs and Cloud LLMs: Survey... and Open Challenges"** [Preprint arXiv 2507.16731]. — [arXiv](https://arxiv.org/pdf/2507.16731)
- **"On-Device Language Models: A Comprehensive Review"** [Preprint arXiv 2409.00088]. — [arXiv](https://arxiv.org/html/2409.00088v1)
- The curated list awesome-mobile-llm tracks the field. — [GitHub](https://github.com/stevelaskaridis/awesome-mobile-llm)

### Inferences
**Crowded:**
- single-device sparsity and flash offload (PowerInfer family, LLMFlash, NeuroPrefetcher);
- MoE expert offloading (at least five 2024-2026 systems);
- edge-cloud collaborative and speculative decoding;
- pipeline sharding across devices (Galaxy, EdgeShard, prima.cpp, CoFormer).

**Partly solved:**
- multi-app context management on phones (LLMS, Libra, ELMS);
- multi-tenant LoRA on edge (EdgeLoRA, POLAR);
- model swapping (SwapNet, FusedInf, SwapLess).

**Open and CPU-feasible (no paper found):**
- (1) Isolation-aware multi-tenant LLM serving on CPU edge nodes, e.g. Wasm sandboxes sharing weights via wasi-nn with per-tenant KV/memory/CPU accounting.
- (2) Interference and quota characterization of co-located llama.cpp/Wasm inference on consumer CPUs.
- (3) Weight and KV offload under a Wasm linear-memory model, where there is no mmap.
- (4) Fault-tolerant, ISA-portable distributed inference across heterogeneous x86/ARM lab machines.
- (5) CPU-edge LLM session migration via runtime snapshots, contrasting with GPU-centric ImpactHO, Pallas and ctHO.

**Venue ladder for such work:** EuroMLSys, APSys, EdgeSys and other workshops, then SEC/ICDCS/MobiSys. These are inferred from where FlexInfer, KVSwap and EdgeLoRA landed.

### Gaps
- The full future-work sections of the Tsinghua S&T survey and the second half of arXiv 2604.22906 were not read.
- No 2026 MobiSys or MobiCom accepted-paper lists were checked for very recent competing work.
