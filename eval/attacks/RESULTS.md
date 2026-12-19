# Containment evaluation (M6) — results and scope

Updated 19 Dec 2026. Honest about what was and was not tested.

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

We demonstrate this with bug re-injection rather than by reconstructing working exploits. For the GGUF integer-overflow
family (CVE-2025-53630 / CVE-2026-33298), we removed the guard its fix added (`eval/attacks/reinject.py`, reversible to
the `se-baseline` tag) and ran a malformed GGUF (`eval/attacks/craft_gguf.py`) three ways:

| Configuration | Outcome |
|---|---|
| Patched engine (control) | Rejected cleanly by the guard |
| Vulnerable native engine, AddressSanitizer | A downstream file-bounds check stopped the input before corruption |
| Vulnerable parser in the sandbox, host under AddressSanitizer | Guest faulted; **host process survived, 0 host memory errors** |

**Deliberate scope limit.** We did not build working exploits that bypass the engine's other defences. The advisories
note that at least one of these bugs (CVE-2026-27940) was escalated to a root shell; reconstructing such exploits is not
necessary for the containment claim and we do not do it. The claim rests on the WebAssembly isolation model plus the
benign access self-test (`guest/selftest.cpp`: the guest can reach only the model folder, read-only) and the interface
fuzzing above.

## What is still open

- The remaining host commands (buffer allocation, tensor reads and writes) still use upstream's checks only; only the
  graph path is covered by our checker and fuzzing so far.
- Host memory addresses still reach the guest inside the patched client; the final interface should use handles.
- A side-by-side comparison with a process sandbox and a container is a required baseline, not yet done.
