// Sandboxed side: model loading, tokenizer, sampling and graph construction.
// All tensor compute is forwarded to the host.
#include "llama.h"
#include "ggml-backend.h"
#include "ggml-backend-impl.h"
#include "ggml-rpc.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

extern "C" ggml_backend_reg_t se_cpu_stub_reg(void);

static double now_s() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

#ifdef SE_NATIVE
// Containment test only (eval/containment): host state a parser bug would like to overwrite. In the native engine the
// parser runs in the same process, so this is reachable; in the split it lives in host/main.cpp instead.
volatile uint64_t se_host_canary = 0x5AFE5AFE5AFE5AFEull;
static void se_report_canary() {
    fprintf(stderr, "HOST SECRET: 0x%016llx (%s)\n", (unsigned long long) se_host_canary,
            se_host_canary == 0x5AFE5AFE5AFE5AFEull ? "intact" : "CORRUPTED");
}
#endif

int main(int argc, char ** argv) {
#ifdef SE_NATIVE
    if (getenv("SE_CANARY")) { fprintf(stderr, "HOST SECRET at 0x%llx\n", (unsigned long long) (uintptr_t) &se_host_canary); }
#endif
    if (argc < 2) { fprintf(stderr, "usage: guest MODEL [PROMPT] [N_PREDICT] [N_PROMPT_REPEAT]\n"); return 2; }
    const char * model_path = argv[1];
    std::string prompt = argc > 2 ? argv[2] : "The capital of France is";
    int n_predict = argc > 3 ? atoi(argv[3]) : 32;
    int repeat = argc > 4 ? atoi(argv[4]) : 1;
    std::string full; for (int i = 0; i < repeat; i++) full += prompt;

    fprintf(stderr, "guest: start\n");
    llama_backend_init();
    fprintf(stderr, "guest: backend init done\n");
    llama_model_params mp = llama_model_default_params();
    int n_threads = 1;
#ifdef SE_NATIVE
    n_threads = getenv("SE_THREADS") ? atoi(getenv("SE_THREADS")) : 8;
    mp.n_gpu_layers = getenv("SE_NGL") ? atoi(getenv("SE_NGL")) : 0;   // SE_NGL=999 offloads everything to a GPU build
    if (getenv("SE_NOEXTRA")) mp.use_extra_bufts = false;   // disable CPU weight repacking, for numeric comparison
#else
    ggml_backend_register(se_cpu_stub_reg());
    ggml_backend_reg_t host = ggml_backend_rpc_add_server(getenv("SE_ENDPOINT") ? getenv("SE_ENDPOINT") : "inproc:1");
    if (!host) { fprintf(stderr, "guest: cannot reach host executor\n"); return 1; }
    ggml_backend_register(host);
    fprintf(stderr, "guest: host executor connected, %zu device(s)\n", ggml_backend_reg_dev_count(host));
    std::vector<ggml_backend_dev_t> devs;
    for (size_t i = 0; i < ggml_backend_reg_dev_count(host); i++) devs.push_back(ggml_backend_reg_dev_get(host, i));
    devs.push_back(nullptr);

    mp.n_gpu_layers = 999;
    mp.devices = devs.data();
    mp.load_mode = LLAMA_LOAD_MODE_NONE;
    // llama.cpp keeps the input embedding table on the CPU device by default. The guest has no kernels,
    // so every weight must live on the host.
    llama_model_tensor_buft_override overrides[] = {{".*", ggml_backend_dev_buffer_type(devs[0])}, {nullptr, nullptr}};
    mp.tensor_buft_overrides = overrides;
#endif
    double t0 = now_s();
    llama_model * model = llama_model_load_from_file(model_path, mp);
    if (!model) { fprintf(stderr, "guest: model load failed\n"); return 1; }
    double t_load = now_s() - t0;
    const llama_vocab * vocab = llama_model_get_vocab(model);

    std::vector<llama_token> tokens(full.size() + 16);
    int n = llama_tokenize(vocab, full.c_str(), (int) full.size(), tokens.data(), (int) tokens.size(), true, true);
    if (n < 0) { fprintf(stderr, "guest: tokenize failed\n"); return 1; }
    tokens.resize(n);

    llama_context_params cp = llama_context_default_params();
    cp.n_ctx = 2048; cp.n_batch = 2048; cp.n_threads = n_threads; cp.n_threads_batch = n_threads;
    // Same attention implementation in both builds, so outputs can be compared token for token.
    cp.flash_attn_type = getenv("SE_FLASH") && atoi(getenv("SE_FLASH")) == 0 ? LLAMA_FLASH_ATTN_TYPE_DISABLED : LLAMA_FLASH_ATTN_TYPE_ENABLED;
    llama_context * ctx = llama_init_from_model(model, cp);
    if (!ctx) { fprintf(stderr, "guest: context init failed\n"); return 1; }
    llama_sampler * smpl = llama_sampler_chain_init(llama_sampler_chain_default_params());
    llama_sampler_chain_add(smpl, llama_sampler_init_greedy());

    if (argc > 6 && atoi(argv[6])) {
        // Untimed warm-up (argument 6): run the prompt and one token once, then clear the KV cache, so one-time costs
        // such as GPU shader compilation are not counted in the timed run.
        if (llama_decode(ctx, llama_batch_get_one(tokens.data(), (int) tokens.size())) != 0) return 1;
        llama_token w = llama_sampler_sample(smpl, ctx, -1);
        if (llama_decode(ctx, llama_batch_get_one(&w, 1)) != 0) return 1;
        llama_memory_clear(llama_get_memory(ctx), true);
        llama_sampler_reset(smpl);
    }
    t0 = now_s();
    if (llama_decode(ctx, llama_batch_get_one(tokens.data(), (int) tokens.size())) != 0) { fprintf(stderr, "guest: decode failed\n"); return 1; }
    llama_synchronize(ctx);
    double t_prompt = now_s() - t0;
    if (getenv("SE_DUMP") || (argc > 5 && atoi(argv[5]))) {   // numeric check: compare these values between builds
        const float * lg = llama_get_logits_ith(ctx, -1);
        int nv = llama_vocab_n_tokens(vocab);
        double sum = 0, asum = 0; int top[5] = {0, 0, 0, 0, 0};
        for (int i = 0; i < nv; i++) { sum += lg[i]; asum += lg[i] < 0 ? -lg[i] : lg[i]; }
        for (int k = 0; k < 5; k++) { int best = -1; for (int i = 0; i < nv; i++) { bool used = false; for (int j = 0; j < k; j++) used |= top[j] == i; if (!used && (best < 0 || lg[i] > lg[best])) best = i; } top[k] = best; }
        printf("LOGITS n=%d sum=%.6f abssum=%.6f top:", nv, sum, asum);
        for (int k = 0; k < 5; k++) printf(" %d=%.6f", top[k], lg[top[k]]);
        printf("\n");
    }

    std::string out;
    int n_gen = 0;
    t0 = now_s();
    for (; n_gen < n_predict; n_gen++) {
        llama_token id = llama_sampler_sample(smpl, ctx, -1);
        if (llama_vocab_is_eog(vocab, id)) break;
        char buf[256];
        int len = llama_token_to_piece(vocab, id, buf, sizeof(buf), 0, true);
        if (len > 0) out.append(buf, len);
        if (llama_decode(ctx, llama_batch_get_one(&id, 1)) != 0) { fprintf(stderr, "guest: decode failed\n"); return 1; }
    }
    llama_synchronize(ctx);
    double t_gen = now_s() - t0;

    printf("OUTPUT: %s\n", out.c_str());
    printf("RESULT load_s=%.3f prompt_tokens=%d prompt_tps=%.2f gen_tokens=%d gen_tps=%.2f\n",
           t_load, (int) tokens.size(), tokens.size() / t_prompt, n_gen, n_gen / t_gen);
    fflush(stdout);
#ifdef SE_NATIVE
    if (getenv("SE_CANARY")) se_report_canary();
#endif
    _Exit(0);   // skip teardown; the host owns all tensor memory
}
