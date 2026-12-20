#!/usr/bin/env python3
"""Render the research paper to a single-column PDF. Result numbers are read from eval/*summary.json so they stay
accurate; the prose is written here. Honest throughout: states where a process sandbox is competitive and where the
containment claim rests on architecture rather than a staged exploit."""
import json, pathlib
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

R = pathlib.Path(__file__).resolve().parents[1]
S = json.load(open(R / 'eval/suite1_summary.json'))
F = json.load(open(R / 'eval/fuzz2_summary.json'))

FP = '/usr/share/fonts/liberation/Liberation'
for n, f in [('Serif', 'Serif-Regular'), ('Serif-B', 'Serif-Bold'), ('Serif-I', 'Serif-Italic'), ('Serif-BI', 'Serif-BoldItalic'),
             ('Sans', 'Sans-Regular'), ('Sans-B', 'Sans-Bold'), ('Mono', 'Mono-Regular')]:
    pdfmetrics.registerFont(TTFont(n, FP + f + '.ttf'))
pdfmetrics.registerFontFamily('Serif', normal='Serif', bold='Serif-B', italic='Serif-I', boldItalic='Serif-BI')

INK = colors.HexColor('#111111'); MUTE = colors.HexColor('#555555'); RULE = colors.HexColor('#cccccc')
WIDTH = A4[0] - 40 * mm

body = ParagraphStyle('b', fontName='Serif', fontSize=9.6, leading=13.2, textColor=INK, spaceAfter=5, alignment=4, firstLineIndent=10)
body0 = ParagraphStyle('b0', parent=body, firstLineIndent=0)
h1 = ParagraphStyle('h1', fontName='Sans-B', fontSize=11, leading=14, textColor=INK, spaceBefore=10, spaceAfter=4, keepWithNext=1)
h2 = ParagraphStyle('h2', fontName='Sans-B', fontSize=9.8, leading=12.5, textColor=INK, spaceBefore=6, spaceAfter=3, keepWithNext=1)
title = ParagraphStyle('t', fontName='Serif-B', fontSize=17, leading=20, textColor=INK, alignment=1, spaceAfter=4)
authors = ParagraphStyle('au', fontName='Serif', fontSize=10.5, leading=14, textColor=INK, alignment=1, spaceAfter=2)
abs_s = ParagraphStyle('abs', fontName='Serif', fontSize=9.3, leading=12.6, textColor=INK, alignment=4, leftIndent=14, rightIndent=14)
cap = ParagraphStyle('c', fontName='Serif', fontSize=8.3, leading=11, textColor=MUTE, spaceBefore=2, spaceAfter=9, alignment=1)
cell = ParagraphStyle('cell', fontName='Serif', fontSize=8.6, leading=11, textColor=INK)
head = ParagraphStyle('hd', fontName='Sans-B', fontSize=8.3, leading=10.5, textColor=INK)
ref = ParagraphStyle('ref', fontName='Serif', fontSize=8.4, leading=11, textColor=INK, spaceAfter=2, leftIndent=12, firstLineIndent=-12)


def P(t, s=body): return Paragraph(t, s)
def code(t): return f'<font name="Mono" size="8.6">{t}</font>'


def table(rows, widths, align=None):
    data = [[P(c, head) for c in rows[0]]] + [[P(str(c), cell) for c in r] for r in rows[1:]]
    t = Table(data, colWidths=widths, repeatRows=1)
    st = [('LINEABOVE', (0, 0), (-1, 0), .8, INK), ('LINEBELOW', (0, 0), (-1, 0), .4, INK), ('LINEBELOW', (0, -1), (-1, -1), .8, INK),
          ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('TOPPADDING', (0, 0), (-1, -1), 2.5), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
          ('LEFTPADDING', (0, 0), (-1, -1), 3), ('RIGHTPADDING', (0, 0), (-1, -1), 3)]
    if align:
        for col, a in align.items():
            st.append(('ALIGN', (col, 0), (col, -1), a))
    t.setStyle(TableStyle(st))
    return t


