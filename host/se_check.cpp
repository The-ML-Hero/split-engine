// Host-side graph checker (milestone M5, first version).
//
// Runs before every graph execution, including re-runs of cached graphs. The sandbox describes tensors and
// graphs; this code re-derives what the native kernels rely on and rejects anything else. It never trusts a
// shape, stride, view or index because the sandbox said so.
//
// Covered: operation allow-list (the 15 operations real model graphs use), per-operation shape and type rules
// taken from ggml's own constructors, canonical strides for computed tensors, view extents and offsets,
// overflow-safe size and bounds checks against live buffers, and index values for row gather and scatter.
// R8 (no node writes into a weight buffer) is checked here; R1 (no host addresses reach the guest) and R8 for
// non-graph commands are enforced in the host RPC server (patches/make_host_rpc.py).
#include "se_check.h"
#include "ggml.h"
#include "ggml-backend.h"
#include "ggml-impl.h"   // ggml_get_op_params_i32
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace {

constexpr int64_t MAX_DIM = int64_t(1) << 31;
constexpr int MAX_NODES = 1 << 16;

struct ctx_t {
    se_buffer_live_fn live;
    void * live_ud;
    std::string * why;
    std::unordered_set<const ggml_tensor *> checked;       // passed
    std::unordered_set<const ggml_tensor *> in_progress;   // on the traversal stack, to detect cycles
    std::vector<std::pair<std::pair<const void *, uint64_t>, std::vector<uint8_t>>> dev_copies;   // device index tables read this check
};

bool fail(ctx_t & c, const ggml_tensor * t, const char * what) {
    if (c.why) {
        // the op code may be the malformed field itself: never index the name table with it unchecked
        const char * op = (t && (unsigned) t->op < GGML_OP_COUNT) ? ggml_op_name(t->op) : "invalid";
        std::string name = t ? std::string(t->name, strnlen(t->name, sizeof(t->name))) : "?";
        *c.why = std::string(what) + " (tensor '" + name + "', op " + op + ")";
    }
    return false;
}

bool type_ok(ggml_type t) {
    switch (t) {
        case GGML_TYPE_F32: case GGML_TYPE_F16: case GGML_TYPE_BF16: case GGML_TYPE_I32: case GGML_TYPE_I64:
        case GGML_TYPE_Q4_0: case GGML_TYPE_Q4_1: case GGML_TYPE_Q5_0: case GGML_TYPE_Q5_1: case GGML_TYPE_Q8_0:
        case GGML_TYPE_Q2_K: case GGML_TYPE_Q3_K: case GGML_TYPE_Q4_K: case GGML_TYPE_Q5_K: case GGML_TYPE_Q6_K:
            return true;
        default:
            return false;
    }
}

bool is_view_op(ggml_op op) {
    return op == GGML_OP_VIEW || op == GGML_OP_RESHAPE || op == GGML_OP_PERMUTE || op == GGML_OP_TRANSPOSE;
}

// Byte extent of a tensor from its shape and strides, without overflow. Returns false on overflow.
bool extent(const ggml_tensor * t, uint64_t & out) {
    const int64_t blck = ggml_blck_size(t->type);
    if (blck <= 0 || t->ne[0] % blck != 0) return false;
    unsigned __int128 n = (unsigned __int128) ggml_type_size(t->type);   // first element block
    for (int i = 0; i < GGML_MAX_DIMS; i++) {
        if (t->ne[i] < 1 || t->ne[i] > MAX_DIM) return false;
        const int64_t count = i == 0 ? t->ne[0] / blck : t->ne[i];
        n += (unsigned __int128) (count - 1) * t->nb[i];
    }
    if (n > (unsigned __int128) UINT64_MAX) return false;
    out = (uint64_t) n;
    return true;
}

bool canonical_strides(const ggml_tensor * t) {
    size_t nb = ggml_type_size(t->type);
    if (t->nb[0] != nb) return false;
    nb = ggml_row_size(t->type, t->ne[0]);
    for (int i = 1; i < GGML_MAX_DIMS; i++) {
        if (t->nb[i] != nb) return false;
        nb *= (size_t) t->ne[i];
    }
    return true;
}

bool same_shape(const ggml_tensor * a, const ggml_tensor * b) {
    for (int i = 0; i < GGML_MAX_DIMS; i++) if (a->ne[i] != b->ne[i]) return false;
    return true;
}

bool can_repeat(const ggml_tensor * small, const ggml_tensor * big) {
    for (int i = 0; i < GGML_MAX_DIMS; i++) if (big->ne[i] % small->ne[i] != 0) return false;
    return true;
}

// ggml records the outermost tensor as a view's parent, with offsets measured from it.
const ggml_tensor * root(const ggml_tensor * t) { return t->view_src ? t->view_src : t; }
uint64_t root_offs(const ggml_tensor * t) { return t->view_src ? t->view_offs : 0; }

int n_src(const ggml_tensor * t) {
    int n = 0;
    for (int i = 0; i < GGML_MAX_SRC; i++) if (t->src[i]) n = i + 1;
    return n;
}

// Every tensor touched by a kernel must live in a buffer this session owns, and its whole extent must lie inside it.
bool memory_ok(ctx_t & c, const ggml_tensor * t) {
    if (t->buffer == nullptr || t->data == nullptr) return fail(c, t, "tensor without memory");
    if (!c.live(t->buffer, c.live_ud)) return fail(c, t, "buffer not owned by this session or already freed");
    uint64_t ext;
    if (!extent(t, ext)) return fail(c, t, "shape or strides overflow");
    const uint64_t base = (uint64_t) (uintptr_t) ggml_backend_buffer_get_base(t->buffer);
    const uint64_t size = ggml_backend_buffer_get_size(t->buffer);
    const uint64_t p = (uint64_t) (uintptr_t) t->data;
    if (p < base || p - base > size || ext > size - (p - base)) return fail(c, t, "data outside its buffer");
    return true;
}

// Index tensors are read by gather and scatter kernels. They must be graph inputs (set before the graph runs),
// so the host can check their values here.
template <typename idx_t>
bool indices_ok(ctx_t & c, const ggml_tensor * owner, const ggml_tensor * idx, int64_t limit) {
    if (idx->op != GGML_OP_NONE) return fail(c, owner, "row indices must be a graph input");
    // Device (e.g. GPU) buffers are not host-addressable: copy the index tensor out first. Its extent was bounds-checked.
    // Each table is read once per check (many layers share one), keyed by its memory.
    const char * base = (const char *) idx->data;
    if (!ggml_backend_buffer_is_host(idx->buffer)) {
        uint64_t ext = 0;
        if (!extent(idx, ext)) return fail(c, owner, "index extent");
        const std::pair<const void *, uint64_t> key{idx->buffer, (uint64_t) (uintptr_t) idx->data};
        const std::vector<uint8_t> * hit = nullptr;
        for (auto & e : c.dev_copies) if (e.first == key && e.second.size() == ext) hit = &e.second;
        const unsigned char * sh = hit ? nullptr : se_shadow_find(idx->buffer, (uint64_t) (uintptr_t) idx->data, ext);
        if (sh) { base = (const char *) sh; goto have_base; }
        if (!hit) {
            c.dev_copies.emplace_back(key, std::vector<uint8_t>(ext));
            ggml_backend_tensor_get(const_cast<ggml_tensor *>(idx), c.dev_copies.back().second.data(), 0, ext);
            hit = &c.dev_copies.back().second;
        }
        base = (const char *) hit->data();
    }
have_base:
    for (int64_t i3 = 0; i3 < idx->ne[3]; i3++)
    for (int64_t i2 = 0; i2 < idx->ne[2]; i2++)
    for (int64_t i1 = 0; i1 < idx->ne[1]; i1++)
    for (int64_t i0 = 0; i0 < idx->ne[0]; i0++) {
        const char * p = base + i0 * idx->nb[0] + i1 * idx->nb[1] + i2 * idx->nb[2] + i3 * idx->nb[3];
        idx_t v;
        memcpy(&v, p, sizeof(v));
        if (v < 0 || (int64_t) v >= limit) {
            if (getenv("SE_CHECK_DEBUG")) fprintf(stderr, "[se_check] index %lld at (%lld,%lld) of '%s' ne0=%lld, limit %lld, table '%s' %s\n",
                (long long) v, (long long) i0, (long long) i1, idx->name, (long long) idx->ne[0], (long long) limit,
                owner->src[0]->name, ggml_type_name(owner->src[0]->type));
            return fail(c, owner, "row index out of range");
        }
    }
    return true;
}

bool check_op(ctx_t & c, const ggml_tensor * t) {
    const ggml_tensor * a = t->src[0];
    const ggml_tensor * b = t->src[1];
    const ggml_tensor * s2 = t->src[2];
    const int ns = n_src(t);
    auto need = [&](bool cond, const char * what) { return cond || fail(c, t, what); };

    // sources fill src[0..ns-1] with no gaps, so every rule below may read them
    for (int i = 0; i < ns; i++) {
        if (t->src[i] == nullptr) return fail(c, t, "missing source");
    }
    // parameter slots an operation does not use must be zero: kernels read some of them as mode switches
    {
        int used = 0;
        switch (t->op) {
            case GGML_OP_RMS_NORM: used = 1; break;                 // eps
            case GGML_OP_SCALE: used = 2; break;                    // scale, bias
            case GGML_OP_GLU: used = 2; break;                      // variant, swapped
            case GGML_OP_ROPE: used = 11; break;                    // up to beta_slow; sections and offset must be 0
            case GGML_OP_FLASH_ATTN_EXT: used = 4; break;           // scale, max_bias, softcap, precision
            case GGML_OP_PERMUTE: used = 4; break;                  // axes
            case GGML_OP_VIEW: used = sizeof(size_t) / sizeof(int32_t); break;   // offset
            default: used = 0; break;
        }
        for (int i = used; i < (int) (GGML_MAX_OP_PARAMS / sizeof(int32_t)); i++) {
            if (t->op_params[i] != 0) return fail(c, t, "unused operation parameter set");
        }
    }

    // computed tensors get fresh, contiguous memory; only view operations may carry other strides
    if (!is_view_op(t->op) && t->op != GGML_OP_SET_ROWS && t->op != GGML_OP_NONE) {
        if (!need(t->view_src == nullptr, "computed tensor declared as a view")) return false;
        if (!need(canonical_strides(t), "computed tensor with non-canonical strides")) return false;
    }

    switch (t->op) {
        case GGML_OP_NONE:
            return need(ns == 0 && t->view_src == nullptr, "input with sources") && need(canonical_strides(t), "input with non-canonical strides");

        case GGML_OP_ADD:
        case GGML_OP_MUL:
            return need(ns == 2, "wrong number of sources") &&
                   need(a->type == GGML_TYPE_F32 && b->type == GGML_TYPE_F32 && t->type == GGML_TYPE_F32, "types") &&
                   need(can_repeat(b, a), "second operand cannot be broadcast") && need(same_shape(t, a), "result shape");

        case GGML_OP_MUL_MAT:
            return need(ns == 2, "wrong number of sources") &&
                   need(b->type == GGML_TYPE_F32 && t->type == GGML_TYPE_F32, "types") &&
                   need(a->nb[0] == ggml_type_size(a->type) && a->nb[0] <= a->nb[1], "weight layout") &&
                   need(a->ne[0] == b->ne[0] && b->ne[2] % a->ne[2] == 0 && b->ne[3] % a->ne[3] == 0, "operand shapes") &&
                   need(t->ne[0] == a->ne[1] && t->ne[1] == b->ne[1] && t->ne[2] == b->ne[2] && t->ne[3] == b->ne[3], "result shape");

        case GGML_OP_RMS_NORM: {
            float eps;
            memcpy(&eps, t->op_params, sizeof(eps));
            return need(ns == 1, "wrong number of sources") && need(a->type == GGML_TYPE_F32 && t->type == GGML_TYPE_F32, "types") &&
                   need(same_shape(t, a), "result shape") && need(std::isfinite(eps) && eps >= 0.0f, "parameters");
        }

        case GGML_OP_SCALE:
            return need(std::isfinite(ggml_get_op_params_f32(t, 0)) && std::isfinite(ggml_get_op_params_f32(t, 1)), "parameters") &&
                   need(ns == 1, "wrong number of sources") && need(a->type == GGML_TYPE_F32 && t->type == GGML_TYPE_F32, "types") &&
                   need(same_shape(t, a), "result shape") && need(ggml_is_contiguous_rows(a), "source layout");

        case GGML_OP_GLU: {
            const int32_t sub = ggml_get_op_params_i32(t, 0);
            if (!need(sub == GGML_GLU_OP_SWIGLU || sub == GGML_GLU_OP_GEGLU, "operation variant not allowed")) return false;
            const int32_t swapped = ggml_get_op_params_i32(t, 1);
            if (!need(swapped == 0 || swapped == 1, "parameters")) return false;
            if (!need(a->type == GGML_TYPE_F32 && t->type == GGML_TYPE_F32 && ggml_is_contiguous_rows(a), "types or layout")) return false;
            if (ns == 2) {
                return need(b->type == a->type && same_shape(a, b) && ggml_is_contiguous_rows(b), "operand shapes") &&
                       need(same_shape(t, a), "result shape");
            }
            return need(ns == 1, "wrong number of sources") && need(a->ne[0] % 2 == 0 && t->ne[0] == a->ne[0] / 2 &&
                   t->ne[1] == a->ne[1] && t->ne[2] == a->ne[2] && t->ne[3] == a->ne[3], "result shape");
        }

        case GGML_OP_ROPE: {
            const int32_t n_dims = ggml_get_op_params_i32(t, 1);
            const int32_t mode = ggml_get_op_params_i32(t, 2);
            return need(ns == 2 || ns == 3, "wrong number of sources") &&
                   need(mode == GGML_ROPE_TYPE_NORMAL || mode == GGML_ROPE_TYPE_NEOX, "rotation mode not allowed") &&
                   need(a->type == GGML_TYPE_F32 && t->type == GGML_TYPE_F32 && b->type == GGML_TYPE_I32, "types") &&
                   need(b->ne[1] == 1 && b->ne[2] == 1 && b->ne[3] == 1 && a->ne[2] == b->ne[0], "positions shape") &&
                   need(n_dims > 0 && n_dims % 2 == 0 && n_dims <= a->ne[0], "parameters") &&
                   need(ns == 2 || (s2->type == GGML_TYPE_F32 && s2->ne[0] >= n_dims / 2), "frequency factors") &&
                   need(same_shape(t, a), "result shape");
        }

        case GGML_OP_GET_ROWS:
            return need(ns == 2, "wrong number of sources") &&
                   need(b->type == GGML_TYPE_I32 && t->type == GGML_TYPE_F32 && a->nb[0] == ggml_type_size(a->type), "types or layout") &&
                   need(a->ne[2] == b->ne[1] && a->ne[3] == b->ne[2] && b->ne[3] == 1, "operand shapes") &&
                   need(t->ne[0] == a->ne[0] && t->ne[1] == b->ne[0] && t->ne[2] == b->ne[1] && t->ne[3] == b->ne[2], "result shape") &&
                   indices_ok<int32_t>(c, t, b, a->ne[1]);

        case GGML_OP_SET_ROWS: {
            // result is a view of the destination (also its third source); src0 holds the new rows, src1 their row numbers
            const ggml_tensor * dst = t->view_src;
            if (!need(ns == 3 && dst != nullptr && dst == root(s2), "wrong sources")) return false;
            dst = s2;
            if (!need(t->data == dst->data && t->buffer == dst->buffer && same_shape(t, dst) && t->type == dst->type, "result must be its destination")) return false;
            if (!need((a->type == GGML_TYPE_F32 || a->type == GGML_TYPE_F16) && (dst->type == GGML_TYPE_F32 || dst->type == GGML_TYPE_F16), "types")) return false;
            if (!need(dst->ne[0] == a->ne[0] && dst->ne[2] == a->ne[2] && dst->ne[3] == a->ne[3] && a->ne[1] == b->ne[0] &&
                      a->ne[2] % b->ne[1] == 0 && a->ne[3] % b->ne[2] == 0 && b->ne[3] == 1, "operand shapes")) return false;
            if (!need(ggml_is_contiguous_rows(a) && ggml_is_contiguous_rows(dst), "layout")) return false;
            if (b->type == GGML_TYPE_I64) return indices_ok<int64_t>(c, t, b, dst->ne[1]);
            if (b->type == GGML_TYPE_I32) return indices_ok<int32_t>(c, t, b, dst->ne[1]);
            return fail(c, t, "index type");
        }

        case GGML_OP_FLASH_ATTN_EXT: {
            const ggml_tensor * q = a, * k = b, * v = s2, * mask = t->src[3];
            const int32_t prec = ggml_get_op_params_i32(t, 3);
            if (!need(prec == GGML_PREC_DEFAULT || prec == GGML_PREC_F32, "parameters")) return false;
            float params[3];
            memcpy(params, t->op_params, sizeof(params));
            return need(ns == 4 && mask != nullptr, "sources: query, key, value and mask required") &&
                   need(q->type == GGML_TYPE_F32 && t->type == GGML_TYPE_F32 && (k->type == GGML_TYPE_F16 || k->type == GGML_TYPE_F32) &&
                        v->type == k->type && mask->type == GGML_TYPE_F16, "types") &&
                   need(k->ne[0] == q->ne[0] && q->ne[2] % k->ne[2] == 0 && q->ne[3] % k->ne[3] == 0, "query and key shapes") &&
                   need(v->ne[1] == k->ne[1] && v->ne[2] == k->ne[2] && v->ne[3] == k->ne[3], "value shape") &&
                   need(mask->ne[0] == k->ne[1] && mask->ne[1] >= q->ne[1] && q->ne[2] % mask->ne[2] == 0 && q->ne[3] % mask->ne[3] == 0 &&
                        ggml_is_contiguous(mask), "mask shape") &&
                   need(t->ne[0] == v->ne[0] && t->ne[1] == q->ne[2] && t->ne[2] == q->ne[1] && t->ne[3] == q->ne[3], "result shape") &&
                   need(std::isfinite(params[0]) && std::isfinite(params[1]) && std::isfinite(params[2]), "parameters");
        }

        case GGML_OP_DUP:
            return need(ns == 1, "wrong number of sources") && need(t->type == a->type, "types") &&
                   need(ggml_nelements(t) == ggml_nelements(a), "element count");

        case GGML_OP_VIEW: {
            size_t offs;
            memcpy(&offs, t->op_params, sizeof(offs));
            return need(ns == 1 && t->view_src == root(a), "a view must have exactly its parent as source") &&
                   need(t->type == a->type && t->nb[0] == ggml_type_size(t->type), "types or layout") &&
                   need(t->view_offs == root_offs(a) + offs, "offset");
        }

        case GGML_OP_RESHAPE:
            return need(ns == 1 && t->view_src == root(a), "sources") && need(t->type == a->type, "types") &&
                   need(ggml_is_contiguous(a) && canonical_strides(t), "layout") &&
                   need(ggml_nelements(t) == ggml_nelements(a), "element count") && need(t->view_offs == root_offs(a), "offset");

        case GGML_OP_PERMUTE: {
            int32_t ax[4];
            for (int i = 0; i < 4; i++) ax[i] = ggml_get_op_params_i32(t, i);
            bool seen[4] = {false, false, false, false};
            for (int i = 0; i < 4; i++) {
                if (ax[i] < 0 || ax[i] > 3 || seen[ax[i]]) return fail(c, t, "permutation");
                seen[ax[i]] = true;
            }
            if (!need(ns == 1 && t->view_src == root(a) && t->type == a->type && t->view_offs == root_offs(a), "sources")) return false;
            for (int i = 0; i < 4; i++) {
                if (t->ne[ax[i]] != a->ne[i] || t->nb[ax[i]] != a->nb[i]) return fail(c, t, "permuted shape or strides");
            }
            return true;
        }

        default:
            return fail(c, t, "operation not allowed");
    }
}

// Checks one tensor whose sources have all passed.
bool check_one(ctx_t & c, const ggml_tensor * t) {
    if (!type_ok(t->type)) return fail(c, t, "element type not allowed");
    if (!memory_ok(c, t)) return false;
    if (t->view_src) {
        // a view must lie inside its parent's memory
        uint64_t pe, ve;
        if (!extent(t->view_src, pe) || !extent(t, ve)) return fail(c, t, "shape or strides overflow");
        if (t->buffer != t->view_src->buffer) return fail(c, t, "view in a different buffer from its parent");
        const uint64_t pb = (uint64_t) (uintptr_t) t->view_src->data, vb = (uint64_t) (uintptr_t) t->data;
        if (vb != pb + t->view_offs) return fail(c, t, "view address does not match its offset");
        if (t->view_offs > pe || ve > pe - t->view_offs) return fail(c, t, "view extends past its parent");
    }
    // The CPU backend runs only nodes flagged for computation, so operation rules and index values matter only for
    // those. Skipped nodes still had their memory checked above, because computed nodes may read them.
    const bool runs = t->op != GGML_OP_NONE && !is_view_op(t->op) && (t->flags & GGML_TENSOR_FLAG_COMPUTE);
    if ((runs || t->op == GGML_OP_NONE || is_view_op(t->op)) && !check_op(c, t)) return false;
    return true;
}

// Checks a tensor and everything it reads, sources first. Iterative, so a deep or malformed graph cannot exhaust the
// stack, and a tensor that (directly or indirectly) reads itself is rejected.
bool check_tensor(ctx_t & c, const ggml_tensor * root) {
    if (c.checked.count(root)) return true;
    std::vector<std::pair<const ggml_tensor *, int>> stack;   // tensor, index of the next source to visit
    stack.emplace_back(root, 0);
    c.in_progress.insert(root);
    while (!stack.empty()) {
        const ggml_tensor * t = stack.back().first;
        const int k = stack.back().second;
        if (k <= GGML_MAX_SRC) {
            stack.back().second++;
            const ggml_tensor * s = k < GGML_MAX_SRC ? t->src[k] : t->view_src;
            if (s == nullptr || c.checked.count(s)) continue;
            if (c.in_progress.count(s)) return fail(c, t, "graph contains a cycle");
            if (c.checked.size() + stack.size() > (size_t) 4 * MAX_NODES) return fail(c, t, "graph too large");
            c.in_progress.insert(s);
            stack.emplace_back(s, 0);
            continue;
        }
        if (!check_one(c, t)) return false;
        c.in_progress.erase(t);
        c.checked.insert(t);
        stack.pop_back();
    }
    return true;
}

struct range_t { const void * buf; uint64_t lo, hi; };   // [lo, hi) inside one buffer (device buffers may share a fake base)

range_t range_of(const ggml_tensor * t) {
    uint64_t e = 0;
    extent(t, e);   // already checked to succeed
    const uint64_t lo = (uint64_t) (uintptr_t) t->data;
    return {t->buffer, lo, lo + e};
}

bool overlap(range_t a, range_t b) { return a.buf == b.buf && a.lo < b.hi && b.lo < a.hi; }

bool runs(const ggml_tensor * t) {
    return t->op != GGML_OP_NONE && !is_view_op(t->op) && (t->flags & GGML_TENSOR_FLAG_COMPUTE);
}

// Memory written by one node must not be read in an unexpected way by the kernels:
// (1) a node's output either is exactly one of its inputs (in-place) or does not overlap it;
// (2) no node may write over a row-index table before the last node that reads it, because index values are checked
//     before the graph runs. (Nodes run in graph order; the allocator legitimately reuses a table's memory afterwards.)
bool aliasing_ok(ctx_t & c, const ggml_cgraph * graph) {
    const int n = ggml_graph_n_nodes(const_cast<ggml_cgraph *>(graph));
    std::vector<std::pair<int, range_t>> index_tables;   // position of the reading node, table memory
    for (int i = 0; i < n; i++) {
        const ggml_tensor * t = ggml_graph_node(const_cast<ggml_cgraph *>(graph), i);
        if (runs(t) && (t->op == GGML_OP_GET_ROWS || t->op == GGML_OP_SET_ROWS)) index_tables.emplace_back(i, range_of(t->src[1]));
    }
    for (int i = 0; i < n; i++) {
        const ggml_tensor * t = ggml_graph_node(const_cast<ggml_cgraph *>(graph), i);
        if (!runs(t)) continue;
        if (!getenv("SE_NO_R8") && se_is_weight_buffer(t->buffer)) return fail(c, t, "writes into a weight buffer (R8)");
        const range_t out = range_of(t);
        for (int k = 0; k < GGML_MAX_SRC && t->src[k]; k++) {
            if (t->op == GGML_OP_SET_ROWS && k == 2) continue;   // the destination, which the result is a view of
            const range_t in = range_of(t->src[k]);
            const bool same = out.lo == in.lo && out.hi == in.hi && t->src[k]->type == t->type;
            if (overlap(out, in) && !same) return fail(c, t, "output partly overlaps an input");
        }
        for (const auto & [reader, r] : index_tables) {
            if (reader > i && overlap(out, r)) return fail(c, t, "output overwrites a row-index table before it is read");
        }
    }
    return true;
}

}  // namespace

