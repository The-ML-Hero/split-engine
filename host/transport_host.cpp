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
long guest_session = 0;   // number of the guest's current connection (1, 2, ...); guarded by the queue mutex below

struct chunk {
    std::vector<uint8_t> data;
    long eof = 0;          // 0: data. Otherwise end of connection for session `eof` (-1: whichever is current)
};

struct byte_queue {
    std::mutex m;
    std::condition_variable cv;
    std::deque<chunk> chunks;
    size_t head = 0;   // read offset into chunks.front()

    void push(const uint8_t * p, size_t n) {
        if (n == 0) return;
        chunk c{std::vector<uint8_t>(p, p + n), 0};
        { std::lock_guard<std::mutex> l(m); chunks.push_back(std::move(c)); }
        cv.notify_all();
    }
    void push_eof(long session) {
        { std::lock_guard<std::mutex> l(m); chunks.push_back(chunk{{}, session}); }
        cv.notify_all();
    }
    // Drops everything queued and starts a new session.
    void reset(long session) { std::lock_guard<std::mutex> l(m); chunks.clear(); head = 0; guest_session = session; }
    // Blocks until at least one byte is available, then copies up to cap bytes.
    // Returns 0 at end of the current connection; end-of-connection marks from older sessions are dropped.
    size_t pull_some(uint8_t * dst, size_t cap) {
        std::unique_lock<std::mutex> l(m);
        for (;;) {
            cv.wait(l, [this] { return !chunks.empty(); });
            if (chunks.front().eof == 0) break;
            const long e = chunks.front().eof;
            chunks.pop_front(); head = 0;
            if (e == -1 || e == guest_session) return 0;
        }
        size_t got = 0;
        while (got < cap && !chunks.empty() && chunks.front().eof == 0) {
            auto & c = chunks.front().data;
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
    long session;
    { std::lock_guard<std::mutex> l(accept_m); session = ++n_connects; }
    to_guest.reset(session);
    accept_cv.notify_all();
}
void se_pipe_close() { to_server.push_eof(-1); }

struct socket_t::impl { bool listener = false; long session = 0; };
socket_t::socket_t(std::unique_ptr<impl> p) : pimpl(std::move(p)) {}
// When the server drops a session (for example after rejecting a request), the guest's next read sees end of
// connection instead of waiting forever.
socket_t::~socket_t() { if (pimpl && !pimpl->listener) to_guest.push_eof(pimpl->session); }

bool socket_t::send_data(const void * data, size_t size) { if (tr()) fprintf(stderr, "srv: send %zu\n", size); to_guest.push((const uint8_t *) data, size); return true; }
bool socket_t::recv_data(void * data, size_t size) { if (tr()) fprintf(stderr, "srv: recv %zu\n", size); return to_server.pull_exact((uint8_t *) data, size); }
bool socket_t::flush() { return true; }

socket_ptr socket_t::accept() {
    std::unique_lock<std::mutex> l(accept_m);
    accept_cv.wait(l, [] { return n_connects > n_accepts; });
    auto p = std::make_unique<impl>();
    p->session = ++n_accepts;   // connections are accepted in the order the guest makes them
    return socket_ptr(new socket_t(std::move(p)));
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