def figure(path, w_mm, caption):
    w, h = ImageReader(str(path)).getSize()
    width = w_mm * mm
    return KeepTogether([Image(str(path), width=width, height=width * h / w, hAlign='CENTER'), P(caption, cap)])


def g(k): return S[k]
def pct(k): d = S[k]['split_vs_native_same_gen']; return f"{d['pct']:+.1f}\\% ({d['lo']:+.1f} to {d['hi']:+.1f})"


st = []
st += [Spacer(1, 4), P('Sandboxing the Cold Path: Confining Untrusted Model Files in Local LLM Inference', title),
       P('Anonymous submission &nbsp;&middot;&nbsp; preprint, December 2026', authors), Spacer(1, 6)]

# Abstract
st += [P('<b>Abstract</b>', ParagraphStyle('ab', parent=abs_s, fontName='Sans-B', alignment=1, spaceAfter=3)),
       P('Desktop and edge applications increasingly run large language models locally through a shared engine, llama.cpp, '
         'which loads model files downloaded from public hubs with the full privileges of the user. The code that parses '
         'these files has a steady record of memory-safety vulnerabilities, and the engine\'s own policy advises users to '
         'sandbox untrusted models. We observe that the vulnerable code is disjoint from the code that does the work: of '
         'llama.cpp\'s 13 published security advisories, 8 are in model parsing, vocabulary and tokenization, 4 in an '
         'experimental remote-compute interface, and none in the tensor maths kernels, which consume essentially all of the '
         'run time. We exploit this to split the engine. Model parsing, tokenization, sampling and compute-graph '
         'construction run inside a WebAssembly sandbox; only the tensor kernels and a small graph checker remain trusted. '
         'A prototype on llama.cpp and Wasmtime is output-identical to the unmodified engine across seven models from five '
         'families, generates text within about 2\\% of native speed, and keeps the sandbox near 100 MB regardless of model '
         'size. Fuzzing the sandbox-to-host interface, the one surface the design newly exposes, produces 827 host crashes '
         'or memory errors in 5,400 malformed graphs without the checker and 0 with it. We are candid about scope: a '
         'separate-process split is within about 1.3\\% on per-token overhead, so the case for WebAssembly rests on '
         'instantiation speed (0.02 ms versus 0.64 ms for a process and 514 ms for a container) and on portability and '
         'uniform isolation, not on raw speed.', abs_s), Spacer(1, 6)]

# 1 Introduction
st += [P('1&nbsp;&nbsp;Introduction', h1),
       P('Running a language model locally no longer requires expertise. Applications such as Ollama, LM Studio and Jan let '
         'a user download a model file and chat with it offline, and all of them embed the same inference engine, '
         'llama.cpp. The model file, in the GGUF format, is not a passive blob: it carries metadata, a vocabulary, a chat '
         'template and tensor descriptors that the engine parses and interprets in C and C++, inside the user\'s own '
         'process and with the user\'s own privileges.', body0),
       P('A model file is therefore untrusted input, and the record bears this out. The GGUF parser, the vocabulary loader '
         'and the tokenizer in llama.cpp have produced memory-safety advisories every year from 2024 through 2026, several '
         'allowing remote code execution from a crafted file, and researchers have found malicious models on public hubs. '
         'The engine\'s security policy states plainly that there is no reliable way to detect a malicious model and that '
         'users should run untrusted models inside a sandbox. In practice almost no one does.'),
       P('The obvious defence, sandboxing the whole engine in WebAssembly, is defeated by performance: the tensor kernels '
         'lose wide vector instructions and hardware acceleration, and prior measurements of in-browser inference report '
         'roughly an order of magnitude slowdown. The systems that do run inference under WebAssembly today, such as '
         'wasi-nn, LlamaEdge and Pie, take the opposite route: they run the engine on the host and place only control logic '
         'in the sandbox, leaving the parser, the part with the bugs, trusted and native.'),
       P('Our starting observation is that the vulnerable code and the expensive code are different code. Figure 1 shows '
         'that none of llama.cpp\'s published advisories is in the maths kernels, while the parser, vocabulary and '
         'tokenizer together are tens of thousands of lines of string-handling that consume almost no run time. This '
         'suggests a split: isolate the model-dependent logic, keep the kernels native and trusted, and secure the narrow '
         'interface between them.'),
       P('<b>Contributions.</b> (1) A measurement of where the vulnerabilities in a production inference engine lie, by '
         'component (Section 2). (2) A design that sandboxes all model-dependent logic in WebAssembly and trusts only the '
         'tensor kernels behind a checked graph interface (Sections 3 and 4). (3) A prototype on llama.cpp and Wasmtime '
         'that is output-identical to the unmodified engine and within about 2\\% of native generation speed (Section 5). '
         '(4) A security evaluation of the interface the design exposes, in which a fuzzer reduces 827 unsafe outcomes to '
         '0, and an honest containment analysis of the parser bugs (Section 5). (5) A measured comparison with '
         'separate-process and container isolation that is candid about where WebAssembly does and does not help '
         '(Section 5.5). We release the code and data.'),
       figure(R / 'paper/figs/advisories.png', 110, 'Figure 1: The 13 published security advisories in llama.cpp by '
              'component. None is in the tensor kernels, which dominate run time. Classified by advisory title.')]