unsigned long long se_check_epoch = 0;
static std::unordered_map<const ggml_cgraph *, unsigned long long> se_verified;   // graph -> epoch of its last full pass

bool se_check_graph(const ggml_cgraph * graph, se_buffer_live_fn live, void * live_ud, std::string * why) {
    se_verified.erase(graph);
    // Test hook: reject the N-th graph, to exercise the rejection path end to end.
    static long n_seen = 0;
    static const long reject_at = getenv("SE_TEST_REJECT_AT") ? atol(getenv("SE_TEST_REJECT_AT")) : -1;
    if (++n_seen == reject_at) {
        if (why) *why = "test rejection";
        return false;
    }
    ctx_t c{live, live_ud, why, {}, {}, {}};
    const int n = ggml_graph_n_nodes(const_cast<ggml_cgraph *>(graph));
    if (n <= 0 || n > MAX_NODES) {
        if (why) *why = "node count";
        return false;
    }
    for (int i = 0; i < n; i++) {
        const ggml_tensor * t = ggml_graph_node(const_cast<ggml_cgraph *>(graph), i);
        if (t == nullptr) {
            if (why) *why = "missing node";
            return false;
        }
        if (!check_tensor(c, t)) return false;
    }
    if (!aliasing_ok(c, graph)) return false;
    se_verified[graph] = se_check_epoch;
    // The graph will run: drop host copies of anything it writes.
    for (int i = 0; i < n; i++) {
        const ggml_tensor * t = ggml_graph_node(const_cast<ggml_cgraph *>(graph), i);
        if (runs(t)) { const range_t r = range_of(t); se_shadow_invalidate(t->buffer, r.lo, r.hi); }
    }
    return true;
}

