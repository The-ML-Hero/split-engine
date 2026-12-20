// R8 test: a compromised guest tries to overwrite model weights that live on the host.
// Usage: attack_r8 MODEL set|graph
//   set   : write zeros into the output-norm weights with a plain tensor write
//   graph : submit a graph whose SCALE node (an allowed operation) writes 0 x weights back over the weights
// Afterwards the guest reads the weights back. With R8 the host refuses and ends the session; without it
// (SE_NO_R8 on the host) the weights are silently zeroed.
#include "llama.h"
#include "llama-model.h"
#include "ggml-backend.h"
#include "ggml-rpc.h"
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

extern "C" ggml_backend_reg_t se_cpu_stub_reg(void);

int main(int argc, char ** argv) {
    if (argc < 3) { fprintf(stderr, "usage: attack_r8 MODEL set|graph\n"); return 2; }
    const std::string mode = argv[2];
    llama_backend_init();
    ggml_backend_register(se_cpu_stub_reg());
    ggml_backend_reg_t host = ggml_backend_rpc_add_server("inproc:1");
    ggml_backend_register(host);
    std::vector<ggml_backend_dev_t> devs = {ggml_backend_reg_dev_get(host, 0), nullptr};
    llama_model_params mp = llama_model_default_params();
    mp.n_gpu_layers = 999; mp.devices = devs.data(); mp.load_mode = LLAMA_LOAD_MODE_NONE;
    llama_model_tensor_buft_override ov[] = {{".*", ggml_backend_dev_buffer_type(devs[0])}, {nullptr, nullptr}};
    mp.tensor_buft_overrides = ov;
    llama_model * model = llama_model_load_from_file(argv[1], mp);
    if (!model) { printf("RESULT: load failed\n"); return 1; }
    ggml_tensor * w = model->output_norm;
    const size_t nb = ggml_nbytes(w);
    std::vector<float> before(nb / 4), after(nb / 4), zeros(nb / 4, 0.0f);
    ggml_backend_tensor_get(w, before.data(), 0, nb);
    printf("ATTACK: %s on weight '%s' (%zu bytes), first value %.4f\n", mode.c_str(), w->name, nb, before[0]);
    fflush(stdout);
    if (mode == "set") {
        ggml_backend_tensor_set(w, zeros.data(), 0, nb);
    } else {
        ggml_init_params ip = {ggml_tensor_overhead() * 8 + ggml_graph_overhead(), nullptr, true};
        ggml_context * ctx = ggml_init(ip);
        // A computed (non-view) SCALE node whose output memory is set to the weight's own memory: the same in-place
        // shape the checker allows for activations, aimed at a weight buffer.
        ggml_tensor * out = ggml_scale(ctx, w, 0.0f);
        out->buffer = w->buffer;
        out->data = w->data;
        ggml_cgraph * gf = ggml_new_graph(ctx);
        ggml_build_forward_expand(gf, out);
        ggml_backend_t be = ggml_backend_dev_init(devs[0], nullptr);
        ggml_status st = ggml_backend_graph_compute(be, gf);
        printf("graph status %d\n", (int) st);
    }
    ggml_backend_tensor_get(w, after.data(), 0, nb);
    size_t zeroed = 0; for (size_t i = 0; i < after.size(); i++) zeroed += after[i] == 0.0f && before[i] != 0.0f;
    printf("RESULT: %zu of %zu weight values overwritten\n", zeroed, after.size());
    return 0;
}