# 2 Background and threat model
st += [P('2&nbsp;&nbsp;Background and Threat Model', h1),
       P('<b>The engine.</b> llama.cpp loads a GGUF file in two stages. A format parser reads the header, key-value '
         'metadata and per-tensor descriptors; a model loader then builds the vocabulary and tokenizer and reads tensor '
         'data. At run time the engine builds a compute graph of tensor operations for each step and executes it on a '
         'backend of hand-written kernels. The parser and loader are where every model-file advisory lies; the kernels, '
         'where the time goes, have none.', body0),
       P('<b>Threat model.</b> The attacker controls the model file and the prompt. Their goal is to run code on the host, '
         'read or modify files, or reach the network. Trusted: the host program, the WebAssembly runtime, the tensor '
         'kernels, the graph checker and the operating system. Out of scope: the content of the model\'s output (a '
         'compromised sandbox still controls the text its model emits), side channels, and denial of service. The '
         'WebAssembly runtime is part of the trusted base and has had sandbox-escape advisories of its own; we claim '
         'confinement relative to that base, not absolute safety.')]

# 3 Design
st += [P('3&nbsp;&nbsp;Design', h1),
       P('The engine is partitioned along the line Figure 1 identifies.', body0),
       P('<b>Guest (sandboxed).</b> GGUF parsing, model metadata, the vocabulary and tokenizer, sampling, KV-cache '
         'bookkeeping and compute-graph construction run inside a WebAssembly module. The guest contains no tensor kernels: '
         'its only compute device is a stub that aborts if asked to compute. Its sole capability is read-only access to the '
         'directory holding the model file.'),
       P('<b>Host (trusted).</b> The host embeds the WebAssembly runtime, owns all tensor memory, runs compute graphs on a '
         'native backend, and opens the model file itself. It exposes a narrow interface to the guest: allocate a buffer, '
         'describe a tensor, submit a graph, read a byte range of the model file into a tensor. Every request is validated '
         'before it acts.'),
       P('<b>Weights never enter the sandbox.</b> Rather than copy weights through the guest, the guest names a byte range '
         'of the model file and the host reads it after checking the range against the file size, the tensor\'s size and '
         'the destination buffer. This also removes the 4 GB address-space limit a 32-bit guest would impose on weights.'),
       P('<b>The graph checker.</b> The compute graph the guest submits is the one structure a compromised guest could use '
         'to reach host memory, so the host re-derives rather than trusts. A census of seven models shows real graphs use '
         '15 of the engine\'s 102 operations; the checker admits only those. For each node it re-computes the canonical '
         'strides, checks the shape and type against the kernel\'s own rules, bounds every tensor against a live '
         'session buffer, validates the values of row-index tensors, and rejects any output that overlaps an input it must '
         'not, or that overwrites an index table before it is read. The check runs before every graph execution, including '
         're-runs of cached graphs, because index values change each token. A rejected graph ends the session cleanly.')]

