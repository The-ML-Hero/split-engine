// Trusted side: embeds Wasmtime, runs the sandboxed engine logic, and executes its tensor
// requests on a native ggml backend. Prototype stage: requests are handled by upstream's
// RPC server code, which is NOT yet hardened against a malicious guest (milestone M5).
#include <wasmtime.hh>
#include "ggml-backend.h"
#include "ggml-rpc.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <thread>
#include <vector>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

void se_pipe_push(const uint8_t * p, size_t n);
size_t se_pipe_pull(uint8_t * p, size_t cap);
void se_pipe_connect();
void se_pipe_close();
void se_print_cmd_times();

using namespace wasmtime;

static double se_wait_s = 0;
static uintptr_t se_guest_base = 0;   // start of the guest's linear memory, for SE_GUEST_PSS
static uint64_t n_send = 0, n_recv = 0, bytes_send = 0, bytes_recv = 0, guest_mem_max = 0;

// The model file as opened by the host. The guest can only name byte ranges inside it.
int se_model_fd = -1;
extern uint64_t se_rejections, se_check_ns, se_check_calls;
extern uint64_t se_fuzz_runs, se_fuzz_upstream_reject, se_fuzz_checker_reject, se_fuzz_accepted;
uint64_t se_model_size = 0;

// Containment test (eval/containment): a value in host memory that a sandboxed loader bug would like to overwrite.
volatile uint64_t se_host_canary = 0x5AFE5AFE5AFE5AFEull;
static void se_report_canary() {
    if (getenv("SE_CANARY")) fprintf(stderr, "HOST SECRET: 0x%016llx (%s)\n", (unsigned long long) se_host_canary,
                                     se_host_canary == 0x5AFE5AFE5AFE5AFEull ? "intact" : "CORRUPTED");
}

