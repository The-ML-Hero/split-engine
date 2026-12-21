#!/usr/bin/env python3
"""Share of generation time spent on the host (kernels and checker) vs in the sandboxed guest (20-21 Dec 2026).
Runs the split with 1 and 129 generated tokens; the extra time the guest spends waiting on the host, divided by the extra
generation time, is the host's share (prompt-time differences subtracted). 3 repeats per model; output host_share.json."""
import subprocess, re, statistics as st, json
res = {}
for m in ['qwen2.5-0.5b-instruct-q4_k_m', 'qwen2.5-1.5b-instruct-q4_k_m', 'qwen2.5-3b-instruct-q4_k_m']:
    shares = []
    for rep in range(3):
        d = {}
        for n in [1, 129]:
            r = subprocess.run(['host/host', 'guest/guest.wasm', 'models', f'/models/{m}.gguf', 'Write a short story about a lighthouse keeper.',
                                str(n), '1', '0', '1'], capture_output=True, text=True)
            out = r.stdout + r.stderr
            g = float(re.search(r'gen_tps=([0-9.]+)', out)[1]); w = float(re.search(r'waited on host ([0-9.]+)', out)[1])
            p = float(re.search(r'prompt_tps=([0-9.]+)', out)[1]); pt = int(re.search(r'prompt_tokens=(\d+)', out)[1])
            d[n] = (n / g, w, pt / p)
        shares.append((d[129][1] - d[1][1] - (d[129][2] - d[1][2])) / (d[129][0] - d[1][0]) * 100)
    res[m] = shares; print(m, [round(x, 1) for x in shares], 'median', round(st.median(shares), 1))
json.dump(res, open('eval/bench2/host_share.json', 'w'), indent=1)
