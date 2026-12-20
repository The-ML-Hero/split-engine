# End-to-end containment with a planted bug (20 Dec 2026)

**Two versions.** (1) In the real inference pipeline (main result, `run_containment_real.sh`): the bug is planted in a
patched copy of llama.cpp's own GGUF parser, linked into test builds of the unmodified native engine and of our sandboxed
guest, which then load a real model (Qwen2.5 0.5B, two metadata keys added) and generate text. (2) A standalone test program
(below), run 1,000 times. Both give the same split.

| Real pipeline | Native engine | Sandboxed engine |
|---|---|---|
| Harmless key values | loads and answers "Paris..." | loads and answers "Paris..." (same text) |
| Targeted write at the host secret | secret overwritten, and the engine still answers correctly | guest trap; host secret intact |
| 200 random write targets | 200 host crashes (SIGSEGV) | 199 guest traps, 1 write landed in guest memory; 0 host crashes or corruption |

Build: `build_planted_engine.sh` (outputs gitignored; the llama.cpp tree is never modified). Output: `results_real.txt`.

## Standalone version

**Why a planted bug.** Re-injecting the published advisories (eval/attacks/) gave a negative result: the current engine's
layered checks stop every single-guard re-injection, so the vulnerable native engine was never corrupted either. That
leaves no contrast to measure. The standard way to evaluate a sandbox in that situation is a planted bug: a defect of a
known class that is guaranteed to fire, run under the same inputs with and without the sandbox.

**The planted bug** (`planted.cpp`, a separate test program, never part of the engine). It parses the file with
llama.cpp's real GGUF parser, allocates a table sized by one metadata value, and writes a second metadata value at an
index taken from the file without a bounds check: an out-of-bounds heap write driven by model metadata, the class of the
published vocabulary and tokenizer advisories. The same source is built natively (the loader runs inside the host
process, next to a host secret) and to WebAssembly (the loader runs in the sandbox; the secret is in the host).

**Attacker advantage.** ASLR is disabled (`setarch -R`) and the attacker is told the exact address of the host secret
and of the table. This is the most favourable case for the attacker.

| Test | Native loader | Sandboxed loader |
|---|---|---|
| Targeted write at the host secret | secret overwritten (0x5AFE... -> 0x4141...), process carries on, no error | guest traps (out-of-bounds memory access); host secret intact |
| 1,000 random write targets (index uniform in +-2^40) | 1,000 host crashes (SIGSEGV) | 1,000 guest traps; 0 host crashes; host secret intact every time |

The native outcome is the dangerous one: the targeted write corrupts host state silently. In the sandbox a 32-bit guest
address can only name the guest's own linear memory; any write outside it traps inside the sandbox, and the host,
which owns the secret, keeps running.

Reproduce: `eval/containment/run_containment.sh` (output in `results.txt`).
