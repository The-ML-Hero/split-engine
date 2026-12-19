#!/usr/bin/env python3
"""Generate the host copy of ggml-rpc.cpp: upstream plus one command that fills a tensor from the model file.

The host opens the model file itself. The guest supplies only a file offset and a size, which are checked
against the file size, the tensor's byte size and the bounds of the tensor's buffer.
"""
import pathlib, sys
src = pathlib.Path(sys.argv[1]).read_text()
def sub(old, new, count):
    global src
    assert src.count(old) == count, (old, src.count(old))
    src = src.replace(old, new)
sub("    RPC_CMD_NONE,\n", "    RPC_CMD_SET_TENSOR_FILE,\n    RPC_CMD_NONE,\n", 1)
sub("    bool copy_tensor(const rpc_msg_copy_tensor_req & request, rpc_msg_copy_tensor_rsp & response);\n",
    "    bool copy_tensor(const rpc_msg_copy_tensor_req & request, rpc_msg_copy_tensor_rsp & response);\n    bool set_tensor_file(const std::vector<uint8_t> & input);\n", 1)
sub("bool rpc_server::copy_tensor(const rpc_msg_copy_tensor_req & request, rpc_msg_copy_tensor_rsp & response) {", """extern int se_model_fd;
extern uint64_t se_model_size;

bool rpc_server::set_tensor_file(const std::vector<uint8_t> & input) {
    sync_all_backends();
    struct req_t { rpc_tensor tensor; uint64_t file_offset; uint64_t size; };
    if (input.size() != sizeof(req_t) || se_model_fd < 0) {
        return false;
    }
    req_t req;
    memcpy(&req, input.data(), sizeof(req));
    struct ggml_init_params params {
        /*.mem_size   =*/ ggml_tensor_overhead(),
        /*.mem_buffer =*/ NULL,
        /*.no_alloc   =*/ true,
    };
    ggml_context_ptr ctx_ptr { ggml_init(params) };
    GGML_ASSERT(ctx_ptr != nullptr);
    ggml_tensor * tensor = deserialize_tensor(ctx_ptr.get(), &req.tensor);
    if (tensor == nullptr || tensor->buffer == nullptr) {
        return false;
    }
    const uint64_t size = req.size;
    // the request must cover exactly this tensor, lie inside the file, and land inside the tensor's buffer
    if (size != ggml_nbytes(tensor) || req.file_offset > se_model_size || size > se_model_size - req.file_offset) {
        return false;
    }
    const size_t p0 = (size_t) ggml_backend_buffer_get_base(tensor->buffer);
    const size_t p1 = p0 + ggml_backend_buffer_get_size(tensor->buffer);
    if (req.tensor.data < p0 || req.tensor.data >= p1 || size > (p1 - req.tensor.data)) {
        return false;
    }
    const size_t chunk_size = 16*1024*1024;
    if (set_tensor_buf.size() < std::min<size_t>(size, chunk_size)) {
        set_tensor_buf.resize(std::min<size_t>(size, chunk_size));
    }
    for (uint64_t done = 0; done < size; ) {
        const size_t n = std::min<uint64_t>(size - done, chunk_size);
        ssize_t r = pread(se_model_fd, set_tensor_buf.data(), n, (off_t) (req.file_offset + done));
        if (r != (ssize_t) n) {
            return false;
        }
        ggml_backend_tensor_set(tensor, set_tensor_buf.data(), done, n);
        done += n;
    }
    return true;
}

bool rpc_server::copy_tensor(const rpc_msg_copy_tensor_req & request, rpc_msg_copy_tensor_rsp & response) {""", 1)
sub("            case RPC_CMD_GRAPH_COMPUTE: {", """            case RPC_CMD_SET_TENSOR_FILE: {
                std::vector<uint8_t> input;
                if (!recv_msg(sock, input)) {
                    return;
                }
                uint8_t ok = server.set_tensor_file(input) ? 1 : 0;
                if (!send_msg(sock, &ok, sizeof(ok))) {
                    return;
                }
                break;
            }
            case RPC_CMD_GRAPH_COMPUTE: {""", 1)
