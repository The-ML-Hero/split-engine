// A CPU-type ggml device with no kernels. ggml requires a CPU backend to exist as the
// scheduler's last resort; in the guest it must never be asked to compute anything.
#include "ggml.h"
#include "ggml-backend.h"
#include "ggml-backend-impl.h"
#include "ggml-impl.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>

static const char * stub_name(ggml_backend_t) { return "CPU-stub"; }
static void stub_free(ggml_backend_t backend) { delete backend; }
static enum ggml_status stub_graph_compute(ggml_backend_t, struct ggml_cgraph * cgraph) {
    if (cgraph->n_nodes > 0) {
        fprintf(stderr, "guest: CPU stub asked to compute %d nodes (first op: %s)\n", cgraph->n_nodes, ggml_op_name(cgraph->nodes[0]->op));
        abort();
    }
    return GGML_STATUS_SUCCESS;
}

static const char * dev_name(ggml_backend_dev_t) { return "CPU"; }
static const char * dev_desc(ggml_backend_dev_t) { return "no kernels in guest"; }
static void dev_memory(ggml_backend_dev_t, size_t * free, size_t * total) { *free = 0; *total = 0; }
static enum ggml_backend_dev_type dev_type(ggml_backend_dev_t) { return GGML_BACKEND_DEVICE_TYPE_CPU; }
static void dev_props(ggml_backend_dev_t dev, struct ggml_backend_dev_props * props) {
    memset(props, 0, sizeof(*props));
    props->name = dev_name(dev);
    props->description = dev_desc(dev);
    props->type = dev_type(dev);
    props->caps.buffer_from_host_ptr = true;
}
static ggml_guid_t stub_guid() { static ggml_guid guid = {0x5e, 0x11, 0x7e, 0x57, 0x0b}; return &guid; }
static ggml_backend_t dev_init(ggml_backend_dev_t dev, const char *) {
    ggml_backend_t b = new ggml_backend{};
    b->guid = stub_guid();
    b->iface.get_name = stub_name;
    b->iface.free = stub_free;
    b->iface.graph_compute = stub_graph_compute;
    b->device = dev;
    return b;
}
static ggml_backend_buffer_type_t dev_buft(ggml_backend_dev_t) { return ggml_backend_cpu_buffer_type(); }
static ggml_backend_buffer_t dev_from_ptr(ggml_backend_dev_t, void * ptr, size_t size, size_t) { return ggml_backend_cpu_buffer_from_ptr(ptr, size); }
static bool dev_supports_op(ggml_backend_dev_t, const struct ggml_tensor *) { return false; }
static bool dev_supports_buft(ggml_backend_dev_t, ggml_backend_buffer_type_t buft) { return ggml_backend_buft_is_host(buft); }
static bool dev_offload_op(ggml_backend_dev_t, const struct ggml_tensor *) { return false; }

static const char * reg_name(ggml_backend_reg_t) { return "CPU"; }
static size_t reg_count(ggml_backend_reg_t) { return 1; }
static ggml_backend_dev_t reg_dev(ggml_backend_reg_t reg, size_t) {
    static ggml_backend_device dev{};
    dev.iface.get_name = dev_name;
    dev.iface.get_description = dev_desc;
    dev.iface.get_memory = dev_memory;
    dev.iface.get_type = dev_type;
    dev.iface.get_props = dev_props;
    dev.iface.init_backend = dev_init;
    dev.iface.get_buffer_type = dev_buft;
    dev.iface.buffer_from_host_ptr = dev_from_ptr;
    dev.iface.supports_op = dev_supports_op;
    dev.iface.supports_buft = dev_supports_buft;
    dev.iface.offload_op = dev_offload_op;
    dev.reg = reg;
    return &dev;
}
static void * reg_proc(ggml_backend_reg_t, const char *) { return nullptr; }

extern "C" ggml_backend_reg_t se_cpu_stub_reg(void) {
    static ggml_backend_reg reg{};
    reg.api_version = GGML_BACKEND_API_VERSION;
    reg.iface.get_name = reg_name;
    reg.iface.get_device_count = reg_count;
    reg.iface.get_device = reg_dev;
    reg.iface.get_proc_address = reg_proc;
    return &reg;
}
