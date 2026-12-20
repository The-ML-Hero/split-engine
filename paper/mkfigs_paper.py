#!/usr/bin/env python3
"""Column-width vector figures for the LaTeX paper. Values read from eval/*summary.json (same data as mkfigs.py)."""
import json, pathlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

R = pathlib.Path(__file__).resolve().parents[1]
OUT = R / 'paper/latex/figs'; OUT.mkdir(parents=True, exist_ok=True)
S = json.load(open(R / 'eval/suite1_summary.json'))
F = json.load(open(R / 'eval/fuzz2_summary.json'))
plt.rcParams.update({'font.family': 'serif', 'font.serif': ['Liberation Serif', 'Times New Roman', 'DejaVu Serif'],
                     'font.size': 7.5, 'axes.labelsize': 7.5, 'xtick.labelsize': 7, 'ytick.labelsize': 7, 'legend.fontsize': 7,
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.linewidth': 0.6, 'xtick.major.width': 0.6,
                     'ytick.major.width': 0.6, 'pdf.fonttype': 42, 'figure.facecolor': 'white', 'savefig.facecolor': 'white'})
BLUE, ORANGE, GREY, GRID = '#2b6cb0', '#dd6b20', '#4a5568', '#e2e8f0'
W = 3.33  # one ACM column, inches
models = [('0.5b@8', '0.5B'), ('1.5b@8', '1.5B'), ('3b@8', '3B')]

def save(fig, name):
    fig.savefig(OUT / name, bbox_inches='tight', pad_inches=0.02); plt.close(fig)

# Figure 1: advisories by component
fig, ax = plt.subplots(figsize=(W, 1.15))
labels = ['Model parsing, vocabulary, tokenizer', 'Remote-compute interface', 'HTTP server', 'Tensor kernels']
vals = [8, 4, 1, 0]; y = list(range(len(labels)))[::-1]
ax.barh(y, vals, color=BLUE, height=0.6)
for yi, v in zip(y, vals): ax.text(v + 0.12, yi, str(v), va='center', fontsize=7)
ax.set_yticks(y); ax.set_yticklabels(labels); ax.set_xlim(0, 9); ax.set_xticks([0, 2, 4, 6, 8])
ax.set_xlabel('Published security advisories (13 total)')
ax.xaxis.grid(True, color=GRID, lw=0.5); ax.set_axisbelow(True); ax.spines['left'].set_visible(False); ax.tick_params(axis='y', length=0)
save(fig, 'advisories.pdf')

# Figure 2: generation speed relative to native, CPU and GPU, Wasm split vs process split (eval/bench2)
import random, statistics as st
B = json.load(open(R / 'eval/bench2/bench2.json'))   # GPU: 6 rounds
BC = json.load(open(R / 'eval/bench2/bench2_cpu20.json'))   # CPU: 20 rounds
def boot(a, b, n=4000):
    random.seed(1); r = sorted(st.median([random.choice(b) for _ in b]) / st.median([random.choice(a) for _ in a]) for _ in range(n))
    return r[int(.025 * n)], r[int(.975 * n)]
fig, axes = plt.subplots(1, 2, figsize=(W, 1.7), sharey=True)
for ax, dev in zip(axes, ['cpu', 'gpu']):
    for mi, (key, name) in enumerate(models):
        m = {'0.5b@8': 'qwen2.5-0.5b-instruct-q4_k_m', '1.5b@8': 'qwen2.5-1.5b-instruct-q4_k_m', '3b@8': 'qwen2.5-3b-instruct-q4_k_m'}[key]
        S2 = BC if dev == 'cpu' else B
        nat = [x['gen_tps'] for x in S2[m][f'{dev}/native']]; base = st.median(nat)
        for k, (cfg, col) in enumerate([('wasm-split', ORANGE), ('proc-split', GREY)]):
            v = [x['gen_tps'] for x in S2[m][f'{dev}/{cfg}']]; x = mi + (k - 0.5) * 0.36
            med = st.median(v) / base * 100; lo, hi = boot(nat, v)
            ax.bar(x, med, width=0.34, color=col, label=['Wasm split (ours)', 'Process split'][k] if mi == 0 else None)
            ax.errorbar(x, med, yerr=[[med - lo * 100], [hi * 100 - med]], color='#1a202c', lw=0.6, capsize=1.5)
            ax.scatter([x] * len(v), [t / base * 100 for t in v], s=2, color='#1a202c', lw=0, zorder=3)
    ax.axhline(100, color=BLUE, lw=0.8); ax.set_ylim(75, 115)
    ax.set_xticks(range(3)); ax.set_xticklabels([n for _, n in models]); ax.tick_params(axis='x', length=0)
    ax.set_title('CPU (8 threads)' if dev == 'cpu' else 'GPU (RTX 3060, Vulkan)', fontsize=7.5)
    ax.yaxis.grid(True, color=GRID, lw=0.5); ax.set_axisbelow(True)
