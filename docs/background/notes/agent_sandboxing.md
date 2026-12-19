# Sandboxing and Execution Infrastructure for LLM Agents (Wasm, Edge, On-Device), 2023-2026

Source-type legend: [PR] = peer-reviewed, [PP] = arXiv preprint, [BLOG] = vendor/engineering blog, [DOC] = docs/README, [3P] = third-party press/aggregator.
Items marked "(not re-fetched this session)" are well-known papers cited from prior knowledge with their canonical URLs; the report writer should spot-check their numbers before quoting them.
Research budget was about 18 tool calls, so coverage is broad but some vendor numbers rest on secondary sources (flagged below).

## Q1. Agent code-execution sandboxes in practice: what is used, startup, memory, limitations

### Takeaway
Production agent sandboxes split into three tiers. (1) Firecracker/microVM or container-per-session platforms (E2B, Modal, Daytona, Fly Sprites, DeepSeek DSec, GKE Agent Sandbox) are Linux-compatible, start in roughly 100 ms to several seconds, and use tens to thousands of MB. (2) V8-isolate platforms (Cloudflare Dynamic Workers / Code Mode) start in a few ms and use a few MB, but are effectively JS-first. Python and Wasm are supported but explicitly slower for small snippets. (3) Wasm runtimes (Pyodide in browser or Deno, Wasmtime-hosted MCP tools such as Microsoft Wassette) give capability-style isolation, but they lack native-extension Python, have limited ecosystems, and come with almost no published performance numbers. The Wasm tier is the least measured.

