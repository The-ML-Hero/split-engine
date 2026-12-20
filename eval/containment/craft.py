#!/usr/bin/env python3
"""Write a minimal GGUF v3 file holding the three metadata values the planted loader reads.
Usage: craft.py OUT.gguf N IDX VAL"""
import struct, sys
out, n, idx, val = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4], 0)
kv = [('planted.n', n), ('planted.idx', idx), ('planted.val', val - (1 << 64) if val >= 1 << 63 else val)]
b = b'GGUF' + struct.pack('<IQQ', 3, 0, len(kv))
for k, v in kv:
    kb = k.encode(); b += struct.pack('<Q', len(kb)) + kb + struct.pack('<Iq', 11, v)   # 11 = GGUF_TYPE_INT64
b += b'\0' * (-len(b) % 32)
open(out, 'wb').write(b)
