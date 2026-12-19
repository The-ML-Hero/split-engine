# CPU quotas / cgroup throttling for latency-sensitive and inference workloads, plus systems venues with deadlines Dec 2026 to mid-Mar 2027

Research date: 2026-11-10. Budget-limited pass (about 20 tool calls). Search-engine summaries were used for some claims. Where only a snippet or aggregator was seen, that is noted.

## A1. CFS/EEVDF bandwidth control, throttling and tail latency: what is known

### Takeaway
Most of the evidence that hard CPU quotas (cpu.max / CFS bandwidth control) hurt tail latency comes from kernel docs, LKML patch series and engineering blogs (Indeed, practitioner posts). Peer-reviewed measurement studies are surprisingly thin. The mechanism is well understood: quota runs out mid-period, the group is throttled until the period refills, and a multi-threaded process can burn its whole quota in a fraction of the period. Burst (cpu.max.burst) exists to soften this.

### Cited Findings
- The original design paper is Turner, Rao et al., "CPU bandwidth control for CFS" (Ottawa Linux Symposium 2010). Once a group uses up its runtime and cannot borrow from other CPUs, it is throttled until the bandwidth refills at the end of the enforcement period. — [OLS 2010 paper](http://landley.net/kdocs/ols/2010/ols2010-pages-245-254.pdf)
- The kernel documentation covers quota, period and burst. A burst of 0 means unused bandwidth cannot be saved, and a positive burst caps how much can build up (no more than quota). It also states the trade-off: a smaller period gives more consistent latency but less burst capacity. — [Kernel docs: CFS Bandwidth Control](https://docs.kernel.org/scheduler/sched-bwc.html)
- In cgroup v2, burst appears as `cpu.max.burst` with a default of 0. It lets a group briefly exceed its quota by spending saved-up credit. — [kernel-internals.org CPU bandwidth](https://kernel-internals.org/sched/cpu-bandwidth/)
- Huaixin Chang (Alibaba) posted the burst feature as an LKML series (v1 Dec 2020 to v5 May 2021, "Introduce the burstable CFS controller"). Unused quota carries forward, capped by "burst", and burst is capped by quota. Default 0 keeps the old behaviour. The patch itself warns that the burst buffer "might also cause interference to other groups". — [LKML v4](https://lkml.iu.edu/hypermail/linux/kernel/2103.2/00032.html); [LKML v5](https://lkml.iu.edu/2105.2/07466.html)
- LWN reported that the burst patch set includes benchmarks showing "order-of-magnitude reductions in worst-case latencies" (schbench). I only saw the snippet, not the exact numbers. — [LWN](https://lwn.net/SubscriberLink/844976/868ec6f8714c50c2/)
- Indeed Engineering's "Unthrottled" posts (Dave Chiluk, Dec 2019) found a CFS-cgroup bandwidth-control bug that throttled applications well below their quota. It affected Kubernetes, Docker and Mesos. Fixing it (and upgrading kernels) cut worst-case response latency in one Indeed application from over 2 s to 30 ms. Part 2 explains how a "valid" earlier commit caused the regression. — [Indeed part 1](https://engineering.indeedblog.com/blog/2019/12/unthrottled-fixing-cpu-limits-in-the-cloud/); [Indeed part 2](https://engineering.indeedblog.com/blog/2019/12/cpu-throttling-regression-fix)
- Chiluk's KubeCon NA 2019 talk recommends upgrading kernels, using whole-CPU quotas, and points to Kubernetes issues on configuring the CFS period and on unsetting the quota when cpusets are used. — [KubeCon 2019 slides](https://raw.githack.com/mm-k8s-ug/kubecon-slides/master/slides/2019-kubecon-na/Throttling%20New%20Developments%20in%20Application%20Performance%20with%20CPU%20Limits%20-%20Dave%20Chiluk,%20Indeed%20-%20Kubecon_%20Throttling.pdf)
- Practitioner consensus in the "Kubernetes CPU limits" debate: requests set relative sharing under contention, while limits cause throttling. Some teams drop CPU limits altogether. For example, a deep-learning team at Numerator removed CPU limits after its own tests (anecdotal). — [Numerator engineering](https://www.numeratorengineering.com/requests-are-all-you-need-cpu-limits-and-throttling-in-kubernetes/); [iotdigitaltwinplm 2026 article](https://iotdigitaltwinplm.com/kubernetes-cpu-throttling-cfs-quota-cgroup-v2-limits-requests-latency-2026/)
- A practitioner post argues that latency damage scales with how many 100 ms periods hit the quota at all, not with total CPU time. It is not peer-reviewed. — [zop.dev](https://zop.dev/resources/blogs/cpu-throttling-is-lying-to-you-why-your-container-limits-bleed-latency)
- Hacker News discussion of "The Container Throttling Problem" (Dan Luu's Twitter-era write-up on CPU quota throttling at Twitter). The discussion confirms practitioners know the problem well. — [HN thread](https://news.ycombinator.com/item?id=29690769)
- Academic: "Reducing Tail Latencies Through Environment- and Neighbour-aware Thread Management" (arXiv 2407.11582) argues that CPU quotas cause overcommitment and tail latency because applications cannot see their quota (for example, thread pools sized to host cores). It proposes a quota- and neighbour-aware thread-pool design. — [arXiv 2407.11582](https://arxiv.org/pdf/2407.11582)
- SchedBlame (arXiv 2609.02052, 2026) is an eBPF tracer on stock kernels. It splits a container's CPU demand into runtime, internal contention, external contention and throttling, and attributes contention to culprit cgroups. The evaluation is described as preliminary. — [arXiv 2609.02052](https://arxiv.org/abs/2609.02052)

### Inferences
- The burst mechanism and the throttling-bug history are well documented. The tail-latency harm of quotas is "folk knowledge" backed by blogs, with few rigorous characterizations. A careful measurement study (period, burst, thread count vs. quota, EEVDF vs. CFS) would still be publishable as part of a larger paper, but not on its own at a top venue.
- The bandwidth-control code is shared between EEVDF (default fair scheduler since Linux 6.6) and the older CFS. I found no study specific to EEVDF throttling. That is a small gap a paper could claim, but verify this first.

### Gaps
- I found no peer-reviewed paper with systematic tail-latency measurements of cpu.max vs. cpu.max.burst across periods. I did not verify exact schbench numbers from the burst patch.
- I did not confirm from a primary source the kernel version where burst was merged into mainline. My recollection is about Linux 5.14 (unverified). Check git history for `cpu.max.burst`.
- I did not fetch Dan Luu's original "container throttling" post or any Netflix or Twitter primary sources. Only the HN thread was seen.
- Firecracker CPU credits and burstable-instance (AWS T-series) papers were not searched in this pass.

## A2. Serverless CPU allocation and inference latency

### Takeaway
Serverless platforms usually tie CPU to memory (AWS Lambda: about 1 vCPU at about 1,769 MB). Inference latency drops as memory, and therefore CPU, grows. The evidence is mostly workload-specific characterization (arXiv preprints, theses, AWS blogs), not a general model of quota-induced inference tail latency.

### Cited Findings
- AWS: Lambda allocates CPU in proportion to configured memory. At 1,769 MB a function gets the equivalent of one vCPU. — [AWS Compute blog (Rust multi-threaded Lambda)](https://aws.amazon.com/blogs/compute/optimizing-compute-intensive-serverless-workloads-with-multi-threaded-rust-on-aws-lambda/)
- AWS's LLM-on-Lambda example measured tokens/s at 9,216 MB and 10,240 MB and chose 10 GB as the best price-performance point. — [AWS blog: AI models on Lambda zip packaging](https://aws.amazon.com/blogs/compute/deploying-ai-models-for-inference-with-aws-lambda-using-zip-packaging/)
- An older third-party source gives 1,792 MB as the 1-vCPU threshold and says single-threaded code gains nothing above it. The thresholds differ by source and date. — [Dashbird](https://dashbird.io/knowledge-base/aws-lambda/resource-allocation-and-performance/)
- An ML inference characterization on Lambda found compute time falls with more memory while cost rises, for every model type tested. — [arXiv 2008.09491](https://arxiv.org/pdf/2008.09491)
- A FaaS workflow characterization found makespan consistently falls with more memory, with diminishing returns above about 2 GB. — [arXiv 2509.23013](https://arxiv.org/pdf/2509.23013)

### Inferences
- Serverless CPU slices are often enforced via cgroup quotas inside microVMs or containers. A quota-aware router is therefore conceptually relevant to serverless and Wasm-FaaS (e.g., Spin/wasmCloud-style) inference. I found no paper that explicitly routes requests by remaining CFS quota in serverless platforms.

### Gaps
- I did not search Firecracker CPU-credit or burst studies, Google Cloud Run / Azure Functions CPU throttling between requests, or academic papers on "CPU share effects on serverless inference tail latency" specifically.

## A3. Quota-aware / throttling-aware load balancing and admission control

### Takeaway
State-of-the-art replica selection (C3, Prequal) balances on latency and requests-in-flight signals that throttling affects only indirectly. I found no published load balancer that reads kernel CFS bandwidth-timer state (via eBPF or otherwise) to steer requests. That makes the student's mechanism apparently novel in its specific signal. But the effect size (p99 CI crossing 0, +5% CPU) is too weak for a standalone paper, and the closest strong baseline (Prequal-style probing) was not the comparison point.

### Cited Findings
- Prequal (Wydrowski, Kleinberg, Rumble, Archer; NSDI'24, Google) balances on requests-in-flight (RIF) and latency, sampled via asynchronous active probing. It reports large reductions in tail latency, errors and resource use, and is deployed in YouTube and other Google services. Its title thesis is "Load is not what you should balance." — [USENIX NSDI'24 page](https://usenix.org/conference/nsdi24/presentation/wydrowski); [PDF](https://www.usenix.org/system/files/nsdi24-wydrowski.pdf); [arXiv 2312.10172](https://ar5iv.labs.arxiv.org/html/2312.10172)
- Secondary blog claims about Prequal: it is insensitive to probing rate until below about 1 probe per query, and is deployed in 20+ services. These are unverified against the paper. — [blog summary](https://mohakchugh.is-a.dev/blog/prequal-probe-based-load-balancing-latency-not-load)
- C3 (Suresh et al., NSDI'15) does adaptive replica selection with server-side feedback (queue size, service time) and client-side rate control to cut tail latency in Cassandra. This is from my background knowledge. The URL is the standard USENIX page and was not re-fetched. — [USENIX NSDI'15 C3](https://www.usenix.org/conference/nsdi15/technical-sessions/presentation/suresh)
- Related eBPF/sched_ext work exists, but it is at the CPU-scheduler level, not request routing. Examples are a network-queue-aware sched_ext proof of concept (GitHub, not peer-reviewed) and SchedBlame (eBPF contention attribution). — [GitHub sched_ext PoC](https://github.com/chalukyanithin/Network-Queue-Aware-CPU-Scheduling-via-eBPF-sched_ext); [SchedBlame arXiv](https://arxiv.org/abs/2609.02052)
- Quota-awareness inside the application (thread-pool sizing to the quota) is the closest academic idea. — [arXiv 2407.11582](https://arxiv.org/pdf/2407.11582)

### Inferences
- Novelty assessment: using the CFS bandwidth-timer/runtime-remaining state (via eBPF) as a routing signal is, to my search depth, unpublished. However, Prequal's latency and RIF probing captures throttling effects indirectly. A reviewer will ask "why not Prequal?", and the student's baseline was shortest-queue, which is weaker. The current results (p95 -11.5%, p99 -7.6% with CI crossing 0, +5% CPU) would not survive top-venue review on their own.
- Where it could fit: as one component ("quota-aware dispatch") of a larger edge-AI system paper. Examples include scheduling LLM decode steps or agent tool calls (often Wasm-sandboxed) across replicas or cgroups under shared quotas, where the signal "this replica will be throttled within the next X ms" predicts token-latency stalls (ITL spikes). It is more convincing if it beats Prequal-style probing and also covers admission control or burst budgeting (deciding when to spend cpu.max.burst).
- Alternatively, a workshop paper (EuroSys or ASPLOS workshops, HotEdge-style, or a WoSC serverless workshop) is a realistic home for the router as-is.

### Gaps
- I did not search for other recent replica-selection work (e.g., Heron, LÆDGE, Dagger, Shinjuku/RackSched-style µs scheduling) or Kubernetes vertical-scaling papers (Autopilot EuroSys'20, Sinan) that use throttling metrics. A deeper pass is needed before claiming novelty firmly.

## A4. LLM token generation on CPU under CPU limits and co-location; memory-bandwidth interference

### Takeaway
Decode is memory-bandwidth-bound. Co-location interference shows up mainly through shared LLC and DRAM bandwidth, which CPU quotas do not control. Pinning and cpusets do not fix it. Intel MBA/CAT-style throttling of the aggressor can recover much of decode throughput. I found no controlled study of llama.cpp token latency under cgroup cpu.max limits, which is an apparent open gap.

### Cited Findings
- CXL tiered-memory study (arXiv 2503.17864): decode is read-bandwidth heavy and degrades colocated LLM instances. DDR-side decode fell to about 70% of optimal under contention. Throttling the competing instance raised it to about 89%. A variant uses Intel MBA for the throttling. — [arXiv 2503.17864](https://arxiv.org/pdf/2503.17864)
- Blink (arXiv 2604.07609): core pinning reduces scheduler interference but leaves LLC and memory bandwidth shared. Pinned vLLM still lost 18.2% decode throughput under pbzip2 interference. CAT requires core pinning. Host-CPU preemption directly inflates inter-token latency (ITL). It cites profiling suggesting CPU scheduling can be up to 50% of end-to-end latency on fast accelerators. — [arXiv 2604.07609](https://arxiv.org/pdf/2604.07609)
- Measurement-driven diagnosis of host-CPU co-location interference in single-GPU LLM serving on multi-GPU servers (arXiv 2609.05425, 2026). The title is directly on point. I only saw the search listing. — [arXiv 2609.05425](https://arxiv.org/pdf/2609.05425)
- Ripple (arXiv 2611.01067): on a unified-memory edge device, GPU decode traffic dominated CPU tasks, and the platform exposes neither bandwidth counters nor bandwidth regulation. This is relevant to edge SoCs (Jetson and similar). — [arXiv 2611.01067](https://arxiv.org/html/2611.01067v1)
- CPU-decode bandwidth efficiency: "Pipeline-Native Transformers" co-designs model architecture with CPU inference for bandwidth-efficient autoregressive decode. — [arXiv 2608.23841](https://arxiv.org/pdf/2608.23841)
- Intel MBA gives approximate, indirect per-core bandwidth control and complements CAT. — [USPTO patent 11726910](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11726910)
- Practitioner: PSI metrics (`container_pressure_cpu_waiting_seconds_total`) can separate container-limit throttling from host contention in llama.cpp inference pods. This is a blog, not a study. — [DEV Community](https://dev.to/alitron/diagnosing-sudden-latency-spikes-in-llamacpp-inference-pods-distinguishing-application-delays-5aah)
- General roofline grounding that decode is memory-bound: [LLM Inference Unveiled survey, arXiv 2402.16363](https://arxiv.org/pdf/2402.16363)

### Inferences
- A bigger edge-AI paper could combine three controls on edge hosts: (1) a CPU quota/throttling-aware dispatcher, (2) memory-bandwidth-aware placement (MBA/CAT where available, or software throttling on SoCs without it), and (3) decode-step-granularity scheduling (e.g., placing tool-execution Wasm sandboxes so they don't steal quota or bandwidth from decode). Together these address the observation that quotas alone don't govern decode latency. That framing is more defensible than "quota-aware routing" alone.
- Key risk: if decode is bandwidth-bound, a CPU-quota signal alone may explain little ITL variance. The student should measure how much of llama.cpp ITL variance throttling explains vs. bandwidth contention, then decide.

### Gaps
- I found no paper measuring llama.cpp or other CPU LLM inference (or Wasm-based inference such as WASI-NN) under cpu.max quotas. This is an apparent opportunity, but could reflect search depth.
- AMD's equivalent (Platform QoS / L3 and bandwidth enforcement) was not researched.

## B. Systems venues with deadlines about 1 Dec 2026 to 15 Mar 2027

### Takeaway
The confirmed or near-confirmed options in the window are:
- MobiSys 2027 (Dec 4)
- Middleware 2027 winter cycle (Dec 4)
- CCGrid 2027 (Dec 1)
- OSDI 2027 (about Dec 8)
- ACM CoNEXT 2027 round 1 (about Dec 4)
- DSN 2027 (about Dec 2)
- SIGMETRICS 2027 winter (about Jan 11)
- SIGCOMM 2027 (about Feb 2)

Likely but unannounced: ICDCS 2027 (estimated Dec to early Jan), HPDC 2027 (estimated late Jan), IWQoS 2027 (estimated Feb), Euro-Par 2027 (estimated late Feb). Already passed: EuroSys 2027 (both cycles), MLSys 2027 (Oct 30), INFOCOM 2027 (Jul 31), IPDPS 2027 (Oct 8), NSDI'27 (Sep 18), WWW 2027 (Oct 25), SEC 2026, and the EuroSys 2027 workshop-proposal call (Oct 16). IEEE CLOUD 2027, SoCC 2027, SEC 2027 and IC2E 2027 (about Apr 23) most likely fall after the window.

### Cited Findings

Venue table. "CONF" means confirmed on the official site. "AGG" means from the ds-deadlines aggregator calendar (times listed in Europe/Rome; check the official CFP). "EST" means estimated from last year.

| Venue | Deadline (status) | Page limit | Acceptance rate (recent) | Tier / fit notes |
|---|---|---|---|---|
| ACM MobiSys 2027 (Ho Chi Minh City, Jun 21–25 2027) | Abstract Nov 27 2026; full paper **Dec 4 2026** AoE, no extensions (CONF) | 12 pages main text, 2-col acmart 10pt; refs and appendix unlimited | 2025: 42/233 = 18%; 2024: 43/263 = 16% | Top mobile-systems venue (CCF B). Fit: "ML and AI for mobile devices"; edge is not a named topic |
| ACM/IFIP Middleware 2027 (Kyoto, Dec 13–17 2027) | Winter: abstract Nov 27, full **Dec 4 2026** (firm) (CONF); summer: Jun 4 2027 | Not listed on home page; see /2027/call-for-papers/ (not fetched) | Historical average about 20% (1998–2016, aggregator); 2017 about 26% | Solid mid-to-upper systems venue. Good fit for Wasm runtimes, serving middleware |
| IEEE/ACM CCGrid 2027 (Dallas–Fort Worth, May 24–27 2027) | Abstract Nov 24; full **Dec 1 2026** AoE (CONF) | Not shown (historically 10 pages IEEE, unverified) | Roughly 19–27% historically (CV-sourced, low confidence) | Reputable cluster/cloud venue (CCF B). In-person presentation required |
| USENIX OSDI 2027 (Baltimore, Jul 7–9 2027) | Abstract Dec 1; full about **Dec 8 2026** (AGG; also on a tracker as Dec 9) | Typically 12 pages (not verified for '27) | 2025: 53/339 = 16%; 2024: 49/272 = 18% | Top tier. Needs a big, strong result |
| ACM CoNEXT 2027 (Rio de Janeiro) | R1 abstract Nov 27, full about **Dec 4 2026**; R2 Jun 4 2027 (AGG) | Not checked | Not found | Good networking venue. Fit for edge networking or serving |
| IEEE/IFIP DSN 2027 (Jun 22–25 2027) | Abstract Nov 25, full about **Dec 2 2026** (AGG) | Not checked | Not found | Dependability. Weak fit |
| ACM ICS 2027 (Atlanta) | Abstract Dec 1, full about **Dec 7 2026** (AGG) | Not checked | Not found | HPC/supercomputing. Weak fit |
| ACM SIGMETRICS 2027 (winter) | Abstract Jan 4, full about **Jan 11 2027** (AGG) | Not checked | 2025: 66/382 = 17% | Top performance-modeling venue. Fit if the analytical finish-time model is strong |
| USENIX Security 2027 cycle 2 | Jan 26 2027 (CONF per USENIX) | — | — | Not a fit unless the angle is Wasm sandbox security |
| ACM SIGCOMM 2027 (Aug 8–12 2027) | about **Feb 2 2027** (AGG) | Not checked | 2024: 62/366 = 17% | Top networking. Poor fit for this work |
| ACM DEBS 2027 | Abstract Feb 16, full about **Feb 23 2027** (AGG) | — | — | Event-based systems, mid tier. Marginal fit |
| IEEE ICDCS 2027 (Melbourne, Jul 5–8 2027) | **TBD** officially. EST: early Jan 2027. ICDCS 2026 had abstract Dec 5, full Dec 12 2025 | Typically 10–11 pages IEEE (unverified) | 2023: 83/439 = 18.3%; spring 2025 cycle: 104/529 = 19.6% (from a CV) | Reputable distributed-systems venue (CCF B). Good fit |
| ACM HPDC 2027 (Atlanta, Jun 5–11 2027) | **CFP not out**. EST: mid-to-late Jan 2027 (HPDC 2026: abstract Jan 29, full Feb 5 2026) | Not checked | 2026: 40/281 = 14.2% | Strong HPC-systems venue. Moderate fit |
| IEEE/ACM IWQoS 2027 | **Not announced**. EST: about Feb 2027 (IWQoS 2026 full paper deadline extended to Feb 23 2026) | Not checked | No recent figure found | Mid-tier QoS venue (CCF B). Good fit for tail-latency and QoS scheduling |
| Euro-Par 2027 (Groningen, Aug 23–27 2027) | **Not announced**. EST: late Feb 2027 (Euro-Par 2026: Feb 27 2026) | Springer LNCS, typically about 12–14 pages (unverified) | Old data only (about 30% in 2011) | Mid-tier parallel-computing venue (CCF B). Moderate fit |
| IEEE CLOUD 2027 (part of IEEE SERVICES) | **Not announced**. EST: about early-to-mid Mar 2027 (CLOUD 2026: Mar 8, extended to Mar 22 2026). Borderline for the window | Not checked | Not found (tracker: no data) | Mid tier. Accepts cloud/edge serving work |
| ACM SoCC 2027 | Not announced. SoCC 2026 had two rounds: Feb 13 2026 and Jul 14 2026 (AGG), so a **Feb 2027 round is plausible (EST)** | Not checked | Not found | Good cloud-systems venue. Strong fit for serverless/Wasm quota work |
| ATC | USENIX ATC appears to have ended. ds-deadlines lists "ATC 2026" (deadline Jun 10 2026, conference Nov 15–18 2026) as "now run by ACM SIGOPS". An aggregator lists "ACM SIGOPS ATC" in Hong Kong, Nov 15 2026. One tracker lists a USENIX ATC 2027 deadline of Jan 23 2027 marked [EST.], which is probably stale. **Treat ATC 2027 as unconfirmed; it is likely outside the window, around Jun 2027** | — | USENIX ATC 2025: 100/634 = 16% | Formerly top-2 tier |

Sources for the table:
- MobiSys 2027 CFP (dates, page limit, topics, chairs): [sigmobile.org MobiSys 2027 CFP](https://www.sigmobile.org/mobisys/2027/call_for_papers/)
- Middleware 2027 dates: [middleware-conf.github.io/2027](https://middleware-conf.github.io/2027/)
- CCGrid 2027 dates, location, in-person rule: [hpcclab.org/ccgrid27](https://hpcclab.org/ccgrid27/)
- Aggregator calendar (OSDI, CoNEXT, DSN, ICS, SIGMETRICS, SIGCOMM, DEBS, IC2E, SoCC 2026, ATC 2026, MLSys absent): [ds-deadlines.github.io](https://ds-deadlines.github.io/) (ICS feed at https://ds-deadlines.github.io/ds-deadlines.ics)
- EuroSys 2027 (spring May 14 2026; fall Sep 24 2026; conference Apr 19–23 2027, Rabat): [2027.eurosys.org CFP](https://2027.eurosys.org/cfp.html)
- EuroSys 2027 workshop call (Oct 16 2026 deadline; Apr 19 2027): [SIGARCH](https://www.sigarch.org/call-contributions/eurosys-2027-workshops/). Workshop list: [2027.eurosys.org/workshop.html](https://2027.eurosys.org/workshop.html) (not fetched; individual workshop paper deadlines such as EdgeSys or EuroMLSys usually fall in about Feb, so check there)
- MLSys 2027 deadline Oct 30 2026, passed: [mlsys.org 2027 Dates](https://mlsys.org/Conferences/2027/Dates)
- ICDCS 2027 TBD: [ccf-deadlines PR #1765](https://github.com/ccfddl/ccf-deadlines/pull/1765); ICDCS 2026 dates: [WikiCFP ICDCS](http://www.wikicfp.com/cfp/program?id=1330)
- HPDC 2027 estimate: [murtaza-hatim CFP tracker](https://murtaza-hatim.com/cfp-tracker/hpdc-2027/); HPDC 2026 rate: [csconfstats HPDC](https://csconfstats.xoveexu.com/conferences/hpdc/)
- Euro-Par 2027 location and dates: [WikiCFP Euro-Par](http://www.wikicfp.com/cfp/program?id=967)
- IWQoS 2026 CFP: [iwqos2026 call](https://iwqos2026.ieee-iwqos.org/call-papers)
- IEEE CLOUD 2026 deadline: [IEEE SERVICES 2026 CLOUD CFP](https://services.conferences.computer.org/2026/cloud/cloud-call-for-papers/)
- SEC 2026 (deadline about Apr 24 / May 1 2026, so SEC 2027 is likely about Apr–May 2027, outside the window): [SEC 2026 CFP](https://acm-ieee-sec.org/2026/call_for_papers.php); [PaperPilot SEC 2026](https://www.getpaperpilot.com/deadlines/sec-2026.html)
- USENIX ATC 2027 estimate (tracker, [EST.]): [trybibby deadlines](https://trybibby.com/conference-deadlines); "ACM SIGOPS ATC" listing: [myhuiban](https://www.myhuiban.com/conference/5446.md)
- Acceptance rates for MobiSys, OSDI, ATC, EuroSys, SIGCOMM, SIGMETRICS, NSDI: [emeryberger/CSconferences CSV](https://github.com/emeryberger/CSconferences) (raw: https://raw.githubusercontent.com/emeryberger/CSconferences/master/csconferences.csv). Other recent rows from the CSV: EuroSys 2026: 138/723 = 19%; NSDI 2026: 150/659 = 23%.
- ICDCS, Middleware and CCGrid rates came from CVs and aggregators surfaced via search: [IIT conference stats](http://www.cs.iit.edu/~xli/CS-Conference-Accept-Ratio.htm); [myhuiban Middleware](https://www.myhuiban.com/conference/2); [Almeroth networking stats](https://sites.cs.ucsb.edu/~almeroth/conf/stats/)

### Inferences
- Most realistic targets for a strengthened edge-AI / Wasm serving paper within the window:
  - Middleware 2027 winter (Dec 4): too soon unless the paper is nearly ready. The June cycle is a natural fallback.
  - CCGrid 2027 (Dec 1): very soon.
  - ICDCS 2027 (est. Dec to Jan).
  - IWQoS 2027 (est. Feb).
  - SoCC 2027 round 1 (est. Feb, if the two-round pattern repeats).
  - Euro-Par 2027 (est. late Feb).
  - HPDC (est. late Jan) and SIGMETRICS (Jan 11) are stretch targets that need a strong model and evaluation.
- Given the current modest results, a mid-tier venue (ICDCS, IWQoS, CCGrid, Euro-Par, IEEE CLOUD) or a workshop is more realistic than OSDI, SIGCOMM or MobiSys.
- "Not predatory": all listed venues are ACM, IEEE, USENIX or Springer-LNCS flagship events. Avoid look-alike "CLOUD 2026 (Copenhagen, Cloud Computing: Services and Architecture)"-style AIRCC events, which a search showed share the CLOUD name — [investottawa listing](https://www.investottawa.ca/event/15th-international-conference-on-cloud-computing-services-and-architecture-cloud-2026/).

### Gaps
- **Student registration fees: not found for any venue.** Registration pages for 2027 editions are not yet published. Fees from 2026 editions were not collected in this pass. Typical ACM/IEEE student rates are roughly USD 300–600, but this is unverified background knowledge, not a cited figure.
- Page limits were confirmed only for MobiSys (12 pages). The others need their CFPs fetched (Middleware /2027/call-for-papers/, CCGrid CFP subpage, ICDCS when announced).
- Official confirmation still needed for OSDI'27, CoNEXT'27, DSN'27, SIGCOMM'27 and SIGMETRICS dates. These come from an aggregator calendar.
- No recent acceptance rates found for IWQoS, Euro-Par, IEEE CLOUD, CoNEXT, SoCC or CCGrid (recent).
- The status of USENIX ATC versus "ACM SIGOPS ATC" was not confirmed from a primary source (USENIX or SIGOPS announcement).
- EuroSys 2027 workshop paper deadlines (EdgeSys, EuroMLSys, etc.), ASPLOS 2027 workshops and the WWW 2027 workshops were not individually checked. These are likely in the Jan–Feb 2027 window and suit a modest result.