### Cited Findings
**V8 isolates (Cloudflare)**
- Cloudflare Dynamic Workers (open beta 24 Mar 2026) run AI-generated code in V8 isolates. An isolate "takes a few milliseconds to start" and uses "a few megabytes" of memory, while containers take hundreds of ms and hundreds of MB. Cloudflare claims about 100x faster startup and 10-100x better memory efficiency than containers. [BLOG] — [Cloudflare: Dynamic Workers](https://blog.cloudflare.com/dynamic-workers)
- Dynamic Workers are JS-first. "Python and WebAssembly are supported but load and run more slowly for small snippets." No numbers are given. [BLOG] — [Cloudflare: Dynamic Workers](https://blog.cloudflare.com/dynamic-workers)
- The security model is capability-like. Generated code can only reach APIs passed in as `env` bindings (RPC stubs). `globalOutbound: null` blocks the network, and a Fetcher callback can inspect or inject credentials into egress. Cloudflare says V8 patches ship "within hours". [BLOG] — [Cloudflare: Dynamic Workers](https://blog.cloudflare.com/dynamic-workers)
- Pricing is $0.002 per unique Worker loaded per day plus CPU and invocations. No published limit on concurrent sandboxes. [BLOG] — [Cloudflare: Dynamic Workers](https://blog.cloudflare.com/dynamic-workers)
- Code Mode (Sept 2025): agents write TypeScript against typed APIs instead of making sequential MCP tool calls. Converting an MCP server to a TS API cut tokens by 81%. Cloudflare's own MCP server exposes the entire Cloudflare API via 2 tools in under 1,000 tokens. [BLOG] — [Cloudflare: Dynamic Workers](https://blog.cloudflare.com/dynamic-workers)
- Press repeats the "about 500 ms to under 5 ms" startup comparison (an analyst quote) and notes that "isolates are not full computers". [3P] — [VentureBeat](https://venturebeat.com/infrastructure/cloudflares-new-dynamic-workers-ditch-containers-to-run-ai-agent-code-100x); [InfoQ](https://infoq.com/news/2026/04/cloudflare-dynamic-workers-beta); [Worker Loader docs](https://developers.cloudflare.com/workers/runtime-apis/bindings/worker-loader)

**Firecracker / microVM / container platforms**
- E2B (Firecracker): its docs claim about 150 ms startup from a snapshot or template, which reviewers label vendor-stated, not independently measured. One comparison measured E2B create time at 717 ms. Resuming a paused sandbox takes about 1 s, and pausing takes about 4 s per GiB of RAM (E2B persistence docs, via secondary sources). [3P] — [SoftwareSeni comparison](https://www.softwareseni.com/e2b-daytona-modal-and-sprites-dev-choosing-the-right-ai-agent-sandbox-platform); [Fly.io: Sprites vs E2B vs Modal vs Daytona](https://fly.io/learn/sprites-vs-e2b-vs-modal-vs-daytona/); [Fly vs E2B](https://fly.io/learn/fly-vs-e2b/); [LogRocket comparison](https://blog.logrocket.com/comparing-ai-agent-sandbox-platforms-e2b-modal-daytona-and-more/)
- Firecracker itself: about 125 ms boot and under 5 MiB VMM overhead per microVM (NSDI'20). [PR] (not re-fetched this session) — [Agache et al., Firecracker, NSDI 2020](https://www.usenix.org/conference/nsdi20/presentation/agache). Practitioner reports show snapshot-restore sandboxes booting in about 28 ms. [BLOG] — [dev.to: 28ms Firecracker snapshots](https://dev.to/adwitiya/how-i-built-sandboxes-that-boot-in-28ms-using-firecracker-snapshots-i0k)
- Measured cold start for MCP tool sandboxes in Docker: across 32 environments (MCPBench tools, Playwright, Jupyter, Neo4j, ...), most initialize in about 2-4 s and heavy ones take about 20 s. [PP] — [SpecBox, arXiv 2607.23933](https://arxiv.org/html/2607.23933)
- Claude Code on SWE-rebench in containers: container plus agent initialization is 31-48% of end-to-end task time. Images are 2.9-17.3 GB (average 3.5 GB). [PP] — [AgentCgroup, arXiv 2602.09345](https://arxiv.org/html/2602.09345v3)
- Sandbox overhead of a transactional (fault-tolerant) coding-agent sandbox was about 1.82 s (14.5%) over a 4.69 s direct-execution baseline. [PP] — [arXiv 2512.12806](https://arxiv.org/html/2512.12806)
- NVIDIA's newer direction (2026) is OpenShell / NemoClaw: policy-based isolated sandboxes for autonomous agents, with optional hardware (BlueField) monitoring. Sources do not say Wasm is used. [BLOG/3P] — [NVIDIA blog: OpenShell](https://blogs.nvidia.com/blog/secure-autonomous-ai-agents-openshell); [eWeek](https://www.eweek.com/news/nvidia-ai-agent-safety-openshell-bluefield/)

**Wasm / Pyodide**
- NVIDIA guidance (Dec 16 2024, J. Lucas, AI Red Team): instead of `eval` on the server, ship HTML containing Pyodide (CPython-on-Wasm) plus the LLM code, and execute it in the user's browser. Packages come via micropip. Benefits: confinement in the browser sandbox, and malicious code often fails because dependencies are missing. The post gives no performance numbers and does not address resource limits or timeouts. It argues that regex filters and restricted Python runtimes are bypassable. [BLOG] — [NVIDIA: Sandboxing Agentic AI Workflows with WebAssembly](https://developer.nvidia.com/blog/sandboxing-agentic-ai-workflows-with-webassembly/); companion: [How code execution drives key risks in agentic AI](https://developer.nvidia.com/blog/how-code-execution-drives-key-risks-in-agentic-ai-systems)
- LangChain Sandbox (Pyodide in Deno) is now unmaintained or archived, and its README says not to use it in production. Security depends on Deno permission configuration (for example `allow_net` against SSRF). Pure-Python or Wasm-compatible packages work, but CPython C extensions such as torch do not. A secondary write-up recommends moving to backends with a full Linux shell. [DOC/3P] — [PyPI langchain-sandbox](https://pypi.org/project/langchain-sandbox); [Agent37 write-up](https://www.agent37.com/blog/langchain-sandbox); [tutorial noting C-extension limit](https://zeeklog.com/shi-yong-jsr-langchain-pyodide-sandbox-gou-jian-python-an-quan-sha-xiang-wan-zheng-ru-men-jiao-cheng)
- Pydantic's `mcp-run-python` is a Pyodide-in-Deno MCP server with Deno permissions, memory caps, timeouts and network allowlists. [DOC] — [mcp-run-python README](https://glama.ai/mcp/servers/@pydantic/mcp-run-python/blob/4f93a9261d5e9905cb3e93b4817bda7c3470ac00/README.md)
- Microsoft Wassette (Aug 2025, Azure Core Upstream, Rust, MIT) is built on Wasmtime. It reads a Wasm component's WIT exports and exposes them as MCP tools. Agents can fetch components from OCI registries on demand. Permissions are enforced through WASI capabilities plus a policy engine. MCP prompts and resources are unsupported. The FAQ advises testing before production. [BLOG/DOC] — [Microsoft OSS blog: Introducing Wassette](https://opensource.microsoft.com/blog/2025/08/06/introducing-wassette-webassembly-based-tools-for-ai-agents/); [Wassette concepts](https://microsoft.github.io/wassette/latest/concepts.html); [FAQ](https://microsoft.github.io/wassette/latest/faq.html); [The New Stack](https://thenewstack.io/wassette-microsofts-rust-powered-bridge-between-wasm-and-mcp)
- hyper-mcp (Extism-based Wasm plugin MCP server) and amla-sandbox: my searches returned no primary sources, so there are no verified details or numbers (see Gaps).

### Inferences
- Startup ladder (mixed vendor and measured numbers): V8 isolate about 1-5 ms < Firecracker snapshot restore about 28-150 ms < container about 50-500 ms < realistic MCP/tool container with image about 2-20 s. Real agent images (GBs) dominate, not the isolation mechanism. Wasm could win on image size and distribution, not only on boot.
- Cloudflare is the clearest production evidence that "sandbox per tool call" becomes viable when startup is in milliseconds. Its own admission that Python and Wasm are slower for small snippets is a concrete, unquantified gap: Pyodide cold start and package load cost.
- Wasm agent sandboxes (Pyodide, Wassette) are deployed with no published latency, memory or density numbers. That is a clear measurement gap.

### Gaps
- No primary-source numbers found for Pyodide cold start, memory per instance, or package-load time in agent settings. The NVIDIA, LangChain and Wassette sources give none.
- OpenAI Code Interpreter, Anthropic code execution tool, Modal and Daytona internals: not verified this session. Only secondary comparisons were found.
- hyper-mcp, amla-sandbox: no sources retrieved.
- E2B's 150 ms is vendor-stated. Independent measurements (717 ms create) disagree.

## Q2. Academic work on agent-systems efficiency (serving, tool-call latency, workload characterization, snapshot/fork, MVVM)

### Takeaway
Tool and environment execution is now shown to be a large fraction of agent latency: 13-24% for tools plus 31-48% for container init in AgentCgroup, and up to about 88-90% for CPU tool processing in the Georgia Tech/Intel study. Memory spikes during tool calls limit density more than CPU does. A new 2026 line of work (SpecBox, AOSpec, EAGER) hides sandbox and execution latency via speculation and prewarming, but all of it assumes Docker/containers. MVVM is the only Wasm-based agent-workspace system, and it is a preprint with weak methodology.

### Cited Findings
**Workload characterization**
- "A CPU-Centric Perspective on Agentic AI" (Georgia Tech + Intel, Nov 2025): CPU tool processing is up to 90.6% (v1) or 88% (v3) of end-to-end latency across Haystack RAG, Toolformer, ChemCrow, LangChain and SWE-Agent. For SWE-Agent, the tool share rose from 25% to 65% across two systems. Numbers differ across versions. [PP] — [arXiv 2511.00739v3](https://arxiv.org/html/2511.00739v3); [v1](https://arxiv.org/html/2511.00739v1)
- AgentCgroup (UCSC/VT/UConn, 2026), Claude Code on 144 SWE-rebench tasks:
  - Time split: LLM reasoning is 40-45% of end-to-end time, tools 13-24%, and OS-level (init plus tools) 55-60%.
  - Memory: baseline about 185 MB per agent, with peaks of 2-4 GB. Peak-to-average ratio is up to 15.4x (4,060 MB vs a 264 MB average). Memory can change by 2.9 GB within one second, and 98.5% of memory bursts occur during tool calls.
  - Density: on 128 GB only 32-64 concurrent agents fit, with CPU under 36%. "Memory, not CPU, is the concurrency bottleneck."
  - Mechanism: an eBPF controller (sched_ext plus memcg_bpf_ops) that throttles or freezes instead of OOM-killing. It achieves 100% survival vs 66% for the baseline, and cuts high-priority P95 allocation latency by 29%. No Wasm or edge content. [PP] — [arXiv 2602.09345](https://arxiv.org/html/2602.09345v3)
- "Agentic AI Workload Characteristics" (2026): ReAct-style agents are dominated by repeated LLM calls, but tool latency is substantial and workload-dependent. This is a counterpoint to the CPU-bottleneck framing. [PP] — [arXiv 2605.26297](https://arxiv.org/html/2605.26297v1)
- TraceLab (2026): average coding-agent tool-call latency is 16.8 s, with high variance by tool type. [PP] — [arXiv 2606.30560](https://arxiv.org/html/2606.30560v1)

**Sandbox-aware agent serving**
- SpecBox: speculative sandbox prewarming driven by the streaming LLM output (keyword and TF-IDF routers) plus a Markov next-sandbox predictor and a semantic result cache. Single-server AgentScope prototype on 200 traces.
  - P99 end-to-end latency up to 2.9x lower than on-demand.
  - Provisioning latency 4.53x lower, and within 10.6% of always-reserved.
  - Peak memory 45.9% lower than reserved (49.4 vs 80.6 GiB), with a 97.9% prewarm hit rate.
  - Related work cited includes Firecracker, RunD, WebAssembly, FaaSnap, TrEnv-X, Catalyzer, SpecFaaS and Mitosis. [PP] — [arXiv 2607.23933](https://arxiv.org/html/2607.23933)
- AOSpec: action and observation co-speculation for low-latency agent serving. It cites CubeSandbox and DeltaBox as sandboxes that revert file and process effects (details not retrieved). [PP] — [arXiv 2608.00881](https://arxiv.org/pdf/2608.00881)
- EAGER, "Executing as You Generate": hides code-interpreter execution latency by executing while the LLM generates. It compares local, Docker and Open Interpreter sandboxes. [PP] — [arXiv 2604.00491](https://arxiv.org/pdf/2604.00491)
- Earlier agent and compound-LLM serving systems, all treating tools as opaque external latency (not re-fetched this session):
  - Parrot [PR, OSDI'24] — [USENIX](https://www.usenix.org/conference/osdi24/presentation/lin-chaofan)
  - InferCept, KV handling across tool interceptions [PR, ICML'24] — [arXiv 2402.01869](https://arxiv.org/abs/2402.01869)
  - LLMCompiler, parallel function calling [PR, ICML'24] — [arXiv 2312.04511](https://arxiv.org/abs/2312.04511)
  - Conveyor, partial tool execution during decoding [PP] — [arXiv 2406.00059](https://arxiv.org/abs/2406.00059)
  - Teola [PP] — [arXiv 2407.00326](https://arxiv.org/abs/2407.00326)
  - Autellix, program-level agent scheduling [PP] — [arXiv 2502.13965](https://arxiv.org/abs/2502.13965)
- Serverless snapshot/isolation work frequently reused for agents: Catalyzer, FaaSnap, RunD (cited by SpecBox above).

**Wasm workspace migration**
- MVVM (UCSC et al., arXiv 2410.15894 v2, Sep 2025, no venue): a WAMR-based (about 15K LoC C++) secure container that checkpoints Wasm agent workspaces at AOT-inserted points and migrates them between edge (M3 Max laptop) and cloud (Xeon, H100). LLM inference runs via WASI-NN.
  - Runtime overhead: 1.08x (with TDX) and 1.87x (without) on CPU-bound workloads.
  - Migration of a 4 GB workspace: checkpoint 2.1 s, compressed to about 900 MB, 7.2 s transfer at 1 Gbps, 1.8 s restore, about 11 s total. Reported 1.94x faster than CRIU.
  - Weaknesses: inconsistent headline claims ("10x latency reduction"), unclear TDX-on-Mac claim, only a 1.5B LLaMA, and MCP tool execution is not separately evaluated. [PP] — [arXiv 2410.15894v2](https://arxiv.org/html/2410.15894v2)

### Inferences
- Two independent groups report that environment and tool execution is equal to or larger than LLM time for coding agents. Sandbox startup and memory are first-class serving costs, not noise.
- AgentCgroup's memory-burst findings (15x peak-to-average, bursts during tools) map directly to Wasm's explicit linear-memory model. A Wasm sandbox has a hard per-instance `memory.grow` cap and could support fine-grained, per-tool-call memory accounting that cgroups struggle with. This has not been evaluated.
- Speculative prewarming (SpecBox) is a workaround for multi-second container cold starts. With about 1-10 ms Wasm instantiation, prewarming might become unnecessary, which would make a good ablation for a paper.

### Gaps
- No paper compares container, microVM, gVisor, V8 and Wasm/Pyodide on the same agent workload (latency, memory, density, task success).
- No peer-reviewed venue found for SpecBox, AgentCgroup, MVVM or DSec. All are preprints as of Nov 2026.
- Fork-based tree search for agents (fork a sandbox mid-trajectory) appears in vendor products (Moonshot AgentENV, Freestyle), but no systems paper measuring fork cost was retrieved.

## Q3. Security of agent sandboxes and capability-based tool execution

### Takeaway
Defenses split into LLM-layer policy systems (CaMeL, Progent, IsolateGPT, SEAgent), which reason about which tool calls are allowed, and execution-layer isolation (containers, microVMs, V8, Wasm). The two are rarely combined, and the WASI/component-model capability model has been adopted in products (Wassette, Cloudflare bindings) but not formally evaluated for agent attack success in any paper I found.

### Cited Findings
- Progent: a DSL for programmable least-privilege policies at tool-call level, with fallbacks and dynamic updates. Reports 0% attack success on AgentDojo, ASB and AgentPoison while preserving utility. [PP] — [arXiv 2504.11703](https://arxiv.org/abs/2504.11703v1)
- CaMeL: separates control flow (from the trusted query) from data flow, using capabilities on values. Solves 67% of AgentDojo tasks with provable security. [PP] (not re-fetched) — [arXiv 2503.18813](https://arxiv.org/abs/2503.18813)
- IsolateGPT/SecGPT (NDSS'25): hub-and-spoke isolation of LLM apps. [PR] (not re-fetched) — [arXiv 2403.04960](https://arxiv.org/abs/2403.04960). SEAgent (2026) reports that IsolateGPT loses up to 34% task success, has up to 20% false positives in multi-tool tasks, and is still vulnerable to privilege escalation. SEAgent proposes ABAC mandatory access control over an agent-tool information-flow graph. [PP] — [arXiv 2601.11893](https://arxiv.org/html/2601.11893)
- "Lingering Authority": revocable resource-and-effect capabilities for coding agents. [PP] — [arXiv 2606.22504](https://arxiv.org/pdf/2606.22504)
- "Balkanization of Execution-Security Research for AI Coding Agents" argues that isolation, access control and TOCTOU research are fragmented. [PP] — [arXiv 2607.05743](https://arxiv.org/pdf/2607.05743)
- Engine-level comparative security study of AI code sandboxes. It covers attack surface, leakage, stackability, CVE history, patch cadence and fuzzing for five products, and cites SandboxEval (51-property test suite, arXiv 2504.00018) as precedent. The PDF text could not be extracted, so which engines were compared (and whether Wasm is included) is unverified. [PP] — [arXiv 2606.08433](https://arxiv.org/pdf/2606.08433); code: github.com/orbitalab/RnD-ai-sandboxes-sec-study-part-1
- CIRCLE: benchmark for LLM code-interpreter security, covering resource exhaustion and related attacks. [PP] — [arXiv 2507.19399](https://arxiv.org/pdf/2507.19399)
- NVIDIA AI Red Team: treat LLM-generated code as untrusted, sandbox each execution instance to limit blast radius, and note that regex or restricted-runtime filters can be bypassed. [BLOG] — [NVIDIA](https://developer.nvidia.com/blog/how-code-execution-drives-key-risks-in-agentic-ai-systems); [NVIDIA Wasm post](https://developer.nvidia.com/blog/sandboxing-agentic-ai-workflows-with-webassembly/)
- Commentary on Code Mode: "Code Mode without a sandbox is prompt-injection RCE". Cloudflare's answer is per-call isolates with binding-only capabilities. [3P/BLOG] — [dev.to](https://dev.to/rizzdev/dynamic-workers-match-how-agents-write-code-20ad); [Cloudflare](https://blog.cloudflare.com/dynamic-workers)
- Wassette enforces per-component WASI capabilities (filesystem, network, env) through a policy engine. [DOC] — [Wassette concepts](https://microsoft.github.io/wassette/latest/concepts.html)
- DSec production experience shows agents misbehaving inside sandboxes: reading residual answers (reward hacking), crashing the kernel by reading /proc, and producing unbounded output of tens of GB. [PP] — [DSec, arXiv 2609.22978](https://arxiv.org/html/2609.22978v1)

### Inferences
- Progent and CaMeL policies are enforced in the agent framework (Python). A WASI or component-model runtime could enforce the same least-privilege policies at the instruction or ABI boundary, combining an LLM-layer policy with a mechanism-layer guarantee. Nobody has measured the cost or benefit of that combination.
- The DSec misbehavior list (/proc kernel crash, residual-file reading) is exactly what a Wasm sandbox with no ambient filesystem or /proc would prevent by construction. This is a qualitative argument; it has not been evaluated.

### Gaps
- No paper evaluates WASI capabilities against an agent attack benchmark (AgentDojo, ASB, CIRCLE).
- Wasm-specific escape risks (JIT bugs in Wasmtime/V8, side channels) in agent settings are not studied. The 2606.08433 study may cover them but could not be read.

## Q4. On-device / edge agents and resource contention between LLM inference and tool execution

### Takeaway
There is plenty of on-device LLM inference measurement (memory, energy, thermals), and a few schedulers for agentic LLM workloads on SoCs (Agent.xpu, EdgeAgent). I found no study that measures contention between local LLM inference and sandboxed tool or code execution on the same constrained device, and none that uses Wasm for the tool side on-device. This is the clearest open gap.

### Cited Findings
- Agent.xpu: scheduling agentic LLM workloads (reactive vs proactive) on heterogeneous SoCs (CPU/GPU/NPU). It targets LLM kernels, not tool sandboxes. [PP] — [arXiv 2506.24045](https://arxiv.org/pdf/2506.24045)
- EdgeAgent (Oct 2026): multi-agent on-device inference on unified-memory architectures. Memory-bound decoding causes CPU-GPU bus contention, and when an agent waits on a tool call its unused speculative-decoding budget cannot be reassigned. Abstract-level only; not verified in depth. [PP] — [arXiv 2610.03394](https://arxiv.org/pdf/2610.03394)
- LLM as a System Service (LLMaaS) on mobile: LLM context memory is poorly handled by app-level memory management. Recomputing a Llama2-7B context costs about 22.9 s on a Xiaomi MI14. [PP] (MobiCom'24 version exists, not verified) — [arXiv 2403.11805](https://arxiv.org/pdf/2403.11805)
- Measurement studies: 0.5B-9B models on a Galaxy S25 Ultra (peak memory, energy, throttling) [PP] — [arXiv 2603.26603](https://arxiv.org/pdf/2603.26603); "Are We There Yet?" finds that deployability, latency and memory remain challenges for mobile LLM apps [PP] — [arXiv 2504.00002](https://arxiv.org/pdf/2504.00002)
- On-device agent context management: full-history context grows to about 5K tokens over multi-tool scenarios, while a compact approach uses 100-200 tokens over 25 turns. [PP] — [arXiv 2511.03728](https://arxiv.org/pdf/2511.03728)
- Budget-curated agent memory on Jetson: 2.7x memory reduction. [PP] — [arXiv 2606.25115](https://arxiv.org/html/2606.25115)
- MVVM runs WASI-NN LLM inference inside Wasm on an M3 Max "edge" laptop and migrates to the cloud. This is the only Wasm plus LLM plus edge agent system found, but it does not measure tool or inference contention. [PP] — [arXiv 2410.15894v2](https://arxiv.org/html/2410.15894v2)
- The NVIDIA Pyodide pattern already executes agent code on the client device (the browser), but with no measurement of client-side cost. [BLOG] — [NVIDIA](https://developer.nvidia.com/blog/sandboxing-agentic-ai-workflows-with-webassembly/)

### Inferences
- On a phone or Jetson, the LLM's weights and KV cache take most of the RAM. AgentCgroup shows tool calls spike memory up to 15x (server data). On-device, such spikes would trigger LLM KV eviction or OOM (cf. LLMaaS's 22.9 s recompute cost). A co-scheduler that bounds tool memory (Wasm linear-memory caps) and coordinates with KV-cache management is unexplored.
- Containers and microVMs are mostly unavailable or impractical on phones (no KVM, iOS restrictions). Wasm or JS engines are the realistic on-device sandbox, which strengthens the case for Wasm specifically at the edge.

### Gaps
- No measurements were found of: on-device sandbox startup or memory for agent tools; energy cost of tool execution vs inference; interference between NPU/GPU inference and CPU-side Wasm tool execution on unified memory.
- MobiSys/MobiCom 2025-26 proceedings were not searched directly.

## Q5. Agentic RL rollout infrastructure (thousands of sandboxes): density, startup, Wasm?

### Takeaway
Agentic RL drives sandbox scale to hundreds of thousands of concurrent instances (DeepSeek DSec: about 380K peak, more than 5K creations/s). The backends are containers, Firecracker and QEMU. Not Wasm. Bottlenecks are image distribution, memory duplication and CPU interference, not VMM boot. I found no RL rollout system using Wasm.

### Cited Findings
- DeepSeek DSec (DeepSeek + Tsinghua, arXiv 2609.22978):
  - Backends: FnCall (pre-created containers), containers, Firecracker microVMs and QEMU full VMs. Containers run inside VMs as an extra layer.
  - Scale: about 3M sandboxes/day, about 380K peak concurrent, more than 5,000 creations/s, and up to 32K sandboxes per job. A scale unit is about 160 nodes, 30K cores and about 250 TB DRAM.
  - Density: 3,200 containers or 800 microVMs per node demonstrated. About 90% of sandboxes use 5% or less of their requested CPU.
  - Provisioning: an 8,192-container burst took more than 60 min with eager Docker pull vs about 35 min with on-demand EROFS loading.
  - Memory: virtio-pmem DAX cut peak host memory 40.2% (shared page cache), and DAMON plus balloon cut time-integrated memory 21.2%.
  - Interference: SMT contention inflated step time 45.2%.
  - Snapshots: incremental disk snapshots (pack_diff) and Firecracker pause/resume, with no timing reported.
  - Wasm appears only in related work, and gVisor is not mentioned. [PP] — [arXiv 2609.22978](https://arxiv.org/html/2609.22978v1)
- The DeepSeek-V4 report says a single DSec cluster manages hundreds of thousands of concurrent sandboxes. [PP] — [arXiv 2606.19348](https://arxiv.org/pdf/2606.19348)
- GKE Agent Sandbox: Google says it handles spikes above 30,000 sandboxes per cluster for agentic RL. [BLOG] — [Google Cloud blog](https://cloud.google.com/blog/products/containers-kubernetes/accelerate-agentic-rl-with-gke-agent-sandbox)
- Vendor claims for RL environments:
  - Northflank: 100K+ concurrent sandboxes, about 1-2 s creation, microVM options [BLOG] — [Northflank](https://northflank.com/blog/reinforcement-learning-agents-in-secure-sandboxes)
  - Freestyle: memory plus disk snapshots, so services are already running on restore [BLOG] — [Morph](https://www.morphllm.com/rl-environment-infrastructure)
  - Moonshot AgentENV: open source, with fast snapshot, resume and fork [BLOG] — [HF blog: one sandbox per rollout](https://huggingface.co/blog/sergiopaniego/rl-environments-2026)
  - AgentBox: a fresh Docker sandbox per rollout [DOC] — [GitHub konic-labs/agentbox](https://github.com/konic-labs/agentbox)

### Inferences
- With about 90% of sandboxes nearly idle on CPU and memory being the binding constraint, RL rollout density is a memory-footprint problem. Wasm instances (MB-scale, copy-on-write module sharing, instance snapshots via Wizer-style pre-initialization) could raise density by orders of magnitude for tool-only or Python-only environments. But SWE-style environments need a full Linux userland, so Wasm fits only a subset (math or code verifiers, API-mock tools, MCP tool calls).
- Wasm linear-memory snapshot and fork is cheap in principle (copy linear memory plus globals). Tree-search or GRPO branching from a mid-trajectory state is a natural Wasm use case, and no paper has measured it.

### Gaps
- No public measurement of per-sandbox startup latency in DSec. Snapshot and fork costs are unreported.
- No RL framework (verl, OpenRLHF, SkyRL, ...) was found using Wasm sandboxes. I did not search their docs exhaustively.

## Q6. Open problems / what nobody has measured or built

### Takeaway
The combination "Wasm sandbox for agent tools and code, co-located with on-device LLM inference, under tight memory" is essentially unstudied. Each piece exists separately: Wassette and Pyodide (Wasm tools), MVVM (Wasm workspace migration), AgentCgroup (agent memory control on servers), and Agent.xpu or EdgeAgent (on-device agent LLM scheduling).

### Cited Findings
- Cloudflare concedes Python and Wasm are slower than JS for small snippets, but gives no data. [BLOG] — [Cloudflare](https://blog.cloudflare.com/dynamic-workers)
- Memory, not CPU, bounds agent concurrency, and tool calls cause 98.5% of memory bursts (server, containers). [PP] — [AgentCgroup](https://arxiv.org/html/2602.09345v3)
- Container cold start of 2-20 s motivates speculative prewarming. [PP] — [SpecBox](https://arxiv.org/html/2607.23933)
- Pyodide sandboxes fail on C-extension packages, and the leading LangChain one was abandoned for full-Linux backends. [DOC/3P] — [langchain-sandbox](https://pypi.org/project/langchain-sandbox); [Agent37](https://www.agent37.com/blog/langchain-sandbox)
- MVVM lacks a tool-execution evaluation and a rigorous methodology. [PP] — [MVVM](https://arxiv.org/html/2410.15894v2)
- Execution-security research is fragmented across isolation, access control and TOCTOU. [PP] — [arXiv 2607.05743](https://arxiv.org/pdf/2607.05743)

### Inferences (candidate research directions, unvalidated)
1. **AgentBench-for-sandboxes on the edge.** Characterize Pyodide, Wasmtime (Python via componentize-py or CPython-WASI), V8 isolates, gVisor, containers and Firecracker on real agent traces (SWE-style, data-analysis, MCP tools). Measure cold and warm start, RSS, package-load cost, task success (how many generated programs fail on Wasm due to missing C extensions), and density, on both server and phone/Jetson/Raspberry Pi. No such cross-mechanism study exists.
2. **Inference-aware Wasm tool co-scheduling on unified-memory devices.** Bound tool memory via Wasm linear-memory limits and coordinate it with KV-cache eviction, prefill/decode and NPU scheduling. Run tools during decode stalls, in the Conveyor or EAGER spirit, but on-device. Measure interference (memory bandwidth, thermals, energy). No existing work found.
3. **Snapshot/fork of Wasm agent state for tree search, RL rollouts and speculative tool execution.** Copy-on-write linear-memory fork in microseconds vs Firecracker or CRIU. Speculative tool execution with cheap rollback replaces SpecBox-style prewarming and AOSpec-style revert-able sandboxes (CubeSandbox, DeltaBox).
4. **Capability-enforced least privilege end to end.** Compile Progent or CaMeL policies to WASI/component-model capability grants (Wassette-style). Evaluate attack success on AgentDojo or CIRCLE plus the overhead. No such evaluation exists.
5. **Pyodide/Python-on-Wasm package gap.** Quantify what fraction of LLM-generated data-analysis code runs under Pyodide (numpy, pandas available; torch not). Study LLM-side mitigations such as constraining generation to the available packages. Unmeasured.
6. **Edge-cloud split with Wasm migration**, a rigorous MVVM follow-up: when should an agent's tool sandbox move between phone and cloud given LLM placement?

### Gaps
- I could not verify whether any 2026 OSDI/SOSP/EuroSys/ATC paper (beyond the preprints above) directly evaluates Wasm for agents. My searches found none, which supports, but does not prove, novelty.
- hyper-mcp, amla-sandbox, the Anthropic code-execution tool, and OpenAI Code Interpreter internals remain unverified.
