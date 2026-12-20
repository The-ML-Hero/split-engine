#!/usr/bin/env python3
"""Copy a real GGUF model file and add int64 metadata keys (here planted.idx / planted.val), moving the tensor data so the
file stays valid. Usage: inject_kv.py IN.gguf OUT.gguf key=value [key=value ...]"""
import struct, sys
src, dst, kvs = sys.argv[1], sys.argv[2], [a.split('=', 1) for a in sys.argv[3:]]
f = open(src, 'rb'); b = f.read(1 << 26)   # metadata and tensor infos are well inside the first 64 MB
assert b[:4] == b'GGUF'
ver, n_t, n_kv = struct.unpack_from('<IQQ', b, 4); o = 24
SZ = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}
def skip_val(t, o):
    if t == 8: (n,) = struct.unpack_from('<Q', b, o); return o + 8 + n
    if t == 9:
        et, n = struct.unpack_from('<IQ', b, o); o += 12
        for _ in range(n): o = skip_val(et, o)
        return o
    return o + SZ[t]
align = 32
for _ in range(n_kv):
    (kl,) = struct.unpack_from('<Q', b, o); key = b[o + 8:o + 8 + kl].decode(); o += 8 + kl
    (t,) = struct.unpack_from('<I', b, o); o += 4
    if key == 'general.alignment': (align,) = struct.unpack_from('<I', b, o)
    o = skip_val(t, o)
kv_end = o
for _ in range(n_t):
    (nl,) = struct.unpack_from('<Q', b, o); o += 8 + nl
    (nd,) = struct.unpack_from('<I', b, o); o += 4 + 8 * nd + 4 + 8
ti_end = o; data_start = (ti_end + align - 1) // align * align
extra = b''
for k, v in kvs:
    kb = k.encode(); v = int(v, 0); v = v - (1 << 64) if v >= 1 << 63 else v
    extra += struct.pack('<Q', len(kb)) + kb + struct.pack('<Iq', 11, v)
head = b[:4] + struct.pack('<IQQ', ver, n_t, n_kv + len(kvs)) + b[24:kv_end] + extra + b[kv_end:ti_end]
head += b'\0' * (-len(head) % align)
with open(dst, 'wb') as out:
    out.write(head); f.seek(data_start)
    while True:
        chunk = f.read(1 << 24)
        if not chunk: break
        out.write(chunk)
