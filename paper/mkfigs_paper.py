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
fig, ax = plt.subplots(figsize=(W, 1.25))
labels = ['Model parsing, vocabulary, tokenizer', 'Remote-compute interface', 'HTTP server', 'Tensor kernels']
vals = [8, 4, 1, 0]; y = list(range(len(labels)))[::-1]
ax.barh(y, vals, color=BLUE, height=0.6)
for yi, v in zip(y, vals): ax.text(v + 0.12, yi, str(v), va='center', fontsize=7)
ax.set_yticks(y); ax.set_yticklabels(labels); ax.set_xlim(0, 9); ax.set_xticks([0, 2, 4, 6, 8])
ax.set_xlabel('Published security advisories (13 total)')
ax.xaxis.grid(True, color=GRID, lw=0.5); ax.set_axisbelow(True); ax.spines['left'].set_visible(False); ax.tick_params(axis='y', length=0)
save(fig, 'advisories.pdf')

# Figure 2: generation speed, one panel per model
fig, axes = plt.subplots(1, 3, figsize=(W, 1.55))
for ax, (key, name) in zip(axes, models):
    e = S[key]
    for x, mode, col in [(0, 'native_same', BLUE), (1, 'split', ORANGE)]:
        g = e[mode]['gen_all']; m = e[mode]['gen']
        ax.bar(x, m, width=0.55, color=col)
        ax.scatter([x + 0.38] * len(g), g, s=3, color=col, lw=0, zorder=3)
        ax.text(x, m * 1.03, f'{m:.1f}', ha='center', va='bottom', fontsize=6.5)
    ax.set_xticks([0, 1]); ax.set_xticklabels(['Native', 'Split']); ax.tick_params(axis='x', length=0)
    ax.set_xlim(-0.5, 1.65); ax.set_ylim(0, max(max(e['native_same']['gen_all']), max(e['split']['gen_all'])) * 1.2)
    ax.yaxis.grid(True, color=GRID, lw=0.5); ax.set_axisbelow(True); ax.set_title(f'Qwen2.5 {name}', fontsize=7.5)
axes[0].set_ylabel('Tokens/s')
fig.tight_layout(w_pad=0.6); save(fig, 'speed.pdf')

# Figure 3: sandbox memory vs model size
sizes = {'0.5b@8': 491.4, '1.5b@8': 1117.3, '3b@8': 2104.9}
fig, ax = plt.subplots(figsize=(W, 1.5))
for i, (key, name) in enumerate(models):
    gm = S[key]['split']['guest_mb']
    ax.bar(i - 0.19, sizes[key], width=0.36, color=BLUE); ax.bar(i + 0.19, gm, width=0.36, color=ORANGE)
    ax.text(i - 0.19, sizes[key] + 35, f'{sizes[key]:,.0f}', ha='center', fontsize=6.5)
    ax.text(i + 0.19, gm + 35, f'{gm:.0f}', ha='center', fontsize=6.5)
ax.set_xticks(range(3)); ax.set_xticklabels([f'Qwen2.5 {n}' for _, n in models]); ax.tick_params(axis='x', length=0)
ax.set_ylabel('MB'); ax.set_ylim(0, 2500); ax.yaxis.grid(True, color=GRID, lw=0.5); ax.set_axisbelow(True)
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=ORANGE)],
          labels=['Model file size', 'Sandbox memory'], frameon=False, loc='upper left')
save(fig, 'memory.pdf')

# Figure 4: fuzzing outcomes
fig, ax = plt.subplots(figsize=(W, 1.15))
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
