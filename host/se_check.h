#pragma once
#include <string>

struct ggml_cgraph;
struct ggml_backend_buffer;

// Returns true if the buffer belongs to the current session and has not been freed.
typedef bool (*se_buffer_live_fn)(struct ggml_backend_buffer * buffer, void * user_data);

// Checks a graph before it runs. On rejection returns false and, if `why` is set, a short reason.
bool se_check_graph(const ggml_cgraph * graph, se_buffer_live_fn live, void * live_ud, std::string * why);