# 4 Implementation
st += [P('4&nbsp;&nbsp;Implementation', h1),
       P('The prototype builds on llama.cpp (commit 54cde71), wasi-sdk 34 targeting wasm32-wasip1, and Wasmtime 50.0.1. '
         'The guest compiles libllama and ggml to WebAssembly with the CPU kernel backend disabled; two small source '
         'patches adapt file reads to WASI and let the host read tensors from the file. The two halves communicate through '
         'an in-process byte pipe exposed to the guest as four imported functions. The guest module imports 23 functions '
         'in total, 19 standard WASI calls and 4 of ours, and has no network access. The checker is about 340 lines of '
         'C++. Porting surfaced several latent assumptions in the engine\'s own remote-compute code, which assumes both '
         'sides share a pointer size and passes host addresses across the boundary; our interface does neither.', body0)]

# 5 Evaluation
st += [P('5&nbsp;&nbsp;Evaluation', h1),
       P('All measurements are on one laptop (AMD Ryzen 7 5800H, 8 threads, power-saving governor, other applications '
         'closed). We ask: is the output unchanged; what does the split cost in speed and memory; does the checker secure '
         'the interface the design exposes; and does WebAssembly earn its place over simpler isolation.', body0),
       P('5.1&nbsp;&nbsp;Correctness', h2),
       P('With the unmodified engine\'s CPU weight-repacking disabled so both run identical kernels, the output logits '
         'after the prompt are equal to six decimal places on all seven models (Qwen2.5 0.5B/1.5B/3B, SmolLM2 360M, '
         'Gemma 3 1B, Llama 3.2 1B, Phi-3.5 mini), and greedy generations are identical token for token. The split does '
         'not change the computation.', body0),
       P('5.2&nbsp;&nbsp;Generation speed', h2),
       table([['Model', 'Native tok/s', 'Split tok/s', 'Change (95\\% interval)'],
              ['Qwen2.5 0.5B', f"{g('0.5b@8')['native_same']['gen']:.1f}", f"{g('0.5b@8')['split']['gen']:.1f}", pct('0.5b@8')],
              ['Qwen2.5 1.5B', f"{g('1.5b@8')['native_same']['gen']:.1f}", f"{g('1.5b@8')['split']['gen']:.1f}", pct('1.5b@8')],
              ['Qwen2.5 3B', f"{g('3b@8')['native_same']['gen']:.1f}", f"{g('3b@8')['split']['gen']:.1f}", pct('3b@8')]],
             [34 * mm, 26 * mm, 24 * mm, WIDTH - 84 * mm]),
       Spacer(1, 3),
       P('Over 12 alternating runs per model, generation speed is within about 2\\% of the unmodified engine using the same '
         'kernels; the intervals for the two larger models include zero. Prompt processing was within noise except on the '
         '3B model, where the split was 15.9\\% slower for a reason we have not yet isolated and therefore do not claim. '
         'Loading is slower (the host currently copies weights rather than mapping the file), which we address in future '
         'work.'),
       P('5.3&nbsp;&nbsp;Memory', h2),
       P('The sandbox uses 85, 95 and 110 MB for the 0.5B, 1.5B and 3B models, a flat cost because weights never enter it, '
         'against a model-size span of 0.5 to 2.1 GB. Peak resident memory is about 200 MB above the unmodified engine '
         'with the same kernels. This is a cost of isolation, not a saving; mapping weights on the host would reduce it.'),
       P('5.4&nbsp;&nbsp;Security of the interface', h2),
       P('The graph the guest submits is the surface the design newly exposes. We replay each real graph thousands of times '
         'with one field of one tensor descriptor mutated, each mutant in its own process under AddressSanitizer, with the '
         'checker enabled and disabled.'),
       figure(R / 'paper/figs/fuzz.png', 105, 'Figure 2: Unsafe outcomes (host crash or memory error) across '
              f"{F['nocheck']['total']:,} malformed graphs, with and without the checker. Same seeded mutations."),
       P(f"Without the checker, {F['nocheck']['outcomes'].get('abort',0)} malformed graphs crashed the host and "
         f"{F['nocheck']['outcomes'].get('memory-error',0)} caused a detected memory error, "
         f"{F['nocheck']['unsafe']} of {F['nocheck']['total']:,} in total. With the checker, {F['check']['unsafe']} of "
         f"{F['check']['total']:,} were unsafe. The fuzzer also found, and we fixed, six flaws in earlier versions of the "
         "checker itself (unbounded recursion on cyclic graphs; an out-of-range table read; and four malformed graphs that "
         "slipped through); the figures are the fixed checker. The check costs roughly 0.2 to 0.5 ms per token."),
       P('<b>The parser bugs.</b> The model-file advisories live in code that, in the split engine, runs inside the '
         'sandbox, whose memory model makes host memory unaddressable from guest code. We studied containment by '
         're-injecting five families of bug from their public fixes and running crafted inputs in each configuration. We '
         'report an honest negative: the modern engine has defense-in-depth, so removing the single guard each advisory '
         'added does not reproduce corruption through the normal load path, because the loader\'s own file-bounds check '
         'backstops it. All crafted inputs ended handled in every configuration; the host was never corrupted in the split '
         'case, but neither was the vulnerable native engine. Reaching real corruption would require defeating every '
         'layered check at once, a full working exploit, which we deliberately do not build. Containment of parser faults '
         'therefore rests on the WebAssembly isolation model and on a benign access self-test (from inside the sandbox, '
         'only the model folder is reachable, read-only; 8 of 8 escape attempts denied), not on a staged native crash.'),
       P('5.5&nbsp;&nbsp;Why WebAssembly, and not a process or container', h2),
       P('A reviewer will ask why not run the parser in a separate process. We measured it, and are candid: for this '
         'workload a process split is competitive on speed. Inference crosses the boundary about 7.9 times per token, '
         'because the compute graph is cached after the first token. One crossing costs 1.7 ns in-process versus 8.7 to '
         '21 us across a process, so a process split would add 0.07 to 0.17 ms per token, under about 1.3\\%. The case for '
         'WebAssembly is instead instantiation and portability.'),
       table([['Isolation unit', 'Create one instance', 'Relative'],
              ['WebAssembly instance (precompiled)', '0.020 ms', '1x'],
              ['Separate process (fork+exec)', '0.64 ms', '32x'],
              ['Container (docker run, warm)', '514 ms', '~25,000x']],
             [58 * mm, 34 * mm, WIDTH - 92 * mm], align={2: 'RIGHT'}),
       Spacer(1, 3),
       P('A WebAssembly instance is created 32 times faster than a process and four orders of magnitude faster than a '
         'container, after a one-time, cacheable compilation. One .wasm also runs on every operating system and '
         'architecture, where a native parser process must be built per platform and sandboxed with a different mechanism '
         'on each (seccomp and namespaces on Linux, sandbox profiles on macOS). For a single-tenant desktop application a '
         'process split is a legitimate alternative; WebAssembly wins for multi-tenant density, for cross-platform '
         'deployment, and for a uniform, in-process capability model.')]

