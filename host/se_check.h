#pragma once
#include <string>

struct ggml_cgraph;
struct ggml_backend_buffer;

// Returns true if the buffer belongs to the current session and has not been freed.
typedef bool (*se_buffer_live_fn)(struct ggml_backend_buffer * buffer, void * user_data);

// R8: true if the buffer holds model weights (defined by the host RPC server).
bool se_is_weight_buffer(const struct ggml_backend_buffer * buffer);

// Host-side copies of small tensors the guest uploaded (defined by the host RPC server). Used to check row indices in
// device memory without reading them back. A copy is dropped whenever anything else may have written that memory.
const unsigned char * se_shadow_find(const struct ggml_backend_buffer * buffer, unsigned long long addr, unsigned long long size);
void se_shadow_invalidate(const struct ggml_backend_buffer * buffer, unsigned long long lo, unsigned long long hi);

// Checks a graph before it runs. On rejection returns false and, if `why` is set, a short reason.
bool se_check_graph(const ggml_cgraph * graph, se_buffer_live_fn live, void * live_ud, std::string * why);

// Re-run of a cached graph (graph_recompute). The host-side graph cannot change between runs, so if it passed a full
// check and no buffer has been allocated, freed or marked as weights since (se_check_epoch), only the row-index values
// are re-checked. Otherwise a full check runs.
bool se_check_graph_rerun(const ggml_cgraph * graph, se_buffer_live_fn live, void * live_ud, std::string * why);
extern unsigned long long se_check_epoch;
