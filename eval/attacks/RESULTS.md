# Containment evaluation (M6) — results and scope

Updated 20 Dec 2026. Honest about what was and was not tested.

> **Note on the harness.** The methodology and results are documented here, together with the public advisory texts
> (`advisories/`) and the public upstream fix diffs (`fixes/`). The scripts that re-inject a bug and craft a
> crash-triggering input are kept out of this public repository; they are available on request for review. This keeps the
> repo from shipping ready-to-run crash tooling for a widely deployed engine, while leaving the method fully reproducible
> from the cited advisories and fix commits.

## Two separate attack surfaces

The split engine has two kinds of attacker-reachable code, and we evaluate them differently.

### 1. The host interface (the new attack surface our design adds) — tested by fuzzing

The sandbox submits compute graphs to the trusted host. This is the one place a compromised sandbox could try to
reach host memory, so it is where we spent the adversarial effort. Method: take each real graph a model produces and
replay it thousands of times with one field of one tensor description mutated, each in its own child process, under
AddressSanitizer. Measured outcome per malformed graph, with and without the host checker:

| | Malformed graphs | Host crashes (assert) | Host memory errors | Unsafe total |
|---|---|---|---|---|
| Without the checker | 5,400 | 725 | 102 | **827 (15%)** |
| With the checker | 4,812 | 0 | 0 | **0** |

Mutations are seeded, so both conditions see the same inputs. The fuzzer also found two bugs in an earlier checker
(unbounded recursion on cyclic graphs; an out-of-range table read while formatting a rejection) and, in a second round,
four more unsafe inputs that slipped through (missing graph sources, output overlapping an input, overwriting a row-index
table before it is read, non-zero unused parameter slots that silently switch a kernel). All are fixed; the table above
is the fixed checker. Raw logs: `eval/fuzz2/` (checker) and `eval/fuzz2-checker-v1/` (the shared without-checker baseline).

### 2. The model-file parsers (the existing bugs) — contained by construction, demonstrated, not weaponized

The 8 model-file advisories (GGUF parser, vocabulary, tokenizer) are in code that, in the split engine, runs inside the
WebAssembly sandbox. WebAssembly confines every load and store to the guest's own linear memory; the host's memory is
not addressable from guest code. So a memory-safety fault in a parser corrupts at most the sandbox, never the host.

We studied this with reversible bug re-injection (`eval/attacks/reinject.py`, restores to the `se-baseline` git tag)
across five model-file families: tensor byte-size overflow (CVE-2025-53630 / CVE-2026-33298), total-size accumulation
overflow (CVE-2026-27940), tensor/kv count overflow, non-monotonic tensor offset, and the tokenizer int32 guard
(CVE-2025-52566). For each we removed the guard its fix added and ran a crafted input three ways: patched native,
vulnerable native under AddressSanitizer, and the vulnerable parser in the sandbox with the host under AddressSanitizer
(`eval/attacks/run_families.sh`, `eval/attacks/craft_gguf.py`).

**Finding: the modern engine has defense-in-depth, so removing a single re-injected guard does not reproduce memory
corruption through the normal model-load path.** For every crafted family input, all three configurations ended in
`handled`: the model-loader's own file-bounds check (separate from the parser guard each advisory fixed) rejects the
malformed metadata before any out-of-bounds access. The host was never corrupted in the split configuration (0 host
memory errors), but neither was the vulnerable native engine, so these inputs do not give a native-corrupts /
sandbox-contains contrast. A random-mutation fuzz of a real model file (`eval/attacks/fuzz_modelfile.py`) gave the same
picture: single-bit flips in the parser region are handled cleanly, because the parser uses a bounds-checked reader.

**What this means, honestly.** Reaching real corruption in the current engine would require defeating all of its layered
checks at once, which is a full working exploit. One of these bugs (CVE-2026-27940) was escalated to a root shell in its
advisory. We deliberately do not build such exploits. So the containment of parser faults rests on two things, not on a
staged native crash:

1. **Architecture.** The parser runs inside WebAssembly, whose memory model makes host memory unaddressable from guest
   code, so any parser fault is confined to the sandbox by construction.
2. **The benign access self-test** (`guest/selftest.cpp`): from inside the sandbox only the model folder is reachable,
   read-only; 8 of 8 attempts to escape are denied.

The strong, measured adversarial result is the graph-interface fuzzing above (827 unsafe to 0): that is the surface our
design newly exposes, where a compromised sandbox could actually try to reach the host.

## What is still open

- The remaining host commands (buffer allocation, tensor reads and writes) still use upstream's checks only; only the
  graph path is covered by our checker and fuzzing so far.
- Host memory addresses still reach the guest inside the patched client; the final interface should use handles.
- A side-by-side comparison with a process sandbox and a container is a required baseline, not yet done.