static bool index_values_ok(ctx_t & c, const ggml_tensor * t) {
    const ggml_tensor * b = t->src[1];
    if (t->op == GGML_OP_GET_ROWS) return indices_ok<int32_t>(c, t, b, t->src[0]->ne[1]);
    if (b->type == GGML_TYPE_I64) return indices_ok<int64_t>(c, t, b, t->src[2]->ne[1]);
    if (b->type == GGML_TYPE_I32) return indices_ok<int32_t>(c, t, b, t->src[2]->ne[1]);
    return fail(c, t, "index type");
}

bool se_check_graph_rerun(const ggml_cgraph * graph, se_buffer_live_fn live, void * live_ud, std::string * why) {
    auto it = se_verified.find(graph);
    if (it == se_verified.end() || it->second != se_check_epoch || getenv("SE_NO_FASTPATH")) return se_check_graph(graph, live, live_ud, why);
    ctx_t c{live, live_ud, why, {}, {}, {}};
    const int n = ggml_graph_n_nodes(const_cast<ggml_cgraph *>(graph));
    for (int i = 0; i < n; i++) {
        const ggml_tensor * t = ggml_graph_node(const_cast<ggml_cgraph *>(graph), i);
        if (!runs(t)) continue;
        if (t->op == GGML_OP_GET_ROWS && !index_values_ok(c, t)) return false;
        if (t->op == GGML_OP_SET_ROWS && !index_values_ok(c, t)) return false;
    }
    for (int i = 0; i < n; i++) {
        const ggml_tensor * t = ggml_graph_node(const_cast<ggml_cgraph *>(graph), i);
        if (runs(t)) { const range_t r = range_of(t); se_shadow_invalidate(t->buffer, r.lo, r.hi); }
    }
    return true;
}
