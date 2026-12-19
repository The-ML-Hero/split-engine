#!/usr/bin/env python3
"""List every function a Wasm module imports: its complete interface to the outside world."""
import sys, collections
data = open(sys.argv[1], 'rb').read()
def leb(i):
    r = s = 0
    while True:
        b = data[i]; i += 1; r |= (b & 0x7f) << s; s += 7
        if not b & 0x80: return r, i
def name(i):
    n, i = leb(i); return data[i:i+n].decode(), i + n
assert data[:4] == b'\0asm'
i = 8; imports = collections.defaultdict(list)
while i < len(data):
    sid = data[i]; size, i = leb(i + 1); end = i + size
    if sid == 2:
        count, j = leb(i)
        for _ in range(count):
            mod, j = name(j); fld, j = name(j); kind = data[j]; j += 1
            if kind == 0: _, j = leb(j)
            elif kind == 1: j += 1; flags, j = leb(j); _, j = leb(j); j = leb(j)[1] if flags & 1 else j
            elif kind == 2: flags, j = leb(j); _, j = leb(j); j = leb(j)[1] if flags & 1 else j
            elif kind == 3: j += 2
            elif kind == 4: j += 1; _, j = leb(j)
            imports[mod].append(fld)
    i = end
total = sum(len(v) for v in imports.values())
print(f"{sys.argv[1].split('/')[-1]}: {total} imported functions")
for mod, fs in sorted(imports.items()):
    print(f"  {mod} ({len(fs)}): {', '.join(sorted(fs))}")
