# Background: literature survey of 10 November 2026

These files record how the project's direction was chosen. They are kept for reference and are not current.

| File | Contents |
|---|---|
| `research-survey-2026-11-10.md` | Synthesis report. It recommended an idea called Tandem (coordinating agent tool code with an on-device LLM). That idea was **dropped** on the same day, because there is little evidence that small on-device models run such agents. The split engine was chosen instead. |
| `notes/wasm_ml_performance.md` | WebAssembly as a target for ML inference: speed, SIMD, memory limits, wasi-nn |
| `notes/wasm_serverless_migration.md` | Wasm serverless platforms, snapshots and migration, Pie |
| `notes/edge_llm_inference.md` | LLM inference on edge and memory-limited devices |
| `notes/llm_isolation_security.md` | Multi-tenant LLM serving attacks and defences, Wasm isolation |
| `notes/agent_sandboxing.md` | Sandboxes for LLM agent tools and generated code |
| `notes/cpu_quotas_and_venues.md` | CPU quota effects on latency, and venue deadlines (estimates as of November 2026) |

Provenance: the original files were lost when the folder that held them was moved. These copies were recovered from the
saved session transcripts: the report is its final version as read back after the author's last edits, and each note is the
text its author wrote. Many cited sources are preprints, and the notes flag which claims were not verified.