# 6 Related work
st += [P('6&nbsp;&nbsp;Related Work', h1),
       P('<b>Library sandboxing in WebAssembly.</b> RLBox retrofits fine-grain isolation into Firefox by compiling risky '
         'libraries to WebAssembly and tainting data that crosses back; Gobi argues WebAssembly is a practical basis for '
         'library sandboxing with lower IPC overhead than process isolation. This is our mechanism. We contribute its '
         'application to an inference engine on the parser side, and a checked tensor-graph interface rather than a '
         'data-taint boundary.', body0),
       P('<b>Inference in WebAssembly.</b> wasi-nn exposes host ML backends to Wasm modules; LlamaEdge and Spin run the '
         'engine on the host; WebLLM runs a whole engine in the browser over WebGPU; Pie runs user control programs in '
         'Wasm that drive a host-side GPU engine. Every one of these keeps the parser trusted and places only compute or '
         'control in, or behind, the sandbox, the opposite of our split.'),
       P('<b>Isolating the parser.</b> The closest attempt we found is an unmerged community pull request that parses the '
         'model in a separate process. It shares our intent but is process-based, Linux-only, and neither a system nor an '
         'evaluation. Upstream guidance and practitioner writeups recommend running the loader in a container, which '
         'Section 5.5 shows costs about 514 ms per instance.')]

