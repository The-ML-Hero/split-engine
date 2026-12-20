#!/usr/bin/env python3
"""Summarise the fuzz comparison in eval/fuzz2/ into eval/fuzz2_summary.json and a printed table.

Each log line "[fuzz-outcome] <outcome> | <field> | tensor ..." is one malformed graph run in its own child process.
"""
import collections, json, pathlib, re

R = pathlib.Path(__file__).resolve().parents[1]
rows = []
import sys
# Usage: analyze_fuzz.py [CHECK_DIR [NOCHECK_DIR]]  (defaults: eval/fuzz2 for both). The without-checker results do not
# depend on the checker version, and mutations are seeded, so they can come from an earlier campaign.
check_dir = R / (sys.argv[1] if len(sys.argv) > 1 else 'eval/fuzz2')
nocheck_dir = R / (sys.argv[2] if len(sys.argv) > 2 else str(check_dir.relative_to(R)))
logs = [(l, 'check') for l in sorted(check_dir.glob('*-check-*.log'))] + [(l, 'nocheck') for l in sorted(nocheck_dir.glob('*-nocheck-*.log'))]
for log, _mode in logs:
    m = re.match(r'(.+)-(check|nocheck)-seed(\d+)\.log$', log.name)
    if not m:
        continue
    model, mode, seed = m[1], m[2], int(m[3])
    for line in log.read_text(errors='replace').splitlines():
        if line.startswith('[fuzz-outcome] '):
            parts = [p.strip() for p in line[len('[fuzz-outcome] '):].split('|')]
            outcome = parts[0]
            field = parts[1] if len(parts) > 2 else parts[1] if len(parts) > 1 else '?'
            rows.append(dict(model=model, mode=mode, seed=seed, outcome=outcome, field=field))

UNSAFE = {'memory-error', 'abort', 'segfault', 'other-signal', 'other-exit'}
summary = {}
for mode in ['check', 'nocheck']:
    sel = [r for r in rows if r['mode'] == mode]
    c = collections.Counter(r['outcome'] for r in sel)
    changed = [r for r in sel if r['field'] != 'no change']
    summary[mode] = dict(total=len(sel), changed=len(changed), outcomes=dict(c),
                         unsafe=sum(v for k, v in c.items() if k in UNSAFE),
                         ran_by_field=dict(collections.Counter(r['field'] for r in sel if r['outcome'] == 'ran')),
                         unsafe_by_field=dict(collections.Counter(r['field'] for r in sel if r['outcome'] in UNSAFE)))
summary['models'] = sorted({r['model'] for r in rows})
summary['sources'] = dict(check=str(check_dir.relative_to(R)), nocheck=str(nocheck_dir.relative_to(R)))
summary['seeds'] = sorted({r['seed'] for r in rows})
json.dump(summary, open(R / 'eval/fuzz3_summary.json', 'w'), indent=1)

for mode in ['check', 'nocheck']:
    s = summary[mode]
    print(f"{'with checker' if mode == 'check' else 'without checker'}: {s['total']} malformed graphs ({s['changed']} changed a field)")
    for k, v in sorted(s['outcomes'].items(), key=lambda kv: -kv[1]):
        print(f"  {k:18s} {v}")
    print(f"  unsafe outcomes: {s['unsafe']}  by field: {s['unsafe_by_field']}")
    print(f"  ran, by field changed: {s['ran_by_field']}")
