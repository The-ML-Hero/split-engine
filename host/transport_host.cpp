// Host side of the in-process pipe. The upstream RPC server loop runs on its own thread and
// reads requests from, and writes responses to, two byte queues. The guest's imported
// functions push and pull on those queues.
#include "transport.h"
#include <condition_variable>
#include <cstring>
#include <deque>
#include <mutex>
#include <vector>
#include <cstdio>
#include <cstdlib>
static bool tr() { static bool t = getenv("SE_TRACE") != nullptr; return t; }

namespace {
struct byte_queue {
    std::mutex m;
    std::condition_variable cv;
    std::deque<std::vector<uint8_t>> chunks;
    size_t head = 0;   // read offset into chunks.front()

    void push(const uint8_t * p, size_t n) {
        if (n == 0) return;
        std::vector<uint8_t> c(p, p + n);
        { std::lock_guard<std::mutex> l(m); chunks.push_back(std::move(c)); }
        cv.notify_all();
    }
    // An empty chunk marks end of connection.
    void push_eof() {
        { std::lock_guard<std::mutex> l(m); chunks.emplace_back(); }
        cv.notify_all();
    }
    void clear() { std::lock_guard<std::mutex> l(m); chunks.clear(); head = 0; }
    // Blocks until at least one byte is available, then copies up to cap bytes.
    // Returns 0 at end of connection.
    size_t pull_some(uint8_t * dst, size_t cap) {
        std::unique_lock<std::mutex> l(m);
        cv.wait(l, [this] { return !chunks.empty(); });
        if (chunks.front().empty()) { chunks.pop_front(); head = 0; return 0; }
        size_t got = 0;
        while (got < cap && !chunks.empty() && !chunks.front().empty()) {
            auto & c = chunks.front();
            size_t n = std::min(cap - got, c.size() - head);
            memcpy(dst + got, c.data() + head, n);
            got += n; head += n;
            if (head == c.size()) { chunks.pop_front(); head = 0; }
        }
        return got;
    }
    bool pull_exact(uint8_t * dst, size_t n) {
        size_t got = 0;
        while (got < n) {
            size_t k = pull_some(dst + got, n - got);
            if (k == 0) return false;
            got += k;
        }
        return true;
    }
};
byte_queue to_server, to_guest;
std::mutex accept_m;
std::condition_variable accept_cv;
int n_connects = 0, n_accepts = 0;
}

// Called from the Wasmtime thread.
void se_pipe_push(const uint8_t * p, size_t n) { to_server.push(p, n); }
size_t se_pipe_pull(uint8_t * p, size_t cap) { return to_guest.pull_some(p, cap); }
void se_pipe_connect() {
    to_guest.clear();
    { std::lock_guard<std::mutex> l(accept_m); n_connects++; }
    accept_cv.notify_all();
}
void se_pipe_close() { to_server.push_eof(); }

struct socket_t::impl { bool listener = false; };
socket_t::socket_t(std::unique_ptr<impl> p) : pimpl(std::move(p)) {}
socket_t::~socket_t() = default;

bool socket_t::send_data(const void * data, size_t size) { if (tr()) fprintf(stderr, "srv: send %zu\n", size); to_guest.push((const uint8_t *) data, size); return true; }
bool socket_t::recv_data(void * data, size_t size) { if (tr()) fprintf(stderr, "srv: recv %zu\n", size); return to_server.pull_exact((uint8_t *) data, size); }
bool socket_t::flush() { return true; }

socket_ptr socket_t::accept() {
    std::unique_lock<std::mutex> l(accept_m);
    accept_cv.wait(l, [] { return n_connects > n_accepts; });
    n_accepts++;
    return socket_ptr(new socket_t(std::make_unique<impl>()));
}
void socket_t::get_caps(uint8_t * local_caps) { memset(local_caps, 0, RPC_CONN_CAPS_SIZE); }
void socket_t::update_caps(const uint8_t *) {}
const char * socket_t::transport_name() const { return "inproc"; }
socket_ptr socket_t::create_server(const char *, int) {
    auto p = std::make_unique<impl>(); p->listener = true;
    return socket_ptr(new socket_t(std::move(p)));
}
socket_ptr socket_t::connect(const char *, int) { return nullptr; }
bool rpc_transport_init() { return true; }
void rpc_transport_shutdown() {}
