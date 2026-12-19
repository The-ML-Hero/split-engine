// Guest side of the in-process pipe to the host tensor executor.
// Implements upstream's socket_t interface on top of two imported host functions.
#include "transport.h"
#include <cstring>
#include <vector>

extern "C" {
__attribute__((import_module("se"), import_name("send"))) void se_send(const void * data, uint32_t size);
__attribute__((import_module("se"), import_name("recv"))) uint32_t se_recv(void * data, uint32_t cap);
__attribute__((import_module("se"), import_name("connect"))) void se_connect(void);
__attribute__((import_module("se"), import_name("close"))) void se_close(void);
}

struct socket_t::impl {
    std::vector<uint8_t> out;
};

socket_t::socket_t(std::unique_ptr<impl> p) : pimpl(std::move(p)) {}
socket_t::~socket_t() { if (pimpl) { flush(); se_close(); } }

static constexpr size_t DIRECT_THRESHOLD = 64 * 1024;

bool socket_t::flush() {
    if (!pimpl->out.empty()) {
        se_send(pimpl->out.data(), (uint32_t) pimpl->out.size());
        pimpl->out.clear();
    }
    return true;
}

bool socket_t::send_data(const void * data, size_t size) {
    if (size >= DIRECT_THRESHOLD) {
        flush();
        se_send(data, (uint32_t) size);   // large payloads go straight from the caller's buffer
    } else {
        const uint8_t * p = (const uint8_t *) data;
        pimpl->out.insert(pimpl->out.end(), p, p + size);
    }
    return true;
}

bool socket_t::recv_data(void * data, size_t size) {
    flush();
    size_t got = 0;
    while (got < size) {
        uint32_t n = se_recv((uint8_t *) data + got, (uint32_t) (size - got));
        if (n == 0) {
            return false;
        }
        got += n;
    }
    return true;
}

socket_ptr socket_t::accept() { return nullptr; }
void socket_t::get_caps(uint8_t * local_caps) { memset(local_caps, 0, RPC_CONN_CAPS_SIZE); }
void socket_t::update_caps(const uint8_t *) {}
const char * socket_t::transport_name() const { return "inproc"; }
socket_ptr socket_t::create_server(const char *, int) { return nullptr; }
socket_ptr socket_t::connect(const char *, int) {
    se_connect();
    return socket_ptr(new socket_t(std::make_unique<impl>()));
}

bool rpc_transport_init() { return true; }
void rpc_transport_shutdown() {}
