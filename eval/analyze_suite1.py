#!/usr/bin/env python3
"""Summarize eval/suite1_raw.txt into eval/suite1_summary.json. Medians with a bootstrap 95% interval of the
ratio split / native_same (paired by round)."""
import pathlib, re, json, statistics, collections, random
rows = []
for line in open(str(pathlib.Path(__file__).resolve().parents[1]) + '/eval/suite1_raw.txt'):
    m = re.search(r'model=qwen2\.5-(\S+?)-instruct\S* mode=(\S+) threads=(\d+) round=(\d+) RESULT load_s=(\S+) prompt_tokens=(\d+) prompt_tps=(\S+) gen_tokens=(\d+) gen_tps=(\S+)', line)
    if not m: continue
    r = dict(model=m[1], mode=m[2], threads=int(m[3]), round=int(m[4]), load=float(m[5]), prompt=float(m[7]), gen=float(m[9]))
    h = re.search(r'sends (\d+) \(([\d.]+) MB\), recvs (\d+) \(([\d.]+) MB\), guest memory high-water ([\d.]+) MB', line)
    if h: r.update(sends=int(h[1]), sent_mb=float(h[2]), recv_mb=float(h[4]), guest_mb=float(h[5]))
    rows.append(r)
med = statistics.median
random.seed(1)
def boot_ratio(a, b, n=20000):
    k = len(a); out = []
    for _ in range(n):
        idx = [random.randrange(k) for _ in range(k)]
        out.append(med([a[i] for i in idx]) / med([b[i] for i in idx]))
    out.sort(); return out[int(.025*n)], out[int(.975*n)]
summary = {}
keys = sorted({(r['model'], r['threads']) for r in rows}, key=lambda k: (float(k[0].rstrip('b')), -k[1]))
for model, T in keys:
    sel = lambda mode: sorted([r for r in rows if r['model']==model and r['threads']==T and r['mode']==mode], key=lambda r: r['round'])
    entry = {}
    for mode in ['native', 'native_same', 'split']:
        s = sel(mode)
        if not s: continue
        entry[mode] = dict(n=len(s), load=med(r['load'] for r in s), prompt=med(r['prompt'] for r in s), gen=med(r['gen'] for r in s),
                           gen_min=min(r['gen'] for r in s), gen_max=max(r['gen'] for r in s), gen_all=[r['gen'] for r in s], prompt_all=[r['prompt'] for r in s])
        if mode == 'split': entry[mode].update(guest_mb=med(r['guest_mb'] for r in s), sent_mb=med(r['sent_mb'] for r in s), recv_mb=med(r['recv_mb'] for r in s))
    for base in ['native_same', 'native']:
        if base in entry and 'split' in entry:
            a, b = sel('split'), sel(base); k = min(len(a), len(b))
            for metric in ['gen', 'prompt']:
                lo, hi = boot_ratio([r[metric] for r in a[:k]], [r[metric] for r in b[:k]])
                entry[f'split_vs_{base}_{metric}'] = dict(pct=100*(entry['split'][metric]/entry[base][metric]-1), lo=100*(lo-1), hi=100*(hi-1))
    summary[f'{model}@{T}'] = entry
json.dump(summary, open(str(pathlib.Path(__file__).resolve().parents[1]) + '/eval/suite1_summary.json', 'w'), indent=1)
for k, e in summary.items():
    print(k)
    for mode in ['native', 'native_same', 'split']:
        if mode in e:
            x = e[mode]; extra = f"  guest {x['guest_mb']:.0f} MB, sent {x['sent_mb']:.1f} MB" if mode == 'split' else ''
            print(f"  {mode:12s} n={x['n']:2d} load {x['load']:.2f}s prompt {x['prompt']:6.1f} gen {x['gen']:6.2f} [{x['gen_min']:.2f}, {x['gen_max']:.2f}]{extra}")
    for kk in e:
        if kk.startswith('split_vs'): print(f"  {kk}: {e[kk]['pct']:+.1f}% (95% interval {e[kk]['lo']:+.1f} to {e[kk]['hi']:+.1f})")
