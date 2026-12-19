# Real-attack evaluation plan (M6)

Goal: show that the public proof-of-concept inputs from llama.cpp's own advisories are contained.

Method (bug re-injection): for each advisory, restore the vulnerable code on the pinned commit by reverting its fix, then
run the advisory's proof-of-concept input three ways:

1. unmodified engine with the bug re-injected, built with AddressSanitizer: expect a detected memory error or crash;
2. split engine with the bug re-injected in the sandboxed code: expect the error to stay inside the sandbox
   (the sandbox may trap, or may continue with corrupted sandbox memory), the host process to survive, the host's
   memory-error detector to stay silent, and no file or network access outside the sandbox;
3. split engine without the bug: control.

For the remote-compute-interface advisories, replay the malformed requests against the checked host instead.

Public advisory texts, including their proof-of-concept descriptions, are saved in `advisories/`.

| Published | Advisory | CVE | Severity | Class | Fixed in | Summary |
|---|---|---|---|---|---|---|
| 2024-04-26 | GHSA-p5mv-gjc5-mwqv | CVE-2024-32878 | high | model file | b2740 | Use of Uninitialized Variable Vulnerability in gguf_init_fro |
| 2024-07-22 | GHSA-49q7-2jmh-92fp | CVE-2024-41130 | medium | model file | b3427 | Null pointer dereference in gguf_init_from_file |
| 2024-08-12 | GHSA-mqp6-7pv6-fqjf | CVE-2024-42477 | medium | rpc interface | >= b3561 | global-buffer-overflow in ggml_type_size |
| 2024-08-12 | GHSA-5vm9-p64x-gqw9 | CVE-2024-42478 | medium | rpc interface | >= b3561 | Arbitrary Address Read in rpc_server::get_tensor |
| 2024-08-12 | GHSA-wcr5-566p-9cwj | CVE-2024-42479 | critical | rpc interface | >= b3561 | Write-what-where in rpc_server::set_tensor |
| 2025-06-14 | GHSA-8wwf-w4qm-gpqr | CVE-2025-49847 | high | model file | >= b5662 | Buffer Overflow in llama.cpp via Malicious GGUF Model – Expl |
| 2025-06-23 | GHSA-7rxv-5jhh-j6xx | CVE-2025-52566 | high | model file | b5721 | Tokenizer signed vs. unsigned heap overflow |
| 2025-06-25 | GHSA-g4cc-763q-h9h6 | - | medium | model file | c33fe8b8 | Heap-based Buffer Over-read in llama_model_load |
| 2025-07-10 | GHSA-vgg9-87g3-85w8 | CVE-2025-53630 | high | model file | 26a48ad | Integer Overflow in GGUF Parser can lead to Heap Out-of-Boun |
| 2026-01-05 | GHSA-8947-pfff-2f3c | CVE-2026-21869 | low | server | >= c78fb90 | Out-of-bounds Write in llama.cpp llama-server |
| 2026-03-12 | GHSA-3p4r-fq3f-q74v | CVE-2026-27940 | high | model file | >= b8146 | Heap Buffer Overflow via Integer Overflow in `mem_size` Calc |
| 2026-03-18 | GHSA-96jg-mvhq-q7q7 | CVE-2026-33298 | high | model file | b7824 | Heap Buffer Overflow via Integer Overflow in GGUF Tensor Par |
| 2026-03-26 | GHSA-j8rj-fmpv-wcxw | CVE-2026-34159 | critical | rpc interface |  | Unauthenticated RCE via GRAPH_COMPUTE buffer=0 bypass in lla |