# Measurement only: when SE_CENSUS is set, log every node of each new graph (operation, type, shape, source types,
# whether it is a view) so the allow-list can be built from real model graphs.
sub("""    const std::chrono::duration<double, std::milli> deserialize_ms = std::chrono::steady_clock::now() - t_deserialize;
""", """    const std::chrono::duration<double, std::milli> deserialize_ms = std::chrono::steady_clock::now() - t_deserialize;
    if (const char * census = getenv("SE_CENSUS")) {
        if (FILE * cf = fopen(census, "a")) {
            for (int i = 0; i < graph->n_nodes; i++) {
                const ggml_tensor * t = graph->nodes[i];
                if (!t) continue;
                fprintf(cf, "%s\\t%s\\t%lld,%lld,%lld,%lld\\t", ggml_op_name(t->op), ggml_type_name(t->type),
                        (long long) t->ne[0], (long long) t->ne[1], (long long) t->ne[2], (long long) t->ne[3]);
                for (int k = 0; k < GGML_MAX_SRC; k++) fprintf(cf, "%s%s", k ? "," : "", t->src[k] ? ggml_type_name(t->src[k]->type) : "-");
                fprintf(cf, "\\t%d\\t%s\\n", t->view_src != nullptr, t->op == GGML_OP_UNARY ? ggml_unary_op_name(ggml_get_unary_op(t)) : (t->op == GGML_OP_GLU ? ggml_glu_op_name(ggml_get_glu_op(t)) : "-"));
            }
            fclose(cf);
        }
    }
""", 1)
# M5: check every graph before it runs, including re-runs of cached graphs (indices and buffers change).
sub("    ggml_status status = ggml_backend_graph_compute_async(backends[device], graph);\n",
    """    if (!getenv("SE_NOCHECK")) {
        static long se_graph_no = 0;
        se_graph_no++;
        if (getenv("SE_CHECK_DEBUG")) fprintf(stderr, "[se_check] graph %ld (%s), %d nodes\\n", se_graph_no, __func__, graph->n_nodes);
        std::string why;
        const auto se_t0 = std::chrono::steady_clock::now();
        const bool se_ok = se_check_graph(graph, se_buffer_live, &buffers, &why);
        se_check_ns += (uint64_t) std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now() - se_t0).count();
        se_check_calls++;
        if (!se_ok) {
            LOG_ERROR("[se_check] graph rejected: %s\\n", why.c_str());
            se_rejections++;
            if (!getenv("SE_CHECK_WARN")) return false;   // diagnosis only: log and run anyway
        }
    }
    ggml_status status = ggml_backend_graph_compute_async(backends[device], graph);
""", 2)
sub("bool rpc_server::copy_tensor(const rpc_msg_copy_tensor_req & request, rpc_msg_copy_tensor_rsp & response) {",
    """static bool se_buffer_live(ggml_backend_buffer * buffer, void * ud) {
    return static_cast<std::unordered_set<ggml_backend_buffer_t> *>(ud)->count(buffer) > 0;
}
uint64_t se_rejections = 0, se_check_ns = 0, se_check_calls = 0;

bool rpc_server::copy_tensor(const rpc_msg_copy_tensor_req & request, rpc_msg_copy_tensor_rsp & response) {""", 1)
# Evaluation only: with SE_FUZZ=N, every graph the guest submits is first replayed N times with one field of one
# tensor description changed, so the checker and the kernels behind it are exercised on malformed graphs.
sub("bool rpc_server::graph_compute(const std::vector<uint8_t> & input) {\n", """static bool se_in_fuzz = false;
uint64_t se_fuzz_runs = 0, se_fuzz_upstream_reject = 0, se_fuzz_checker_reject = 0, se_fuzz_accepted = 0;

static std::string se_fuzz_mutate(std::vector<uint8_t> & in, std::mt19937_64 & rng) {
    const size_t hdr = 2*sizeof(uint32_t) + sizeof(uint64_t);
    uint32_t n_nodes; memcpy(&n_nodes, in.data() + 4 + 8, 4);
    const size_t toff = hdr + (size_t) n_nodes * 8 + 4;
    uint32_t n_tensors; memcpy(&n_tensors, in.data() + toff - 4, 4);
    if (n_tensors == 0) return "none";
    rpc_tensor * ts = (rpc_tensor *) (in.data() + toff);
    const uint32_t ti = rng() % n_tensors;
    rpc_tensor & t = ts[ti];
    const rpc_tensor before = t;
    const rpc_tensor & other = ts[rng() % n_tensors];
    const uint64_t pick64[] = {0, 1, 2, 7, 4096, 0xffffffffull, 0x7fffffffull, 0x80000000ull, ~0ull};
    auto val32 = [&](uint32_t v, uint32_t o) -> uint32_t {
        switch (rng() % 8) {
            case 0: return 0; case 1: return 1; case 2: return v + 1; case 3: return v - 1; case 4: return v * 2;
            case 5: return (uint32_t) pick64[rng() % 9]; case 6: return o; default: return v + (uint32_t) (rng() % 64) - 32;
        }
    };
    auto val64 = [&](uint64_t v, uint64_t o) -> uint64_t {
        switch (rng() % 6) {
            case 0: return 0; case 1: return o; case 2: return v + (rng() % 2 ? 8 : 4096); case 3: return v - (rng() % 2 ? 8 : 4096);
            case 4: return pick64[rng() % 9]; default: return v ^ (1ull << (rng() % 40));
        }
    };
    switch (rng() % 12) {
        case 0:  t.type = val32(t.type, other.type); break;
        case 1:  { int d = rng() % 4; t.ne[d] = val32(t.ne[d], other.ne[d]); break; }
        case 2:  { int d = rng() % 4; t.nb[d] = val32(t.nb[d], other.nb[d]); break; }
        case 3:  t.op = val32(t.op, other.op); break;
        case 4:  { int k = rng() % 16; t.op_params[k] = (int32_t) val32((uint32_t) t.op_params[k], (uint32_t) other.op_params[k]); break; }
        case 5:  t.flags = (int32_t) val32((uint32_t) t.flags, (uint32_t) other.flags); break;
        case 6:  { int k = rng() % GGML_MAX_SRC; t.src[k] = val64(t.src[k], other.id); break; }
        case 7:  t.view_src = val64(t.view_src, other.id); break;
        case 8:  t.view_offs = val64(t.view_offs, other.view_offs); break;
        case 9:  t.data = val64(t.data, other.data); break;
        case 10: t.buffer = val64(t.buffer, other.buffer); break;
        default: { int d = rng() % 4; t.ne[d] = val32(t.ne[d], other.ne[d]); t.nb[(d + 1) % 4] = val32(t.nb[(d + 1) % 4], other.nb[(d + 1) % 4]); break; }
    }
    if (memcmp(&before, &t, sizeof(t)) == 0) return "no change";
    std::string field;
    if (before.type != t.type) field = "type";
    else if (memcmp(before.ne, t.ne, sizeof(t.ne))) field = memcmp(before.nb, t.nb, sizeof(t.nb)) ? "shape+strides" : "shape";
    else if (memcmp(before.nb, t.nb, sizeof(t.nb))) field = "strides";
    else if (before.op != t.op) field = "op";
    else if (memcmp(before.op_params, t.op_params, sizeof(t.op_params))) field = "op_params";
    else if (before.flags != t.flags) field = "flags";
    else if (memcmp(before.src, t.src, sizeof(t.src))) field = "src";
    else if (before.view_src != t.view_src) field = "view_src";
    else if (before.view_offs != t.view_offs) field = "view_offs";
    else if (before.data != t.data) field = "data";
    else if (before.buffer != t.buffer) field = "buffer";
    else field = "other";
    return field + " | tensor " + std::to_string(ti) + " '" + std::string(t.name, strnlen(t.name, sizeof(t.name))) + "' op " +
           ggml_op_name((ggml_op) (before.op < GGML_OP_COUNT ? before.op : 0));
}

bool rpc_server::graph_compute(const std::vector<uint8_t> & input) {
    if (getenv("SE_FUZZ") && !se_in_fuzz && input.size() > 16) {
        static std::mt19937_64 rng(getenv("SE_FUZZ_SEED") ? strtoull(getenv("SE_FUZZ_SEED"), nullptr, 10) : 1);
        const long n = atol(getenv("SE_FUZZ"));
        se_in_fuzz = true;
        for (long k = 0; k < n; k++) {
            std::vector<uint8_t> m = input;
            const std::string what = se_fuzz_mutate(m, rng);
            memset(m.data() + 4, 0, 8);   // uid 0: never cached
            if (getenv("SE_FUZZ_FORK")) {
                // each malformed graph runs in a child process, so a crash shows up as that child's outcome only
                fflush(stderr);
                pid_t pid = fork();
                if (pid == 0) {
                    const uint64_t r0 = se_rejections;
                    const bool ok = graph_compute(m);
                    sync_all_backends();
                    _exit(ok ? 0 : (se_rejections > r0 ? 3 : 2));
                }
                int st = 0;
                waitpid(pid, &st, 0);
                const char * outcome = WIFEXITED(st) ? (WEXITSTATUS(st) == 0 ? "ran" : WEXITSTATUS(st) == 2 ? "upstream-refused" :
                                       WEXITSTATUS(st) == 3 ? "checker-refused" : WEXITSTATUS(st) == 99 ? "memory-error" : "other-exit")
                                     : (WTERMSIG(st) == SIGABRT ? "abort" : WTERMSIG(st) == SIGSEGV ? "segfault" : "other-signal");
                fprintf(stderr, "[fuzz-outcome] %s | %s\\n", outcome, what.c_str());
                se_fuzz_runs++;
                continue;
            }
            const uint64_t rej0 = se_rejections;
            const bool ok = graph_compute(m);
            sync_all_backends();
            se_fuzz_runs++;
            if (ok) { se_fuzz_accepted++; if (getenv("SE_FUZZ_LOG")) fprintf(stderr, "[fuzz] accepted: %s\\n", what.c_str()); } else if (se_rejections > rej0) se_fuzz_checker_reject++; else se_fuzz_upstream_reject++;
        }
        se_in_fuzz = false;
    }
""", 1)
sub("#include <unistd.h>\\n#include \\\"se_check.h\\\"\\n", "#include <unistd.h>\\n#include <random>\\n#include \\\"se_check.h\\\"\\n", 0)
pathlib.Path(sys.argv[2]).write_text("// GENERATED by patches/make_host_rpc.py from upstream ggml-rpc.cpp. Do not edit.\n#include <unistd.h>\n#include <random>\n#include <sys/wait.h>\n#include <csignal>\n#include \"se_check.h\"\n" + src)