int main(int argc, char ** argv) {
    if (getenv("SE_CANARY")) { fprintf(stderr, "HOST SECRET at 0x%llx\n", (unsigned long long) (uintptr_t) &se_host_canary); }
    if (argc < 4) { fprintf(stderr, "usage: host GUEST.wasm MODEL_DIR GUEST_ARGS...\n"); return 2; }
    const char * wasm_path = argv[1];
    const char * model_dir = argv[2];
    size_t n_threads = getenv("SE_THREADS") ? atoi(getenv("SE_THREADS")) : 8;

    {   // open the model named by the guest's first argument, which must be a plain file name under /models
        std::string gp = argv[3];
        const std::string prefix = "/models/";
        if (gp.compare(0, prefix.size(), prefix) == 0 && gp.find('/', prefix.size()) == std::string::npos && !getenv("SE_NO_HOSTREAD")) {
            std::string hp = std::string(model_dir) + "/" + gp.substr(prefix.size());
            se_model_fd = open(hp.c_str(), O_RDONLY);
            struct stat st;
            if (se_model_fd >= 0 && fstat(se_model_fd, &st) == 0) se_model_size = (uint64_t) st.st_size;
        }
    }
    ggml_backend_load_all();
    ggml_backend_dev_t dev = ggml_backend_dev_by_type(GGML_BACKEND_DEVICE_TYPE_CPU);
    if (getenv("SE_DEVICE")) dev = ggml_backend_dev_by_name(getenv("SE_DEVICE"));
    if (!dev) { fprintf(stderr, "host: no compute device\n"); return 1; }
    fprintf(stderr, "host: compute device %s, %zu threads\n", ggml_backend_dev_name(dev), n_threads);
    std::thread([=]() mutable { ggml_backend_rpc_start_server("inproc:1", nullptr, n_threads, 1, &dev); }).detach();

    Config config;
    config.wasm_exceptions(true);
    Engine engine(std::move(config));
    Store store(engine);

    WasiConfig wasi;
    wasi.inherit_stdout(); wasi.inherit_stderr();
    std::vector<std::string> args = {"guest"};
    for (int i = 3; i < argc; i++) args.push_back(argv[i]);
    wasi.argv(args);
    if (!wasi.preopen_dir(model_dir, "/models", false)) { fprintf(stderr, "host: cannot preopen %s\n", model_dir); return 1; }
    store.context().set_wasi(std::move(wasi)).unwrap();

    Linker linker(engine);
    linker.define_wasi().unwrap();
    linker.func_wrap("se", "send", [](Caller caller, uint32_t ptr, uint32_t len) {
        auto mem = std::get<Memory>(*caller.get_export("memory")).data(caller.context());
        if ((uint64_t) ptr + len > mem.size()) { fprintf(stderr, "host: guest send out of bounds\n"); abort(); }
        if (getenv("SE_TRACE")) fprintf(stderr, "host: send %u\n", len);
        if (mem.size() > guest_mem_max) guest_mem_max = mem.size();
        se_guest_base = (uintptr_t) mem.data();
        se_pipe_push(mem.data() + ptr, len);
        n_send++; bytes_send += len;
    }).unwrap();
    linker.func_wrap("se", "recv", [](Caller caller, uint32_t ptr, uint32_t cap) -> uint32_t {
        auto mem = std::get<Memory>(*caller.get_export("memory")).data(caller.context());
        if ((uint64_t) ptr + cap > mem.size()) { fprintf(stderr, "host: guest recv out of bounds\n"); abort(); }
        if (getenv("SE_TRACE")) fprintf(stderr, "host: recv wait cap=%u\n", cap);
        const auto se_w0 = std::chrono::steady_clock::now();
        size_t n = se_pipe_pull(mem.data() + ptr, cap);
        se_wait_s += std::chrono::duration<double>(std::chrono::steady_clock::now() - se_w0).count();
        n_recv++; bytes_recv += n;
        if (getenv("SE_ADDR_AUDIT")) {
            // R1 audit: count 8-byte values (at any offset) in what the guest receives that point into a host mapping.
            static uint64_t hits = 0, scanned = 0;
            std::vector<std::pair<uint64_t, uint64_t>> maps;
            if (FILE * mf = fopen("/proc/self/maps", "r")) {
                unsigned long long a, b; char line[512];
                while (fgets(line, sizeof line, mf)) if (sscanf(line, "%llx-%llx", &a, &b) == 2) maps.emplace_back(a, b);
                fclose(mf);
            }
            for (size_t i = 0; i + 8 <= n; i++) {
                uint64_t v; memcpy(&v, mem.data() + ptr + i, 8); scanned++;
                if (v < 0x10000) continue;
                for (auto & m : maps) if (v >= m.first && v < m.second) { hits++; break; }
            }
            fprintf(stderr, "[addr-audit] %llu host pointers in %llu scanned positions\n", (unsigned long long) hits, (unsigned long long) scanned);
        }
        return (uint32_t) n;
    }).unwrap();

    linker.func_wrap("se", "connect", []() { se_pipe_connect(); }).unwrap();
    linker.func_wrap("se", "close", []() { se_pipe_close(); }).unwrap();

    std::ifstream f(wasm_path, std::ios::binary);
    std::vector<uint8_t> bytes((std::istreambuf_iterator<char>(f)), std::istreambuf_iterator<char>());
    auto t0 = std::chrono::steady_clock::now();
    auto module = Module::compile(engine, bytes).unwrap();
    double t_compile = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    if (const char * bn = getenv("SE_BENCH_INSTANTIATE")) {
        // Measure fresh instantiation of the already-compiled module (fresh Store each time), the per-tenant cost.
        long N = atol(bn); double acc = 0;
        for (long i = 0; i < N; i++) {
            Store s2(engine);
            WasiConfig w2; w2.inherit_stderr(); w2.argv({"g"}); w2.preopen_dir(model_dir, "/models", false);
            s2.context().set_wasi(std::move(w2)).unwrap();
            auto b = std::chrono::steady_clock::now();
            Instance inst = linker.instantiate(s2, module).unwrap();
            acc += std::chrono::duration<double>(std::chrono::steady_clock::now() - b).count();
            (void) inst;
        }
        fprintf(stderr, "host: wasm compile %.3fs, instantiate %.3f ms/instance (%ld samples)\n", t_compile, acc / N * 1e3, N);
        _Exit(0);
    }
    if (const char * bn = getenv("SE_BENCH_HOLD")) {
        // Hold N instances live in one process and report resident memory, to measure per-instance density.
        long N = atol(bn);
        auto rss = [] { FILE * f = fopen("/proc/self/status", "r"); char l[256]; long kb = 0;
            while (f && fgets(l, sizeof l, f)) if (sscanf(l, "VmRSS: %ld kB", &kb) == 1) break; if (f) fclose(f); return kb; };
        long base = rss();
        std::vector<Store> stores; std::vector<Instance> insts; stores.reserve(N);
        for (long i = 0; i < N; i++) {
            stores.emplace_back(engine);
            WasiConfig w2; w2.argv({"g"}); w2.preopen_dir(model_dir, "/models", false);
            stores.back().context().set_wasi(std::move(w2)).unwrap();
            insts.push_back(linker.instantiate(stores.back(), module).unwrap());
        }
        long held = rss();
        fprintf(stderr, "host: held %ld instances, RSS %ld->%ld kB, %.2f MB/instance\n", N, base, held, (held - base) / 1024.0 / N);
        _Exit(0);
    }
    linker.module(store, "", module).unwrap();
    auto start = linker.get_default(store, "").unwrap();
    auto result = start.call(store, {});
    fprintf(stderr, "host: wasm compile %.2fs, sends %llu (%.1f MB), recvs %llu (%.1f MB), guest memory high-water %.1f MB\n", t_compile,
            (unsigned long long) n_send, bytes_send / 1e6, (unsigned long long) n_recv, bytes_recv / 1e6, guest_mem_max / 1e6);
    se_print_cmd_times();
    if (getenv("SE_GUEST_PSS") && se_guest_base) {
        // Same metric as a process's PSS, for the guest alone: the smaps entry holding the guest's linear memory.
        if (FILE * sf = fopen("/proc/self/smaps", "r")) {
            // Wasmtime may back one linear memory with several mappings: sum every one inside [base, base + size).
            const unsigned long long lo = se_guest_base, hi = se_guest_base + guest_mem_max;
            char line[512]; bool in = false; long rss = 0, pss = 0, v;
            while (fgets(line, sizeof line, sf)) {
                unsigned long long a, b; char c;
                if (sscanf(line, "%llx-%llx %c", &a, &b, &c) == 3) { in = a < hi && b > lo; continue; }
                if (in && sscanf(line, "Rss: %ld kB", &v) == 1) rss += v;
                if (in && sscanf(line, "Pss: %ld kB", &v) == 1) pss += v;
            }
            fclose(sf);
            fprintf(stderr, "host: guest linear memory RSS %.1f MB, PSS %.1f MB (reserved %.1f MB)\n", rss / 1024.0, pss / 1024.0, guest_mem_max / 1e6);
        }
    }
    fprintf(stderr, "host: guest waited on host %.3f s in total\n", se_wait_s);
    fprintf(stderr, "host: checker %llu graphs, %.1f us per graph, %llu rejected\n", (unsigned long long) se_check_calls,
            se_check_calls ? se_check_ns / 1e3 / se_check_calls : 0.0, (unsigned long long) se_rejections);
    if (se_fuzz_runs) fprintf(stderr, "host: fuzz %llu malformed graphs: %llu refused by upstream parsing, %llu refused by checker, %llu accepted and run\n",
            (unsigned long long) se_fuzz_runs, (unsigned long long) se_fuzz_upstream_reject, (unsigned long long) se_fuzz_checker_reject, (unsigned long long) se_fuzz_accepted);
    if (!result) {
        auto err = result.err();
        int32_t status = 0;
        if (auto * e = std::get_if<Error>(&err.data)) {
            if (auto code = e->i32_exit()) (se_report_canary(), _Exit)(*code);
        }
        fprintf(stderr, "host: guest failed: %s\n", err.message().c_str());
        (void) status;
        (se_report_canary(), _Exit)(1);
    }
    (se_report_canary(), _Exit)(0);
}
