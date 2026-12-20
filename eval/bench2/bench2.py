#!/usr/bin/env python3
"""Benchmark 2 (20 Dec 2026): native vs Wasm split vs upstream's separate-process split, on CPU and GPU.

For each model and configuration, runs are interleaved (one of each config per round) to spread drift evenly.
Records generation and prompt tokens/s from each program's RESULT line, and peak PSS (proportional set size: shared
pages divided among sharers, so summing processes does not double count) over the whole process tree.

  native        eval/native_main (CPU kernels, repacking off) or eval/native_main_vk (all layers on the GPU)
  wasm-split    host/host or host/host-vk running guest/guest.wasm (ours, checker on)
  proc-split    eval/native_rpc_main (ordinary native parser process) -> TCP loopback -> upstream ggml-rpc-server

Usage: bench2.py OUT.json [ROUNDS]; ONLY=cpu or ONLY=gpu limits the configurations. GPU runs are restricted to the RTX 3060 (GGML_VK_VISIBLE_DEVICES=1).
"""
import json, os, re, signal, subprocess, sys, time
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = sys.argv[1]; ROUNDS = int(sys.argv[2]) if len(sys.argv) > 2 else 6
MODELS = os.environ.get('MODELS', 'qwen2.5-0.5b-instruct-q4_k_m qwen2.5-1.5b-instruct-q4_k_m qwen2.5-3b-instruct-q4_k_m').split()
PROMPT = 'Write a short story about a lighthouse keeper who finds a message in a bottle. '
N_GEN, REPEAT = 128, int(os.environ.get('REPEAT', '8'))   # prompt is repeated to make prompt processing measurable
RPC = f'{R}/build-rpc-vk/bin/ggml-rpc-server'
VK = {'GGML_VK_VISIBLE_DEVICES': '1'}

def tree(pid):
    out, todo = [], [pid]
    while todo:
        p = todo.pop(); out.append(p)
        try:
            for t in os.listdir(f'/proc/{p}/task'):
                todo += [int(c) for c in open(f'/proc/{p}/task/{t}/children').read().split()]
        except OSError: pass
    return out

def pss_kb(pids):
    tot = 0
    for p in pids:
        try:
            for line in open(f'/proc/{p}/smaps_rollup'):
                if line.startswith('Pss:'): tot += int(line.split()[1])
        except OSError: pass
    return tot

def run(cmd, env, extra_pids=()):
    e = dict(os.environ); e.update(env)
    p = subprocess.Popen(cmd, env=e, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    peak = peak_main = 0
    while p.poll() is None:
        mine = pss_kb(tree(p.pid)); peak_main = max(peak_main, mine)
        peak = max(peak, mine + (pss_kb(list(extra_pids)) if extra_pids else 0)); time.sleep(0.05)
    out = p.stdout.read()
    m = re.search(r'prompt_tps=([0-9.]+) gen_tokens=\d+ gen_tps=([0-9.]+)', out)
    o = re.search(r'^OUTPUT:(.*)$', out, re.M)
    return {'prompt_tps': float(m.group(1)) if m else None, 'gen_tps': float(m.group(2)) if m else None,
            'peak_pss_mb': peak / 1024, 'client_pss_mb': peak_main / 1024, 'output': o.group(1)[:80] if o else None}

def proc_split(model, device, env):
    port = '50093'
    e = dict(os.environ); e.update(env)
    srv = subprocess.Popen([RPC, '-d', device, '-t', '8', '-p', port], env=e, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    import socket
    for _ in range(400):   # wait until the server accepts connections (device start-up can take seconds)
        try: socket.create_connection(('127.0.0.1', int(port)), timeout=0.2).close(); break
        except OSError: time.sleep(0.05)
    try:
        r = run([f'{R}/eval/native_rpc_main', f'{R}/models/{model}.gguf', PROMPT, str(N_GEN), str(REPEAT), '0', '1'],
                {'SE_ENDPOINT': f'127.0.0.1:{port}'}, extra_pids=tree(srv.pid))   # client_pss_mb: the parser process alone
    finally:
        srv.send_signal(signal.SIGTERM); srv.wait()
    return r

def configs(model):
    mp, gp = f'{R}/models/{model}.gguf', f'/models/{model}.gguf'
    a = [PROMPT, str(N_GEN), str(REPEAT), '0', '1']   # dump off, warm-up on
    return {
        'cpu/native':     lambda: run([f'{R}/eval/native_main', mp] + a, {'SE_NOEXTRA': '1'}),
        'cpu/wasm-split': lambda: run([f'{R}/host/host', f'{R}/guest/guest.wasm', f'{R}/models', gp] + a, {}),
        'cpu/proc-split': lambda: proc_split(model, 'CPU', {}),
        'gpu/native':     lambda: run([f'{R}/eval/native_main_vk', mp] + a, {**VK, 'SE_NGL': '999'}),
        'gpu/wasm-split': lambda: run([f'{R}/host/host-vk', f'{R}/guest/guest.wasm', f'{R}/models', gp] + a, {**VK, 'SE_DEVICE': 'Vulkan0'}),
        'gpu/proc-split': lambda: proc_split(model, 'Vulkan0', VK),
    }

res = {}
for model in MODELS:
    cs = configs(model)
    if os.environ.get('ONLY'): cs = {k: v for k, v in cs.items() if k.startswith(os.environ['ONLY'] + '/')}
    for rnd in range(ROUNDS):
        for name, fn in cs.items():
            r = fn(); res.setdefault(model, {}).setdefault(name, []).append(r)
            print(f'{model} round {rnd} {name}: gen {r["gen_tps"]} prompt {r["prompt_tps"]} pss {r["peak_pss_mb"]:.0f} MB', flush=True)
            json.dump(res, open(OUT, 'w'), indent=1)
print('done')
