#!/usr/bin/env python3
"""Paper and deck figures. Every plotted value is read from eval/suite1_summary.json or stated in PLAN.md."""
import json, pathlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
for f in ['Regular', 'Bold']:
    font_manager.fontManager.addfont(f'/usr/share/fonts/liberation/LiberationSans-{f}.ttf')
plt.rcParams.update({'font.family': 'Liberation Sans', 'font.size': 15, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.edgecolor': '#b9b8b2', 'axes.linewidth': 1, 'xtick.color': '#52514e', 'ytick.color': '#52514e',
                     'axes.labelcolor': '#52514e', 'text.color': '#0b0b0b', 'figure.facecolor': '#fcfcfb', 'axes.facecolor': '#fcfcfb',
                     'savefig.facecolor': '#fcfcfb'})
BLUE, ORANGE, GRID, MUTE = '#2a78d6', '#eb6834', '#e6e5df', '#52514e'
out = pathlib.Path(str(pathlib.Path(__file__).resolve().parents[1]) + '/paper/figs')
S = json.load(open(str(pathlib.Path(__file__).resolve().parents[1]) + '/eval/suite1_summary.json'))

# Figure 1: advisories by component (one series, so no legend; values labelled directly)
fig, ax = plt.subplots(figsize=(10, 4.2))
labels = ['Reading model files, vocabulary, tokenizer', 'Remote-compute interface', 'Web server', 'Maths kernels']
vals = [8, 4, 1, 0]
y = range(len(labels))[::-1]
ax.barh(list(y), vals, color=BLUE, height=0.55)
for yi, v in zip(y, vals):
    ax.text(v + 0.15, yi, str(v), va='center', fontsize=17, fontweight='bold')
ax.set_yticks(list(y)); ax.set_yticklabels(labels, fontsize=15, color='#0b0b0b')
ax.set_xlim(0, 9); ax.set_xticks([0, 2, 4, 6, 8]); ax.set_xlabel('Published security advisories (13 in total)')
ax.xaxis.grid(True, color=GRID, linewidth=1); ax.set_axisbelow(True); ax.spines['left'].set_visible(False); ax.tick_params(axis='y', length=0)
fig.tight_layout(); fig.savefig(out / 'advisories.png', dpi=200); plt.close(fig)

# Figure 2: generation speed, one panel per model (different magnitudes, so separate axes from zero)
models = [('0.5b@8', '0.5B model'), ('1.5b@8', '1.5B model'), ('3b@8', '3B model')]
fig, axes = plt.subplots(1, 3, figsize=(13, 4.6))
for ax, (key, name) in zip(axes, models):
    e = S[key]
    for x, mode, col in [(0, 'native_same', BLUE), (1, 'split', ORANGE)]:
        g = e[mode]['gen_all']; m = e[mode]['gen']
        ax.bar(x, m, width=0.5, color=col)
        ax.scatter([x + 0.33] * len(g), g, s=22, color=col, edgecolor='#fcfcfb', linewidth=0.8, zorder=3)
        ax.text(x, m * 1.02 + 0.2, f'{m:.1f}', ha='center', va='bottom', fontsize=16, fontweight='bold')
    ax.set_xticks([0, 1]); ax.set_xticklabels(['Normal', 'Split']); ax.tick_params(axis='x', length=0, labelsize=15, labelcolor='#0b0b0b')
    ax.set_xlim(-0.55, 1.75); ax.set_ylim(0, max(max(e['native_same']['gen_all']), max(e['split']['gen_all'])) * 1.16)
    ax.yaxis.grid(True, color=GRID, linewidth=1); ax.set_axisbelow(True)
    d = e['split_vs_native_same_gen']
    ax.set_title(f"{name}\nsplit {d['pct']:+.1f}% ({d['lo']:+.1f} to {d['hi']:+.1f})", fontsize=14, color='#0b0b0b', loc='left')
axes[0].set_ylabel('Tokens generated per second')
fig.text(0.01, 0.01, 'Bars: median of 12 runs. Dots: individual runs. Brackets: 95% interval of the change.', fontsize=12, color=MUTE)
fig.tight_layout(rect=(0, 0.04, 1, 1)); fig.savefig(out / 'speed.png', dpi=200); plt.close(fig)

# Figure 3: sandbox memory against model size
sizes = {'0.5b@8': 491.4, '1.5b@8': 1117.3, '3b@8': 2104.9}   # model file size in MB (bytes / 1e6)
fig, ax = plt.subplots(figsize=(10, 4.6))
for i, (key, name) in enumerate(models):
    ax.bar(i - 0.2, sizes[key], width=0.36, color=BLUE); ax.bar(i + 0.2, S[key]['split']['guest_mb'], width=0.36, color=ORANGE)
    ax.text(i - 0.2, sizes[key] + 30, f"{sizes[key]:,.0f} MB", ha='center', fontsize=14, fontweight='bold')
    ax.text(i + 0.2, S[key]['split']['guest_mb'] + 30, f"{S[key]['split']['guest_mb']:.0f} MB", ha='center', fontsize=14, fontweight='bold')
ax.set_xticks(range(3)); ax.set_xticklabels([n for _, n in models], fontsize=15, color='#0b0b0b'); ax.tick_params(axis='x', length=0)
ax.set_ylabel('Megabytes'); ax.set_ylim(0, 2450); ax.yaxis.grid(True, color=GRID, linewidth=1); ax.set_axisbelow(True)
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=ORANGE)],
          labels=['Model file size', 'Memory used inside the sandbox'], frameon=False, loc='upper left', fontsize=14)
fig.tight_layout(); fig.savefig(out / 'memory.png', dpi=200); plt.close(fig)

# Figure 4: load time
fig, ax = plt.subplots(figsize=(10, 4.6))
for i, (key, name) in enumerate(models):
    a, b = S[key]['native_same']['load'], S[key]['split']['load']
    ax.bar(i - 0.2, a, width=0.36, color=BLUE); ax.bar(i + 0.2, b, width=0.36, color=ORANGE)
    ax.text(i - 0.2, a + 0.06, f"{a:.2f} s", ha='center', fontsize=14, fontweight='bold'); ax.text(i + 0.2, b + 0.06, f"{b:.2f} s", ha='center', fontsize=14, fontweight='bold')
ax.set_xticks(range(3)); ax.set_xticklabels([n for _, n in models], fontsize=15, color='#0b0b0b'); ax.tick_params(axis='x', length=0)
ax.set_ylabel('Seconds to load the model'); ax.set_ylim(0, 4); ax.yaxis.grid(True, color=GRID, linewidth=1); ax.set_axisbelow(True)
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=ORANGE)], labels=['Normal engine', 'Split engine'], frameon=False, loc='upper left', fontsize=14)
fig.tight_layout(); fig.savefig(out / 'load.png', dpi=200); plt.close(fig)
print('figures written to', out)