# 7 Limitations
st += [P('7&nbsp;&nbsp;Limitations and Future Work', h1),
       P('The results are from a single machine. The checker covers the graph interface; the host\'s other commands '
         '(buffer allocation, tensor reads and writes) still use the engine\'s existing checks, and host addresses still '
         'reach the guest inside the reused client code, which a final interface should replace with opaque handles. The '
         'containment of parser faults is argued from architecture rather than demonstrated with a working exploit. We '
         'have not measured the whole-engine-in-WebAssembly baseline that would quantify why the kernels cannot simply be '
         'sandboxed too, nor multi-tenant density, which is the strongest case for the approach. The 3B prompt-speed '
         'regression is unexplained. These are the next steps.', body0)]

# 8 Conclusion
st += [P('8&nbsp;&nbsp;Conclusion', h1),
       P('The dangerous part of a local inference engine is not the part that does the work. By sandboxing model parsing, '
         'tokenization and graph construction in WebAssembly and trusting only the tensor kernels behind a checked graph '
         'interface, a prototype on llama.cpp preserves exact output and near-native speed, confines the engine\'s '
         'recurring parser faults by construction, and reduces 827 unsafe outcomes on its new interface to zero. The '
         'mechanism is not new; its application to an inference engine, the interface it must secure, and the honest '
         'accounting of where WebAssembly helps are.', body0)]

# References (selected, honest subset)
st += [P('References', h1)]
refs = [
    'J. Shillaker and P. Pietzuch. Faasm: Lightweight Isolation for Efficient Stateful Serverless Computing. USENIX ATC, 2020.',
    'S. Narayan et al. Retrofitting Fine Grain Isolation in the Firefox Renderer (RLBox). USENIX Security, 2020.',
    'A. Hall and U. Ramachandran. Gobi: WebAssembly as a Practical Path to Library Sandboxing. arXiv:1912.02285, 2019.',
    'ggml-org. llama.cpp security advisories (GHSA-vgg9-87g3-85w8, GHSA-7rxv-5jhh-j6xx, GHSA-3p4r-fq3f-q74v and others), 2024-2026.',
    'C. Ruan et al. WebLLM: A High-Performance In-Browser LLM Inference Engine. arXiv:2412.15803, 2024.',
    'Pie: Programmable LLM Serving with WebAssembly Inferlets. SOSP, 2025.',
    'WebAssembly Community Group. wasi-nn: a neural-network API for WASI. github.com/WebAssembly/wasi-nn.',
    'Yog-Sotho. LiSa-LLM PR #4: isolate model parsing in a sandboxed worker process. GitHub, 2026.',
]
for i, r in enumerate(refs, 1):
    st.append(Paragraph(f'[{i}] {r}', ref))


def footer(c, doc):
    c.saveState(); c.setFont('Serif', 8); c.setFillColor(MUTE)
    c.drawCentredString(A4[0] / 2, 12 * mm, str(doc.page)); c.restoreState()


out = R / 'paper/paper.pdf'
SimpleDocTemplate(str(out), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
                  title='Sandboxing the Cold Path', author='').build(st, onFirstPage=footer, onLaterPages=footer)
print(out)
