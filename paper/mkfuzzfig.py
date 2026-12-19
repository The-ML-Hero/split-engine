#!/usr/bin/env python3
"""Fuzzing comparison figure from eval/fuzz2_summary.json (run eval/analyze_fuzz.py first)."""
import json, pathlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager

R = pathlib.Path(__file__).resolve().parents[1]
for f in ['Regular', 'Bold']:
    font_manager.fontManager.addfont(f'/usr/share/fonts/liberation/LiberationSans-{f}.ttf')
plt.rcParams.update({'font.family': 'Liberation Sans', 'font.size': 15, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.edgecolor': '#b9b8b2', 'xtick.color': '#52514e', 'ytick.color': '#52514e', 'axes.labelcolor': '#52514e',
                     'text.color': '#0b0b0b', 'figure.facecolor': '#fcfcfb', 'axes.facecolor': '#fcfcfb', 'savefig.facecolor': '#fcfcfb'})
S = json.load(open(R / 'eval/fuzz2_summary.json'))
# Unsafe outcomes per 1,000 malformed graphs, split by kind. Same seeded mutations in both conditions.
kinds = [('abort', 'Host process crashed'), ('memory-error', 'Memory error (AddressSanitizer)'), ('segfault', 'Segmentation fault')]
fig, ax = plt.subplots(figsize=(11, 4.6))
labels = ['Without checker', 'With checker']
colors = {'abort': '#eb6834', 'memory-error': '#2a78d6', 'segfault': '#1baf7a'}
for i, mode in enumerate(['nocheck', 'check']):
    s = S[mode]; total = s['total']; left = 0
    for k, name in kinds:
        v = s['outcomes'].get(k, 0)
        if v:
            ax.barh(i, v, left=left, color=colors[k], height=0.5, edgecolor='#fcfcfb', linewidth=2)
            left += v
    ax.text(left + max(S['nocheck']['unsafe'], 1) * 0.015, i, f"{s['unsafe']:,} unsafe of {total:,}", va='center', fontsize=16, fontweight='bold')
ax.set_yticks([0, 1]); ax.set_yticklabels(labels, fontsize=16, color='#0b0b0b'); ax.invert_yaxis()
ax.set_xlabel('Malformed graphs with an unsafe outcome')
ax.set_xlim(0, S['nocheck']['unsafe'] * 1.45 + 1)
ax.xaxis.grid(True, color='#e6e5df'); ax.set_axisbelow(True); ax.spines['left'].set_visible(False); ax.tick_params(axis='y', length=0)
present = [k for k, _ in kinds if S['nocheck']['outcomes'].get(k, 0) or S['check']['outcomes'].get(k, 0)]
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=colors[k]) for k in present], labels=[n for k, n in kinds if k in present],
          frameon=False, loc='lower right', fontsize=13)
fig.tight_layout(); fig.savefig(R / 'paper/figs/fuzz.png', dpi=200)
print('written', R / 'paper/figs/fuzz.png')
