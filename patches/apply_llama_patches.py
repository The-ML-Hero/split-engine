#!/usr/bin/env python3
"""Small source patches to upstream llama.cpp needed for the Wasm guest build. Idempotent."""
import pathlib, sys
root = pathlib.Path(sys.argv[1])

# 1. Wasmtime's WASI rejects very large single reads; read tensor data in chunks under WASI.
p = root / "src/llama-mmap.cpp"; s = p.read_text()
old = "            std::size_t ret = std::fread(ptr, to_read, 1, fp);\n"
new = """#ifdef __wasi__
            std::size_t ret = 1;
            for (size_t done = 0; done < to_read; ) {   // SE-PATCH: chunked read
                const size_t n = std::min<size_t>(to_read - done, 8u * 1024u * 1024u);
                if (std::fread(reinterpret_cast<char *>(ptr) + done, n, 1, fp) != 1) { ret = 0; break; }
                done += n;
            }
#else
            std::size_t ret = std::fread(ptr, to_read, 1, fp);
#endif
"""
if "SE-PATCH: chunked read" not in s:
    assert s.count(old) == 1
    p.write_text(s.replace(old, new))
    print("patched", p)

# 2. Let the host fill tensors straight from the model file (guest build only).
p = root / "src/llama-model-loader.cpp"; s = p.read_text()
if "SE-PATCH: host-side read" not in s:
    inc = '#include "llama-model-loader.h"\n'
    assert s.count(inc) == 1
    s = s.replace(inc, inc + """
// SE-PATCH: host-side read
#ifdef __wasi__
extern "C" bool se_set_tensor_from_file(struct ggml_tensor * tensor, uint64_t file_offset, uint64_t size);
#else
static bool se_set_tensor_from_file(struct ggml_tensor *, uint64_t, uint64_t) { return false; }
#endif
""")
    old = """                } else {
                    // with direct IO read the aligned range around the tensor and use the data inside it, so no bounce buffer is needed
"""
    new = """                } else if (weight->idx == 0 && !check_tensors && se_set_tensor_from_file(cur, weight->offs, n_size)) {
                    // SE-PATCH: the host read this tensor straight from the model file
                } else {
                    // with direct IO read the aligned range around the tensor and use the data inside it, so no bounce buffer is needed
"""
    assert s.count(old) == 1
    p.write_text(s.replace(old, new))
    print("patched", p)
