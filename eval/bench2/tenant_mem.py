#!/usr/bin/env python3
"""Per-tenant memory, same metric on both sides (20 Dec 2026).
Process split: the parser process (eval/native_rpc_main against upstream ggml-rpc-server), sampled every 50 ms from
/proc/PID/smaps_rollup: PSS, and USS = Private_Clean + Private_Dirty (memory only this process holds, i.e. what one more
such process would add), and Anonymous (excludes file-backed code, which further processes would share). Reported at peak and at the last sample before exit (steady state after generation).
Wasm split: resident pages of the guest's linear memory (host/host with SE_GUEST_PSS), private to the instance."""
import os, re, socket, subprocess, sys, time, json
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = 'Write a short story about a lighthouse keeper who finds a message in a bottle. '
def rollup(pid):
    d = {}
    try:
        for l in open(f'/proc/{pid}/smaps_rollup'):
            k, *v = l.split()
            if v and v[0].isdigit(): d[k.rstrip(':')] = int(v[0])
    except OSError: pass
    return d
out = {}
for m in ['qwen2.5-0.5b-instruct-q4_k_m', 'qwen2.5-1.5b-instruct-q4_k_m', 'qwen2.5-3b-instruct-q4_k_m']:
    srv = subprocess.Popen([f'{R}/build-rpc-vk/bin/ggml-rpc-server', '-d', 'CPU', '-t', '8', '-p', '50094'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           env={**os.environ, 'GGML_VK_VISIBLE_DEVICES': '1'})
    for _ in range(400):
        try: socket.create_connection(('127.0.0.1', 50094), timeout=0.2).close(); break
        except OSError: time.sleep(0.05)
    c = subprocess.Popen([f'{R}/eval/native_rpc_main', f'{R}/models/{m}.gguf', P, '128', '8', '0', '1'], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, env={**os.environ, 'SE_ENDPOINT': '127.0.0.1:50094'})
    peak_pss = peak_uss = last_pss = last_uss = last_anon = 0
    while c.poll() is None:
        d = rollup(c.pid)
        if d:
            last_pss, last_uss, last_anon = d.get('Pss', 0), d.get('Private_Clean', 0) + d.get('Private_Dirty', 0), d.get('Anonymous', 0)
            peak_pss, peak_uss = max(peak_pss, last_pss), max(peak_uss, last_uss)
        time.sleep(0.05)
    srv.terminate(); srv.wait()
    g = subprocess.run([f'{R}/host/host', f'{R}/guest/guest.wasm', f'{R}/models', f'/models/{m}.gguf', P, '128', '8', '0', '1'],
                       env={**os.environ, 'SE_GUEST_PSS': '1'}, capture_output=True, text=True).stderr
    gm = re.search(r'guest linear memory RSS ([0-9.]+) MB, PSS ([0-9.]+) MB \(reserved ([0-9.]+) MB\)', g)
    out[m] = {'proc_peak_pss_mb': peak_pss / 1024, 'proc_peak_uss_mb': peak_uss / 1024, 'proc_end_pss_mb': last_pss / 1024,
              'proc_end_uss_mb': last_uss / 1024, 'proc_end_anon_mb': last_anon / 1024, 'guest_rss_mb': float(gm[1]), 'guest_pss_mb': float(gm[2]), 'guest_reserved_mb': float(gm[3])}
    print(m, {k: round(v, 1) for k, v in out[m].items()}, flush=True)
json.dump(out, open(f'{R}/eval/bench2/tenant_mem.json', 'w'), indent=1)
