# R1 and R8 implemented (20 Dec 2026)

**R1: no host address reaches the guest.** The host names each buffer by a small handle and gives it a virtual base
(`handle << 40`). Every tensor description from the guest is translated back on entry; a virtual address outside a live
buffer becomes null, which every later check rejects. Implemented in `patches/make_host_rpc.py` (`se_unvirt`).

Audit: every 8-byte window of every byte the guest receives is compared against the host's memory map
(`/proc/self/maps`), during a load and 8 generated tokens:

| Host | Values pointing into host memory |
|---|---|
| before R1 | 6 (buffer object pointers and base addresses) |
| with R1 | 0 of 5,470,398 scanned positions |

**R8: no write into weight buffers.** A buffer becomes a weight buffer when the host fills it from the model file.
From then on the host refuses tensor writes, memsets, clears and copies into it, and the checker refuses any graph node
that would write into it.

| Attack by a compromised guest (on `output_norm.weight`) | R8 off | R8 on |
|---|---|---|
| Plain tensor write of zeros | 896 of 896 values overwritten | rejected, session ended |
| Graph with a SCALE node (an allowed operation) writing 0 x weights over the weights | 896 of 896 overwritten | rejected by the checker, session ended |

**No regressions.** All seven models still produce output identical to the unmodified engine with R1 and R8 on, with no
false rejections.

**Checker speed-ups made at the same time.**
- Re-runs of a cached graph (all tokens after the first) re-check only row-index values; the host-side graph cannot
  change between runs, and any buffer allocation, free or weight marking forces a full check again.
- Row indices in GPU memory are checked from the host's own copy of what the guest uploaded (dropped whenever any other
  command or graph node may write that memory), avoiding a GPU read-back each token.
- Checker time per graph on CPU: 400-580 us before, 100-150 us after (averaged over the prompt graph and 24 tokens).

Reproduce: `eval/hardening/run_hardening.sh` (output in `results.txt`).