axes[0].set_ylabel('% of native tokens/s')
fig.legend(*axes[0].get_legend_handles_labels(), frameon=False, loc='upper center', ncol=2, fontsize=6.5, handlelength=1,
           bbox_to_anchor=(0.5, 1.07))
fig.tight_layout(w_pad=0.5); save(fig, 'speed.pdf')

# Figure 3: sandbox memory vs model size (reserved linear memory from suite1, resident pages from eval/bench2/tenant_mem.json)
sizes = {'0.5b@8': 491.4, '1.5b@8': 1117.3, '3b@8': 2104.9}
TM = json.load(open(R / 'eval/bench2/tenant_mem.json'))
mk = {'0.5b@8': 'qwen2.5-0.5b-instruct-q4_k_m', '1.5b@8': 'qwen2.5-1.5b-instruct-q4_k_m', '3b@8': 'qwen2.5-3b-instruct-q4_k_m'}
fig, ax = plt.subplots(figsize=(W, 1.35))
for i, (key, name) in enumerate(models):
    vals = [(sizes[key], BLUE), (TM[mk[key]]['guest_reserved_mb'], '#f6ad55'), (TM[mk[key]]['guest_rss_mb'], ORANGE)]
    for k, (v, col) in enumerate(vals):
        x = i + (k - 1) * 0.26
        ax.bar(x, v, width=0.24, color=col); ax.text(x, v + 35, f'{v:,.0f}', ha='center', fontsize=6)
ax.set_xticks(range(3)); ax.set_xticklabels([f'Qwen2.5 {n}' for _, n in models]); ax.tick_params(axis='x', length=0)
ax.set_ylabel('MB'); ax.set_ylim(0, 2500); ax.yaxis.grid(True, color=GRID, lw=0.5); ax.set_axisbelow(True)
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in [BLUE, '#f6ad55', ORANGE]],
          labels=['Model file size', 'Sandbox reserved', 'Sandbox resident'], frameon=False, loc='upper left')
save(fig, 'memory.pdf')

# Figure 4: fuzzing outcomes
fig, ax = plt.subplots(figsize=(W, 1.0))
kinds = [('abort', 'Host aborted (kernel assertion)', ORANGE), ('memory-error', 'Memory fault (ASan)', BLUE), ('segfault', 'Segfault', GREY)]
for i, mode in enumerate(['nocheck', 'check']):
    s = F[mode]; left = 0
    for k, _, c in kinds:
        v = s['outcomes'].get(k, 0)
        if v: ax.barh(i, v, left=left, color=c, height=0.55); left += v
    ax.text(left + 12, i, f"{s['unsafe']:,} of {s['total']:,} unsafe", va='center', fontsize=7)
ax.set_yticks([0, 1]); ax.set_yticklabels(['Without checker', 'With checker']); ax.set_ylim(1.55, -0.55)
ax.set_xlim(0, F['nocheck']['unsafe'] * 1.35); ax.set_xlabel('Malformed graphs with an unsafe outcome')
ax.xaxis.grid(True, color=GRID, lw=0.5); ax.set_axisbelow(True); ax.spines['left'].set_visible(False); ax.tick_params(axis='y', length=0)
present = [(n, c) for k, n, c in kinds if F['nocheck']['outcomes'].get(k, 0) or F['check']['outcomes'].get(k, 0)]
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for _, c in present], labels=[n for n, _ in present],
          frameon=False, loc='lower right', fontsize=6.5, bbox_to_anchor=(1.0, 0.02))
save(fig, 'fuzz.pdf')
print('figures ->', OUT)
