# Checked tensor interface: design notes (v0, 10 Nov 2026)

This is the plan for milestone M5. It is a defensive design: the host must stay memory-safe no matter what bytes
the sandbox sends. Nothing here is implemented yet unless marked **done**.

## Principle: re-derive, do not trust

The sandbox describes tensors and graphs. The host should accept only the minimum it cannot compute itself
(element type, shape, which operation, which inputs, which buffer and offset) and re-derive everything else.

## What the current prototype inherits from upstream

Read from `ggml-rpc.cpp` at commit 54cde71 (`deserialize_tensor`, `create_node`, `graph_compute`, `set_tensor`).

Checked today:
- element type is in range and has a non-zero block size
- the buffer named by a tensor is one this session allocated
- a tensor's data range lies inside its buffer (with overflow check)
- message sizes match the counts they declare
- graph inputs referenced by id exist in the same message

Accepted from the peer without validation (each becomes a requirement below):
- byte strides of each dimension
- operation code and operation parameters
- compatibility between an operation and the shapes and types of its inputs
- view relationships (parent tensor and offset)
- flags and use counts
- depth of the input chain (the graph is rebuilt recursively)
- total sizes: number of nodes, number of tensors, total memory requested

Also inherited and to be removed:
- host addresses are sent to the peer and accepted back as tensor locations
- the wire format assumes both sides have the same pointer size

## Requirements for the checked interface

| # | Requirement | How |
|---|---|---|
| R1 | No host address ever reaches the sandbox | Buffers are small integer handles; tensor location is (handle, offset) |
| R2 | Strides are never taken from the sandbox | Host computes them from type and shape |
| R3 | Only operations on an explicit allow-list run | List built from the operations real model graphs use (census below) |
| R4 | Every node satisfies the invariants its kernel assumes | Host rebuilds each node with the library's own shape inference and compares with the declared shape |
| R5 | Operation parameters are validated per operation | Per-operation parameter schema (ranges, enumerations) |
| R6 | Views stay inside their parent | Host recomputes the view's extent from parent and offset |
| R7 | Graph construction cannot exhaust the host stack or memory | Iterative rebuild in topological order; limits on nodes, tensors, buffers and total bytes |
| R8 | Outputs do not alias weights | Weight buffers are marked read-only on the host; nodes may not write into them |
| R9 | File-backed tensors stay inside the model file | **done** in the prototype (`SET_TENSOR_FILE`: file size, tensor size and buffer bounds are checked) |
| R10 | A rejected request fails the session, never the host | Return an error to the sandbox and tear the session down cleanly |

## Evidence to collect for the paper

1. **Operation census.** Which of the library's operations (102 at this commit) appear in the graphs of real models.
   This sets the size of the allow-list and of the per-operation validation work.
2. **Trusted code size.** Lines of code of checker plus host executor, against the lines of code that move into
   the sandbox.
3. **Checker tests.** Unit tests for each requirement with well-formed and malformed requests, plus randomized
   request generation against the checker running under a memory-error detector.
4. **Overhead.** Checker time per graph. Graphs are cached by id after the first submission, so the check runs
   once per graph shape.

## Open design questions

- R4 depends on the library's shape inference being usable as a predicate. Its constructors abort on mismatch
  instead of returning an error. Options: pre-check with our own predicates, or run construction where an abort
  ends only the session.
- GPU backends allocate and address memory differently. Handles (R1) help, but each backend's kernels have their
  own assumptions.
- How to keep the allow-list and schemas in step with upstream as operations are added.
