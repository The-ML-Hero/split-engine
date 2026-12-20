#!/usr/bin/env python3
# SUPERSEDED: the submission is now paper/latex/paper.tex (built with tectonic). Kept for history; its output is stale.
import json, pathlib
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Image, KeepTogether, NextPageTemplate,
                                FrameBreak, Paragraph, Spacer, Table, TableStyle)

R = pathlib.Path("/home/nerona/se")
S = json.load(open(R / 'eval/suite1_summary.json'))
F = json.load(open(R / 'eval/fuzz2_summary.json'))
FP = '/usr/share/fonts/liberation/Liberation'
for n, f in [('T','Serif-Regular'),('TB','Serif-Bold'),('TI','Serif-Italic'),('TBI','Serif-BoldItalic'),('S','Sans-Regular'),('SB','Sans-Bold'),('M','Mono-Regular')]:
    pdfmetrics.registerFont(TTFont(n, FP + f + '.ttf'))
pdfmetrics.registerFontFamily('T', normal='T', bold='TB', italic='TI', boldItalic='TBI')
INK = colors.HexColor('#111111'); MUTE = colors.HexColor('#555555')
PW, PH = letter; MARGIN = 54; GAP = 16; COLW = (PW - 2*MARGIN - GAP)/2; ABS_H = 132
body = ParagraphStyle('b', fontName='T', fontSize=9.3, leading=11.4, textColor=INK, alignment=4, firstLineIndent=10)
body0 = ParagraphStyle('b0', parent=body, firstLineIndent=0)
h1 = ParagraphStyle('h1', fontName='SB', fontSize=10, leading=12, textColor=INK, spaceBefore=7, spaceAfter=3, keepWithNext=1)
h2 = ParagraphStyle('h2', fontName='TBI', fontSize=9.4, leading=11.5, textColor=INK, spaceBefore=4, spaceAfter=1, keepWithNext=1)
title = ParagraphStyle('t', fontName='TB', fontSize=16, leading=19, textColor=INK, alignment=1, spaceAfter=3)
authors = ParagraphStyle('au', fontName='T', fontSize=10, leading=13, textColor=INK, alignment=1, spaceAfter=4)
abshead = ParagraphStyle('ah', fontName='TB', fontSize=9, leading=11, textColor=INK, alignment=1, spaceAfter=2)
abs_s = ParagraphStyle('abs', fontName='T', fontSize=8.9, leading=11, textColor=INK, alignment=4, leftIndent=26, rightIndent=26)
cap = ParagraphStyle('c', fontName='T', fontSize=8, leading=10, textColor=MUTE, spaceBefore=2, spaceAfter=6, alignment=0)
cell = ParagraphStyle('cell', fontName='T', fontSize=8, leading=9.6, textColor=INK)
head = ParagraphStyle('hd', fontName='SB', fontSize=7.8, leading=9.4, textColor=INK)
ref = ParagraphStyle('ref', fontName='T', fontSize=7.9, leading=9.6, textColor=INK, spaceAfter=1.5, leftIndent=11, firstLineIndent=-11)
def P(t, s=body): return Paragraph(t, s)
def table(rows, widths, align=None, fs=8):
    cs = ParagraphStyle('c2', parent=cell, fontSize=fs, leading=fs*1.18); hs = ParagraphStyle('h3', parent=head, fontSize=fs-0.3)
    data = [[P(c, hs) for c in rows[0]]] + [[P(str(c), cs) for c in r] for r in rows[1:]]
    t = Table(data, colWidths=widths, repeatRows=1)
    sty = [('LINEABOVE',(0,0),(-1,0),.7,INK),('LINEBELOW',(0,0),(-1,0),.35,INK),('LINEBELOW',(0,-1),(-1,-1),.7,INK),
           ('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),1.8),('BOTTOMPADDING',(0,0),(-1,-1),2.2),
           ('LEFTPADDING',(0,0),(-1,-1),2.5),('RIGHTPADDING',(0,0),(-1,-1),2.5)]
    if align:
        for c,a in align.items(): sty.append(('ALIGN',(c,0),(c,-1),a))
    t.setStyle(TableStyle(sty)); return t
def figure(path, w, caption):
    iw, ih = ImageReader(str(path)).getSize()
    return KeepTogether([Image(str(path), width=w, height=w*ih/iw, hAlign='CENTER'), P(caption, cap)])
def g(k): return S[k]
def pc(k): d=S[k]['split_vs_native_same_gen']; return f"{d['pct']:+.1f}\\% ({d['lo']:+.1f},{d['hi']:+.1f})"
T=json.load  # noop
story=[]
story+=[P('Sandboxing the Cold Path: Confining Untrusted Model Files in Local LLM Inference', title),
        P('Anonymous Submission', authors), P('Abstract', abshead),
        P('Desktop and edge applications increasingly run large language models locally through a shared engine, '
          'llama.cpp, which loads model files downloaded from public hubs with the full privileges of the invoking user. '
          'The code that reads those files has a sustained record of memory-safety defects, and the engine\'s own policy '
          'tells users to sandbox untrusted models. We observe that the fragile code is disjoint from the code that does '
          'the work: of llama.cpp\'s 13 published security advisories, eight are in model parsing, vocabulary and '
          'tokenization, four in an experimental remote-compute interface, and none in the tensor kernels, which consume '
          'essentially all run time. We use this to split the engine. Model parsing, tokenization, sampling and '
          'compute-graph construction run inside a WebAssembly sandbox; only the tensor kernels and a small graph checker '
          'remain trusted. A prototype on llama.cpp and Wasmtime is output-identical to the unmodified engine across seven '
          'models from five families, generates text within about 2\\% of native speed, and holds the sandbox near 100 MB '
          'regardless of model size. Fuzzing the sandbox-to-host interface, the one surface the design newly exposes, '
          'yields 827 host crashes or memory faults in 5{,}400 malformed graphs without the checker and zero with it. We '
          'are candid about scope: a separate-process split is within about 1.3\\% on per-token overhead, so the case for '
          'WebAssembly rests on instantiation speed (0.02 ms, versus 0.64 ms for a process and 514 ms for a container), on '
          'portability, and on a uniform in-process capability model, not on raw speed. Code and data are released.', abs_s),
        FrameBreak()]
story+=[P('1 Introduction', h1),
  P('Running a language model locally no longer requires expertise. Applications such as Ollama, LM Studio and Jan let a '
    'user download a model and converse with it entirely offline, and all embed the same inference engine, llama.cpp. The '
    'model arrives as a GGUF file, which is not a passive blob: it carries metadata, a vocabulary, a chat template and '
    'per-tensor descriptors that the engine parses and interprets in C and C++, inside the user\'s process and with the '
    'user\'s privileges.', body0),
  P('A model file is therefore untrusted input, and the record bears this out. The GGUF parser, the vocabulary loader and '
    'the tokenizer in llama.cpp have produced memory-safety advisories every year from 2024 through 2026, several '
    'permitting remote code execution from a single crafted file, and researchers have repeatedly found malicious models '
    'on public hubs. The project\'s security policy states that there is no reliable way to detect a malicious model and '
    'that untrusted models should be run inside a sandbox. In practice almost no end user does, and the applications that '
    'bundle the engine do not isolate it by default.'),
  P('The obvious defence, sandboxing the whole engine in WebAssembly, is defeated by performance. The tensor kernels lose '
    'wide vector instructions and hardware acceleration, and prior measurements of in-browser inference report close to an '
    'order of magnitude slowdown on CPUs. The systems that do run inference under WebAssembly today, including wasi-nn, '
    'LlamaEdge and Pie, take the opposite route: they run the engine on the host and place only control logic in the '
    'sandbox, leaving the parser, the part with the defects, trusted and native.'),
  P('<b>The cold path.</b> Our starting observation is that the fragile code and the expensive code are different code. '
    'Figure 1 shows that none of llama.cpp\'s published advisories is in the tensor kernels, while the parser, vocabulary '
    'and tokenizer together are tens of thousands of lines of string-handling that consume almost no run time. We call '
    'this the cold path: logic that runs once per model or once per token, touches attacker-controlled bytes, and does no '
    'heavy arithmetic. The hot path, the kernels, is small, stable and historically safe. Isolating the cold path and '
    'trusting the hot path is the core of this work.'),
  figure(R/'paper/figs/advisories.png', COLW, 'Figure 1: The 13 published advisories in llama.cpp by component. None is '
         'in the tensor kernels, which dominate run time. Classified by advisory title.'),
  P('<b>Contributions.</b>'),
  P('• A component-level measurement of where the defects in a production inference engine lie (Section 2).', body0),
  P('• A design that confines all model-dependent logic in WebAssembly and trusts only the kernels behind a checked '
    'graph interface (Sections 4–5).', body0),
  P('• A prototype on llama.cpp and Wasmtime that is output-identical to the unmodified engine and within about 2\\% '
    'of native generation speed across seven models (Section 7).', body0),
  P('• A security evaluation of the interface the design exposes, in which fuzzing drives 827 unsafe outcomes to '
    'zero, with an honest containment analysis of the parser defects (Sections 7.4–7.5).', body0),
  P('• A measured comparison with separate-process and container isolation that is candid about where WebAssembly '
    'does and does not help (Section 7.6).', body0)]
story+=[P('2 Where the Defects Are', h1),
  P('llama.cpp loads a GGUF file in two stages. A format parser reads the 24-byte header, a sequence of key-value '
    'metadata entries, and a per-tensor descriptor array giving each tensor\'s name, type, shape and file offset. A model '
    'loader then builds the vocabulary and tokenizer from that metadata and reads tensor data from the file. At run time '
    'the engine constructs, for each decoding step, a compute graph of tensor operations and runs it on a backend of '
    'hand-written kernels.', body0),
  P('We retrieved all 13 published GitHub security advisories for the engine and classified each by the component its fix '
    'touches (Table 1). Every model-file advisory is in the parser, loader, vocabulary or tokenizer; four are in an '
    'experimental remote-compute interface; one is in the HTTP server; none is in the kernels. The cold-path code is also '
    'large and idle: at the commit we build on, the GGUF parser is 1{,}755 lines, model loading 9{,}369, vocabulary and '
    'tokenizer 17{,}663, chat templates 11{,}363 and sampling 6{,}017, against a 30{,}191-line CPU kernel backend that '
    'carries no advisories and does nearly all the work.'),
  table([['Component','Adv.','In our design'],['GGUF parser, loader, vocab, tokenizer','8','Sandbox'],
         ['Remote-compute interface','4','Replaced by checker'],['HTTP server','1','Sandbox (future)'],
         ['Tensor kernels','0','Trusted']],[COLW-70,26,44],align={1:'CENTER'}),
  P('Table 1: llama.cpp advisories by component.', cap),
  P('The four remote-compute advisories matter twice. They are off the model-file path, but they show that an interface '
    'accepting tensor descriptors from an untrusted peer is hard to secure: two are rated critical, including an arbitrary '
    'write. Our design introduces exactly such an interface between sandbox and host, so we treat those advisories as a '
    'specification of what our checker must prevent (Section 5).')]
story+=[P('3 Threat Model', h1),
  P('The attacker supplies the model file and the prompt. Their goal is to run code on the host, read or modify files, or '
    'reach the network. We trust the host program, the WebAssembly runtime, the tensor kernels, the graph checker and the '
    'operating system. We do not defend the content of the model\'s output: a compromised sandbox still controls the text '
    'its model emits, and detecting a malicious-but-well-formed model is out of scope, as it is for the unmodified engine. '
    'Side channels and denial of service are out of scope. The WebAssembly runtime is in the trusted computing base and '
    'has had escape advisories of its own; we claim confinement relative to that base, not absolute safety, and return to '
    'its size in Section 8.', body0)]
story+=[P('4 Design', h1),
  P('The engine is partitioned along the line Figure 1 identifies.', body0),
  P('<b>Guest.</b> GGUF parsing, model metadata, the vocabulary and tokenizer, sampling, KV-cache bookkeeping and '
    'compute-graph construction run inside a WebAssembly module. The guest contains no kernels: its only compute device is '
    'a stub that aborts if asked to compute, so a mistake can never fall back to in-sandbox arithmetic. Its sole host '
    'capability is read-only access to the directory holding the model file; it has no network and no other filesystem '
    'access.'),
  P('<b>Host.</b> The host embeds the runtime, owns all tensor memory, runs compute graphs on a native backend, and opens '
    'the model file itself. It presents a narrow interface: allocate a buffer, describe a tensor, submit a graph, and fill '
    'a tensor from a named byte range of the model file. Every request is validated before it takes effect.'),
  P('<b>Weights bypass the sandbox.</b> Copying gigabytes of weights through a 32-bit guest would be slow and would hit '
    'the 4 GB linear-memory limit. Instead the guest names a byte range of the model file and the host reads it directly '
    'into the destination tensor, after checking the range against the file size, the tensor\'s byte size and the buffer '
    'bounds. Weights never enter guest memory; the sandbox stays near 100 MB (Section 7.3).'),
  P('<b>Principle: re-derive, do not trust.</b> The guest describes tensors and graphs; the host accepts only the minimum '
    'it cannot compute itself (element type, shape, operation, inputs, and a buffer-plus-offset location) and recomputes '
    'everything else. Table 2 lists the resulting requirements. The prototype enforces the graph-path subset '
    '(R2–R7, R9, R10); R1 and R8 are future work.'),
  table([['#','Requirement'],['R1','No host address reaches the guest; locations are handle+offset'],
         ['R2','Strides recomputed by the host from type and shape'],['R3','Only operations on an allow-list run'],
         ['R4','Each node matches the kernel’s own shape and type rules'],['R5','Parameters validated per operation'],
         ['R6','Views stay within their parent tensor'],['R7','Bounded nodes, tensors, bytes, depth; no recursion'],
         ['R8','No graph may write into weight buffers'],['R9','File reads stay inside the model file'],
         ['R10','A rejected request ends the session, never the host']],[16,COLW-20]),
  P('Table 2: Requirements for the checked interface, from what the kernels assume.', cap)]
story+=[P('5 The Graph Checker', h1),
  P('The compute graph the guest submits is the one structure a compromised guest could use to reach host memory, because '
    'the host runs it over host-owned tensors. The checker runs before every graph execution, including re-runs of cached '
    'graphs, since index values change each token.', body0),
  P('<b>A small operation surface.</b> ggml defines 102 tensor operations, but real models use few. We instrumented the '
    'host to log every executed node across seven models from five families and found that just 15 operations, in 27 '
    'distinct operation-and-type combinations, cover all of them (Table 3). The checker admits only these.'),
  table([['Operation','Nodes'],['MUL_MAT (matrix multiply)','35\\%'],['VIEW, RESHAPE, PERMUTE','28\\%'],
         ['ADD, MUL, RMS_NORM, SCALE','20\\%'],['ROPE, SET_ROWS, GET_ROWS','12\\%'],
         ['FLASH_ATTN_EXT, GLU, DUP','5\\%']],[COLW-56,56],align={1:'RIGHT'}),
  P('Table 3: The 15 operations that cover seven models, grouped.', cap),
  P('<b>Per-node checks.</b> For each node that will execute, the checker recomputes the canonical strides and rejects any '
    'that disagree; checks the shape and output type against the operation\'s construction rules, transcribed from the '
    'engine; bounds the tensor\'s whole extent, with overflow-safe arithmetic, against a buffer the session allocated; and '
    'validates operation parameters. For row-gather and row-scatter it reads the index tensor and checks every index '
    'against the table size, because the kernels enforce this only with an assertion that aborts the process. It rejects '
    'any output that overlaps an input it may not alias, or that overwrites a row-index table before the node that reads '
    'it. Graph traversal is iterative with cycle detection, so a malformed or deep graph cannot exhaust the host stack. '
    'The checker is 427 lines of C++.'),
  P('<b>Rejection.</b> A rejected graph ends the guest\'s session: the host drops the connection and the guest traps '
    'inside its sandbox. The host process is never brought down by a bad graph (Section 7.4).')]
story+=[P('6 Implementation', h1),
  P('The prototype builds on llama.cpp (commit 54cde71), wasi-sdk 34 targeting wasm32-wasip1 with the modern '
    'exception-handling encoding, and Wasmtime 50.0.1. The guest compiles libllama and ggml to WebAssembly with the CPU '
    'kernel backend disabled; two small source patches adapt large file reads to WASI and let the host read tensors from '
    'the file. The halves share one process and communicate through an in-process byte pipe exposed to the guest as four '
    'imported functions. The guest imports 23 functions in total, 19 standard WASI calls and four of ours, and cannot open '
    'a socket. The trusted base our design adds is the host embedding plus the 427-line checker; roughly 46{,}000 lines of '
    'cold-path logic move into the sandbox. Porting surfaced latent assumptions in the engine\'s own remote-compute code, '
    'which assumes both sides share a pointer width and passes raw host addresses across the boundary; our interface does '
    'neither, though removing the last host addresses from the reused client path is still in progress (R1).', body0)]
story+=[P('7 Evaluation', h1),
  P('All measurements are on one laptop (AMD Ryzen 7 5800H, 8 threads, power-saving governor, other applications closed). '
    'We ask five questions: is the output unchanged (7.1); what does the split cost in speed (7.2) and memory (7.3); does '
    'the checker secure the interface the design exposes (7.4); are the parser defects contained (7.5); and does '
    'WebAssembly earn its place over simpler isolation (7.6).', body0),
  P('7.1 Correctness', h2),
  P('With the unmodified engine\'s CPU weight-repacking disabled so both run identical kernels, the output logits after '
    'the prompt are equal to six decimal places on all seven models (Qwen2.5 0.5B/1.5B/3B, SmolLM2 360M, Gemma 3 1B, '
    'Llama 3.2 1B, Phi-3.5 mini), and greedy generations are identical token for token. The engine\'s own remote-compute '
    'mode gives the same values. The split does not change the computation.'),
  P('7.2 Generation speed', h2),
  table([['Model','Native','Split','Change (95\\% CI)'],
         ['Qwen2.5 0.5B',f"{g('0.5b@8')['native_same']['gen']:.1f}",f"{g('0.5b@8')['split']['gen']:.1f}",pc('0.5b@8')],
         ['Qwen2.5 1.5B',f"{g('1.5b@8')['native_same']['gen']:.1f}",f"{g('1.5b@8')['split']['gen']:.1f}",pc('1.5b@8')],
         ['Qwen2.5 3B',f"{g('3b@8')['native_same']['gen']:.1f}",f"{g('3b@8')['split']['gen']:.1f}",pc('3b@8')]],
        [COLW-150,34,34,82],align={1:'RIGHT',2:'RIGHT'}),
  P('Table 4: Generation throughput (tokens/s), 12 alternating runs per model.', cap),
  figure(R/'paper/figs/speed.png', COLW, 'Figure 2: Generation speed, native vs split. Bars are medians of 12 runs; dots '
         'are individual runs.'),
  P('Over 12 alternating runs per model, generation is within about 2\\% of the unmodified engine using the same kernels, '
    'and the intervals for the two larger models include zero (Table 4, Figure 2). A thread sweep on the 1.5B model shows '
    'the same at 4 threads and no slowdown at 1 thread. Prompt processing was within noise except on the 3B model, where '
    'the split was 15.9\\% slower for a reason we have not isolated and therefore do not claim. Loading is slower because '
    'the host copies weights rather than mapping the file (Section 8).'),
  P('7.3 Memory', h2),
  figure(R/'paper/figs/memory.png', COLW, 'Figure 3: Sandbox memory versus model-file size. The sandbox stays near '
         '100 MB because weights never enter it.'),
  P('The sandbox uses 85, 95 and 110 MB for the 0.5B, 1.5B and 3B models, a flat cost across a model-size span of 0.5 to '
    '2.1 GB, because weights bypass it. Peak resident memory is about 200 MB above the unmodified engine with the same '
    'kernels. This is a cost of isolation, not a saving; mapping weights on the host would reduce it.'),
  P('7.4 Security of the interface', h2),
  P('The graph the guest submits is the surface the design newly exposes, and the one a compromised sandbox would attack. '
    'We fuzz it directly: each real graph is replayed thousands of times with one field of one tensor descriptor mutated, '
    'each mutant run in its own child process under AddressSanitizer, with the checker enabled and disabled. Mutations are '
    'seeded, so both conditions see identical inputs.'),
  figure(R/'paper/figs/fuzz.png', COLW, 'Figure 4: Unsafe outcomes (host crash or detected memory fault) across '
         f"{F['nocheck']['total']:,} malformed graphs, with and without the checker."),
  P(f"Without the checker, {F['nocheck']['outcomes'].get('abort',0)} malformed graphs crashed the host via a kernel "
    f"assertion and {F['nocheck']['outcomes'].get('memory-error',0)} caused a detected memory fault, "
    f"{F['nocheck']['unsafe']} of {F['nocheck']['total']:,} in total. With the checker, {F['check']['unsafe']} of "
    f"{F['check']['total']:,} were unsafe (Figure 4). The fuzzer also found, and we fixed, six flaws in earlier versions "
    "of the checker itself: unbounded recursion on a cyclic graph; an out-of-range read of the operation-name table while "
    "formatting a rejection; and four malformed graphs that passed an earlier checker. The reported figures are the fixed "
    "checker. The check costs roughly 0.2 to 0.5 ms per token."),
  P('7.5 Containment of the parser defects', h2),
  P('The model-file advisories live in code that, in the split engine, runs inside the sandbox, whose linear-memory model '
    'makes host memory unaddressable from guest code. We studied containment by re-injecting five families of defect from '
    'their public fixes and running crafted inputs in three configurations: patched native, vulnerable native under '
    'AddressSanitizer, and the vulnerable parser in the sandbox with the host under AddressSanitizer.'),
  P('We report an honest negative. The modern engine has defense-in-depth: removing the single guard each advisory added '
    'does not reproduce corruption through the normal load path, because the loader\'s own file-bounds check backstops the '
    'malformed metadata. Every crafted input ended handled in every configuration. The host was never corrupted in the '
    'split case, but neither was the vulnerable native engine, so these inputs do not yield a native-corrupts / '
    'sandbox-contains contrast. Reaching real corruption would require defeating every layered check at once, which we '
    'deliberately do not attempt. Containment therefore rests on the WebAssembly isolation model and a benign access '
    'self-test (from inside the sandbox only the model folder is reachable, read-only; 8 of 8 escape attempts denied), not '
    'on a staged native crash. We consider this the weakest part of the evaluation (Section 8).'),
  P('7.6 WebAssembly versus a process or container', h2),
  P('A natural objection is to run the cold path in a separate process. We measured it. Inference crosses the '
    'sandbox-host boundary about 7.9 times per generated token, because the compute graph is cached after the first token '
    'and later tokens send only a small recompute request and a few tensor transfers. One crossing costs 1.7 ns '
    'in-process versus 8.7 to 21 us across a process boundary (pipe, Unix socket or TCP loopback), so a separate-process '
    'split would add 0.07 to 0.17 ms per token, under about 1.3\\%. On per-token overhead, in-process WebAssembly and a '
    'separate process are close.'),
  table([['Isolation unit','Fixed mem','Create one'],['WebAssembly instance','~0.01 MB','0.020 ms'],
         ['Separate process (fork)','~5 MB','0.64 ms'],['Container (docker, warm)','tens of MB','514 ms']],
        [COLW-104,52,52],align={1:'RIGHT',2:'RIGHT'}),
  P('Table 5: Fixed per-sandbox cost. The marginal tenant is one guest instance; weights and kernels are shared.', cap),
  P('The case for WebAssembly is instead density, instantiation and portability. An empty WebAssembly sandbox adds about '
    '10 kB of real host memory, measured as the host\'s resident-set growth while holding 50 and 200 live instances; a '
    'separate process costs on the order of megabytes even when idle and is created 32x slower, and a container is four '
    'orders of magnitude slower to start (Table 5). For a server holding many idle or suspended tenant sessions, '
    'WebAssembly packs orders of magnitude more per gigabyte. We are candid about two things: when a tenant is actively '
    'generating, its working set is tens of megabytes regardless of mechanism, so the advantage is in the per-sandbox '
    'floor and startup, not the active footprint; and for a single-tenant desktop application a process split is a '
    'legitimate alternative, and the only comparable prior attempt is process-based. One .wasm also runs on every '
    'operating system and architecture, where a native parser process must be built per platform and sandboxed with a '
    'different mechanism on each (seccomp and namespaces on Linux, sandbox profiles on macOS). WebAssembly wins for '
    'multi-tenant density, cross-platform deployment, and a uniform in-process capability model.'),
  P('7.7\u2002Why the kernels stay native', h2),
  P('The design keeps the tensor kernels native rather than sandboxing them too. To quantify why, we compiled the entire '
    'engine, kernels included with 128-bit SIMD, to WebAssembly and ran inference standalone. All three configurations '
    'are single-thread for fairness; the split and native share the same kernels.'),
  table([['Config (1 thread)','0.5B','1.5B'],['Native generation (tok/s)','29.4','14.7'],
         ['Split, ours (tok/s)','29.0','14.0'],['Whole engine in Wasm (tok/s)','12.7','3.9'],
         ['Whole-Wasm gen. slowdown','2.3x','3.8x'],['Whole-Wasm prompt slowdown','4.4x','6.4x']],
        [COLW-80,40,40],align={1:'RIGHT',2:'RIGHT'}),
  P('Table 6: The split tracks native; sandboxing the kernels too costs 2.3-3.8x on generation and 4.4-6.4x on the '
    'compute-bound prompt.', cap),
  P('The split stays within a few percent of native, while putting the kernels in WebAssembly costs 2.3 to 3.8x on '
    'generation and 4.4 to 6.4x on the compute-bound prompt, with the gap widening on the larger, more compute-bound '
    'model. This is the quantitative reason to sandbox only the cold path. The whole-Wasm figures are a lower bound, since '
    'multi-threaded native would widen the gap.')]
story+=[P('8 Limitations and Future Work', h1),
  P('The results are from a single machine. The checker covers the graph interface; the host\'s other commands (buffer '
    'allocation, tensor reads and writes) still rely on the engine\'s existing checks, and raw host addresses still reach '
    'the guest inside the reused client path (R1, R8). The containment of parser faults is argued from architecture and a '
    'self-test rather than demonstrated with a working end-to-end case, because the modern engine\'s defense-in-depth '
    'backstops single-guard re-injection and we decline to weaponize the defects. A full concurrent multi-tenant server is implemented only as a microbenchmark (Section 7.6); building it out is the natural next step. The 3B '
    'prompt-speed regression is unexplained. The WebAssembly runtime is itself in the trusted base and has had escape '
    'advisories; shrinking and hardening that base, and mapping weights to cut load time and memory, are the main '
    'engineering tasks ahead.', body0)]
story+=[P('9 Related Work', h1),
  P('<b>Library sandboxing in WebAssembly.</b> RLBox retrofits fine-grain isolation into Firefox by compiling risky '
    'libraries to WebAssembly and tainting data that crosses back [2]; Gobi argues WebAssembly is a practical basis for '
    'library sandboxing with lower IPC overhead than process isolation [3]. This is our mechanism. We contribute its '
    'application to an inference engine on the cold-path side, and a checked tensor-graph interface in place of a '
    'data-taint boundary.', body0),
  P('<b>Inference under WebAssembly.</b> wasi-nn exposes host ML backends to Wasm modules [7]; LlamaEdge and Spin run the '
    'engine on the host; WebLLM runs a whole engine in the browser over WebGPU [5]; Pie runs user control programs in Wasm '
    'that drive a host-side GPU engine [6]. Each keeps the parser trusted and places only compute or control in, or '
    'behind, the sandbox, the inverse of our split.'),
  P('<b>Isolating the parser, and untrusted models.</b> The closest attempt we found is an unmerged community pull '
    'request that parses the model in a separate process [8]; it shares our intent but is process-based, Linux-only, and '
    'neither a system nor an evaluation. Upstream guidance and practitioners recommend a container, which Section 7.6 '
    'shows costs about 514 ms per instance. Faasm [1] shows Wasm fault isolation with shared-memory snapshots for '
    'serverless functions, a related non-ML setting.')]
story+=[P('10 Conclusion', h1),
  P('The dangerous part of a local inference engine is not the part that does the work. By confining model parsing, '
    'tokenization and graph construction in WebAssembly and trusting only the tensor kernels behind a checked graph '
    'interface, a prototype on llama.cpp preserves exact output and near-native speed, confines the engine\'s recurring '
    'parser faults by construction, and reduces 827 unsafe outcomes on its new interface to zero. The mechanism is not '
    'new; its application to an inference engine, the tensor-graph interface it must secure, and the honest accounting of '
    'where WebAssembly helps are.', body0)]
story+=[P('References', h1)]
refs=['S. Shillaker and P. Pietzuch. Faasm: Lightweight Isolation for Efficient Stateful Serverless Computing. USENIX ATC, 2020.',
 'S. Narayan, C. Disselkoen, et al. Retrofitting Fine Grain Isolation in the Firefox Renderer. USENIX Security, 2020.',
 'A. Hall and U. Ramachandran. Gobi: WebAssembly as a Practical Path to Library Sandboxing. arXiv:1912.02285, 2019.',
 'ggml-org. llama.cpp security advisories (GHSA-vgg9-87g3-85w8, GHSA-7rxv-5jhh-j6xx, GHSA-3p4r-fq3f-q74v, and others), 2024–2026.',
 'C. Ruan, Y. Mei, et al. WebLLM: A High-Performance In-Browser LLM Inference Engine. arXiv:2412.15803, 2024.',
 'Pie: Programmable LLM Serving with WebAssembly Inferlets. SOSP, 2025.',
 'WebAssembly CG. wasi-nn: a neural-network API for WASI. github.com/WebAssembly/wasi-nn.',
 'Yog-Sotho. LiSa-LLM PR #4: isolate model parsing in a sandboxed worker process. GitHub, 2026.',
 'Exploring and Exploiting the Resource Isolation Attack Surface of WebAssembly Containers. arXiv:2509.11242, 2026.',
 'S. Narayan et al. Segue and ColorGuard: scaling in-process WebAssembly isolation. 2025.']
for i,r in enumerate(refs,1): story.append(Paragraph(f'[{i}] {r}', ref))
def footer(c,d):
    c.saveState(); c.setFont('T',8); c.setFillColor(MUTE); c.drawCentredString(PW/2,30,str(d.page)); c.restoreState()
banner=Frame(MARGIN,PH-MARGIN-ABS_H,PW-2*MARGIN,ABS_H,0,0,0,0,id='banner')
l1=Frame(MARGIN,MARGIN,COLW,PH-2*MARGIN-ABS_H-6,0,0,0,0,id='l1'); r1=Frame(MARGIN+COLW+GAP,MARGIN,COLW,PH-2*MARGIN-ABS_H-6,0,0,0,0,id='r1')
l=Frame(MARGIN,MARGIN,COLW,PH-2*MARGIN,0,0,0,0,id='l'); r=Frame(MARGIN+COLW+GAP,MARGIN,COLW,PH-2*MARGIN,0,0,0,0,id='r')
doc=BaseDocTemplate(str(R/'paper/paper.pdf'),pagesize=letter,title='Sandboxing the Cold Path')
doc.addPageTemplates([PageTemplate(id='first',frames=[banner,l1,r1],onPage=footer),PageTemplate(id='rest',frames=[l,r],onPage=footer)])
story.insert(0,NextPageTemplate('rest'))
doc.build(story)
print('done', R/'paper/paper.pdf')
