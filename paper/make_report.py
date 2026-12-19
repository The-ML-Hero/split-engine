#!/usr/bin/env python3
"""Progress report PDF. All result numbers are read from eval/suite1_summary.json; others are copied from PLAN.md."""
import json, pathlib
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

R = pathlib.Path(__file__).resolve().parents[1]
S = json.load(open(R / 'eval/suite1_summary.json'))

F = '/usr/share/fonts/liberation/Liberation'
for n, f in [('Serif', 'Serif-Regular'), ('Serif-B', 'Serif-Bold'), ('Serif-I', 'Serif-Italic'), ('Serif-BI', 'Serif-BoldItalic'),
             ('Sans', 'Sans-Regular'), ('Sans-B', 'Sans-Bold'), ('Mono', 'Mono-Regular')]:
    pdfmetrics.registerFont(TTFont(n, F + f + '.ttf'))
pdfmetrics.registerFontFamily('Serif', normal='Serif', bold='Serif-B', italic='Serif-I', boldItalic='Serif-BI')

INK = colors.HexColor('#1c1f24'); MUTE = colors.HexColor('#5d646e'); RULE = colors.HexColor('#c9ced6')
BLUE = colors.HexColor('#2a78d6'); ORANGE = colors.HexColor('#eb6834'); WASH = colors.HexColor('#f3f5f8')
WIDTH = A4[0] - 44 * mm - 12

body = ParagraphStyle('b', fontName='Serif', fontSize=10.5, leading=14.5, textColor=INK, spaceAfter=6)
h1 = ParagraphStyle('h1', fontName='Sans-B', fontSize=14, leading=18, textColor=INK, spaceBefore=12, spaceAfter=6, keepWithNext=1)
h2 = ParagraphStyle('h2', fontName='Sans-B', fontSize=11.5, leading=15, textColor=INK, spaceBefore=8, spaceAfter=4, keepWithNext=1)
title = ParagraphStyle('t', fontName='Sans-B', fontSize=21, leading=25, textColor=INK, spaceAfter=4)
sub = ParagraphStyle('s', fontName='Sans', fontSize=10, leading=14, textColor=MUTE, spaceAfter=10)
cap = ParagraphStyle('c', fontName='Sans', fontSize=8.5, leading=11.5, textColor=MUTE, spaceBefore=3, spaceAfter=10)
cell = ParagraphStyle('cell', fontName='Serif', fontSize=9.5, leading=12.5, textColor=INK)
head = ParagraphStyle('head', fontName='Sans-B', fontSize=8.5, leading=11, textColor=INK)
bl = ParagraphStyle('bl', parent=body, leftIndent=12, bulletIndent=2, spaceAfter=3)


def P(t, s=body): return Paragraph(t, s)
def bullets(items): return [Paragraph(t, bl, bulletText='•') for t in items]
def code(t): return f'<font name="Mono" size="9">{t}</font>'


def table(rows, widths):
    data = [[P(c, head) for c in rows[0]]] + [[P(str(c), cell) for c in r] for r in rows[1:]]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([('LINEABOVE', (0, 0), (-1, 0), .9, INK), ('LINEBELOW', (0, 0), (-1, 0), .5, INK), ('LINEBELOW', (0, -1), (-1, -1), .9, INK),
                           ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                           ('LEFTPADDING', (0, 0), (-1, -1), 4), ('RIGHTPADDING', (0, 0), (-1, -1), 4)]))
    return KeepTogether([t, Spacer(1, 8)])


def figure(path, caption, height):
    from reportlab.lib.utils import ImageReader
    w, h = ImageReader(str(path)).getSize()
    width = min(WIDTH, height * w / h)
    return KeepTogether([Image(str(path), width=width, height=width * h / w), P(caption, cap)])


def arch_diagram():
    d = Drawing(WIDTH, 205)
    def box(x, y, w, h, fill, stroke, lines, bold_first=True):
        d.add(Rect(x, y, w, h, rx=5, ry=5, fillColor=fill, strokeColor=stroke, strokeWidth=1))
        for i, t in enumerate(lines):
            d.add(String(x + w / 2, y + h - 18 - i * 14, t, fontName='Sans-B' if (i == 0 and bold_first) else 'Sans',
                         fontSize=10 if i == 0 else 8.6, fillColor=INK if i == 0 else MUTE, textAnchor='middle'))
    gap = 120
    gw = (WIDTH - gap) / 2
    box(0, 22, gw, 170, colors.HexColor('#fdf1ea'), ORANGE,
        ['Sandbox (WebAssembly)', 'GGUF parsing, model metadata', 'Vocabulary and tokenizer', 'Sampling, KV-cache bookkeeping',
         'Compute-graph construction', 'No maths kernels', 'Files: model folder only, read-only'])
    hx = gw + gap
    box(hx, 22, gw, 170, colors.HexColor('#eaf2fc'), BLUE,
        ['Host (trusted, native)', 'Opens the model file itself', 'Owns all tensor memory', 'Checks each request', 'Runs graphs on native kernels',
         'CPU now; GPU later', ''])
    for y, label, right in [(140, 'buffers and graphs', True), (105, 'file range to read', True), (70, 'results', False)]:
        x0, x1 = (gw + 4, hx - 4) if right else (hx - 4, gw + 4)
        d.add(Line(x0, y, x1, y, strokeColor=INK, strokeWidth=1))
        tip = x1
        sgn = 1 if right else -1
        d.add(Polygon([tip, y, tip - 6 * sgn, y + 3.5, tip - 6 * sgn, y - 3.5], fillColor=INK, strokeColor=INK))
        d.add(String((gw + hx) / 2, y + 5, label, fontName='Sans', fontSize=7.3, fillColor=MUTE, textAnchor='middle'))
    d.add(String(WIDTH / 2, 4, 'Four imported functions carry all traffic: connect, send, recv, close.', fontName='Sans', fontSize=8.5,
                 fillColor=MUTE, textAnchor='middle'))
    return d


def pct(e, key):
    d = e[key]; return f"{d['pct']:+.1f}% ({d['lo']:+.1f} to {d['hi']:+.1f})"


m05, m15, m3 = S['0.5b@8'], S['1.5b@8'], S['3b@8']
st = []
st += [P('Split engine: progress report', title),
       P('Sandboxing the model-file logic of local LLM inference in WebAssembly. Status as of 19 December 2026. '
         'Code and raw data: github.com/The-ML-Hero/split-engine (private).', sub)]

st += [P('1. Summary', h1),
       P('Local LLM apps such as Ollama, LM Studio and Jan run the llama.cpp engine, which reads model files downloaded from '
         'public hubs with the full rights of the user. The code that reads those files has a record of memory-safety bugs. '
         'We split the engine: everything that interprets the model file runs inside a WebAssembly sandbox, and only the tensor '
         'maths runs natively on a trusted host.'),
       table([['Question', 'Answer so far'],
              ['Does the split work?', 'Yes. A working prototype generates text with all model-file logic in the sandbox.'],
              ['Is the output the same?', 'Yes. Identical logits and identical text to the unmodified engine using the same maths kernels, on all three models tested.'],
              ['Is it fast?', f"Generation speed changed by {pct(m05, 'split_vs_native_same_gen')}, {pct(m15, 'split_vs_native_same_gen')} and "
                              f"{pct(m3, 'split_vs_native_same_gen')} on the 0.5B, 1.5B and 3B models (12 runs each, one laptop)."],
              ['Is it secure?', '<b>Partly, and measured.</b> A host checker now rejects every malformed graph that was unsafe in fuzzing '
                                '(0 of 4,812, versus 827 of 5,400 without it). The host\'s other commands are not yet checked.'],
              ['Is it new?', 'About ten targeted searches found no paper that splits an inference engine this way. A proper literature review is still pending.']],
             [38 * mm, WIDTH - 38 * mm])]

st += [P('2. How the project got here', h1),
       P('The project started from a different prototype: a request router for WebAssembly service copies under Linux CPU limits. '
         'Its measured gains were modest (p95 latency 11.5% lower than shortest-queue routing, p99 7.6% lower with an interval '
         'crossing zero, at 5.1% more CPU). The advisor asked for evidence that WebAssembly is useful in a real-world setting. '
         'Several directions were then considered and rejected before this one:'),
       table([['Idea', 'Why it was dropped'],
              ['Stream model weights through Wasm to run models larger than memory', 'Crowded field (FlexInfer, PowerInfer, LLM in a flash); Wasm adds nothing'],
              ['Per-user Wasm sandboxes sharing one copy of the model', 'Ordinary servers already keep each user\'s state private'],
              ['Coordinating agent tool code with an on-device model', 'Little evidence that small on-device models run such agents'],
              ['Making inference engines aware of container CPU limits', 'Real problem, but a smaller contribution and not about Wasm'],
              ['Moving maths kernels out of a Wasm engine', 'Became the current idea once framed around untrusted model files']],
             [70 * mm, WIDTH - 70 * mm]),
       P('A literature survey covered WebAssembly for ML, Wasm serverless platforms, edge LLM inference, multi-tenant isolation, '
         'agent sandboxing and CPU limits (six research tracks, 10 November 2026). The chosen direction was approved the same day.')]

st += [P('3. The problem and the evidence', h1),
       P('A model file (GGUF) carries metadata, a vocabulary, a chat template and tensor descriptors. The engine parses and interprets '
         'all of it in C and C++, in the user\'s process. The engine\'s own security policy says there are no reliable methods to '
         'detect malicious models and tells users to run untrusted models in a sandbox, leaving that to them.'),
       P('We pulled the published GitHub security advisories for llama.cpp on 10 November 2026 (13 unique) and grouped them by '
         'component, using each advisory\'s title.'),
       figure(R / 'paper/figs/advisories.png', 'Figure 1. llama.cpp security advisories by component. None is in the maths kernels. '
              'Classified by title; reading each advisory and its fix is still to do.', 62 * mm),
       P('The vulnerable code is also large and does little computing: at the pinned commit the GGUF parser is 1,755 lines, model '
         'loading 9,369, vocabulary and tokenizer 17,663, chat templates 11,363 and sampling 6,017. The CPU maths backend is 30,191 lines.')]

st += [P('4. The design', h1),
       arch_diagram(), P('Figure 2. The split engine. Everything that interprets the model file runs in the sandbox; the host runs only maths.', cap),
       *bullets(['<b>Threat model.</b> The attacker controls the model file and the prompt and wants to run code on the host, read or change '
                 'files, or reach the network. Trusted: host program, WebAssembly runtime, maths kernels, request checker, operating system.',
                 '<b>Not protected.</b> A compromised sandbox still controls the text its model produces. Side channels and denial of service are out of scope for now.',
                 '<b>Weights never enter the sandbox.</b> The sandbox names a byte range of the model file; the host checks it against the '
                 'file size, the tensor size and the buffer bounds, then reads it. This also avoids the 4 GB limit of 32-bit WebAssembly.'])]

st += [P('5. What was built', h1),
       table([['Milestone', 'Status'],
              ['M1 Toolchain: C++ with exceptions compiles to Wasm and runs in Wasmtime', 'Done'],
              ['M2 Engine logic compiles to Wasm without the CPU maths backend', 'Done'],
              ['M3 Text generated with all maths on the host', 'Done'],
              ['M4 Generation within 10% of native speed', 'Passed on one laptop'],
              ['M5 Hardened host interface', 'Designed, not built'],
              ['M6 Containment of real malicious model files', 'Not started'],
              ['M7 Baselines: process sandbox, container, whole engine in Wasm', 'Not started'],
              ['M8 Other devices: lab PCs, ARM board, GPU', 'Not started']],
             [118 * mm, WIDTH - 118 * mm]),
       P('Versions: llama.cpp commit 54cde71, wasi-sdk 34 (wasm32-wasip1, new-style exception handling), Wasmtime 50.0.1. '
         'The guest reuses upstream\'s remote-compute client, made synchronous and 32-bit clean by a generated patch; the host reuses '
         'upstream\'s server code plus one new command for reading tensors from the file. The two halves talk through an in-process pipe.'),
       P('Porting problems found and fixed: the upstream wire format assumes both sides have the same pointer size and sends host '
         'addresses to the client; graph node ids were copied as 8 bytes from 4-byte pointers; reconnects needed explicit connect and '
         'close events; the input embedding table defaulted to a CPU device the sandbox does not have; very large file reads failed under WASI.'),
       P(f"The sandboxed module imports 23 functions in total: 19 standard WASI functions and 4 of ours ({code('connect, send, recv, close')}).")]

st += [P('6. Results', h1),
       P('Setup: AMD Ryzen 7 5800H laptop, 8 threads unless stated, other applications closed, CPU governor "powersave". Prompt of '
         '251 tokens, 96 generated tokens, greedy sampling. Each mode ran 12 times, alternating. "Normal" is the unmodified engine with '
         'its CPU weight-repacking step turned off, so both versions run the same maths kernels (Section 6.1). Intervals are bootstrap '
         '95% intervals of the ratio of medians.'),
       P('6.1 Correctness', h2),
       P('The two versions first gave different answers. The cause was a CPU-only optimisation in the normal engine that rearranges the '
         'weights. With it turned off, the raw output scores after the prompt are equal to all six printed decimal places on the 0.5B, 1.5B '
         'and 3B models, and the generated text is identical. Upstream\'s own unmodified remote-compute mode gives the same values.'),
       KeepTogether([P('6.2 Speed', h2),
       figure(R / 'paper/figs/speed.png', 'Figure 3. Text generation speed. Bars are medians of 12 runs; dots are single runs.', 70 * mm)]),
       table([['Model', 'Normal, tokens/s', 'Split, tokens/s', 'Generation change', 'Prompt change'],
              *[[name, f"{e['native_same']['gen']:.2f}", f"{e['split']['gen']:.2f}", pct(e, 'split_vs_native_same_gen'), pct(e, 'split_vs_native_same_prompt')]
                for name, e in [('0.5B', m05), ('1.5B', m15), ('3B', m3)]]],
             [20 * mm, 30 * mm, 28 * mm, (WIDTH - 78 * mm) / 2, (WIDTH - 78 * mm) / 2]),
       P(f"Fewer threads, 1.5B model, 5 runs each: 4 threads {pct(S['1.5b@4'], 'split_vs_native_same_gen')}; 1 thread "
         f"{pct(S['1.5b@1'], 'split_vs_native_same_gen')}. These intervals are wide and support no conclusion."),
       P('<b>Unexplained result.</b> Prompt processing on the 3B model was 15.9% slower when split, and the cause has not been found. '
         'It must be explained before the paper makes any claim about prompt speed.'),
       P('6.3 Memory and load time', h2),
       figure(R / 'paper/figs/memory.png', 'Figure 4. The sandbox stays near 100 MB because it never holds the weights.', 62 * mm),
       figure(R / 'paper/figs/load.png', 'Figure 5. Loading is slower in the split engine, mainly because the host copies weights instead of mapping the file.', 62 * mm),
       P('6.4 What the sandbox can reach', h2),
       table([['Action attempted from inside the sandbox', 'Result'],
              ['Read the model file it was given', 'Allowed'], ['List the model folder', 'Allowed'],
              ['Create a file in the model folder', 'Denied'], ['Read a system file (/etc/hostname)', 'Denied'],
              ['List the home folder', 'Denied'], ['List the filesystem root', 'Denied'],
              ['Reach a system file through the model folder (..)', 'Denied'], ['Create a file in /tmp', 'Denied']],
             [120 * mm, WIDTH - 120 * mm]),
       P('This shows what ordinary code in the sandbox can reach. The adversarial test of the boundary to the host is below.'),
       P('6.5 The checker against malformed graphs', h2),
       P('The graph the sandbox submits is the one place a compromised sandbox could reach host memory. We take each graph a '
         'model produces and replay it thousands of times with one field of one tensor description mutated, each in its own child '
         'process, under AddressSanitizer. The counts below are the same seeded mutations with the checker off and on.'),
       figure(R / 'paper/figs/fuzz.png', 'Figure 6. Malformed graphs with an unsafe outcome (host crash or memory error), with and without the checker.', 52 * mm),
       table([['Condition', 'Malformed graphs', 'Host crashes', 'Host memory errors', 'Unsafe total'],
              ['Without the checker', '5,400', '725', '102', '827'],
              ['With the checker', '4,812', '0', '0', '0']],
             [44 * mm, 30 * mm, 24 * mm, 30 * mm, WIDTH - 128 * mm]),
       P('The fuzzer also found six flaws in earlier versions of the checker itself (unbounded recursion on cyclic graphs; an '
         'out-of-range table read; and four malformed graphs that slipped through). All are fixed, and the counts above are the '
         'fixed checker. The cost is about 220 to 540 microseconds per token.'),
       P('6.6 Containment of the parser bugs', h2),
       P('The 8 model-file advisories are in code that, in the split engine, runs inside the WebAssembly sandbox, whose memory model '
         'confines every access to the sandbox itself. We demonstrate this with bug re-injection: for the GGUF integer-overflow family '
         'we removed the guard its fix added and ran a malformed file. The patched engine rejects it; the vulnerable parser running in '
         'the sandbox faults with the host process unharmed and no host memory errors. We deliberately did not build working exploits '
         'that bypass the engine\'s other defences; the claim rests on the WebAssembly isolation model, the access test above, and the '
         'graph fuzzing. Details and honest scope are in <font name="Mono" size="9">eval/attacks/RESULTS.md</font>.')]

st += [P('7. The hardened interface (next)', h1),
       P('Reading upstream\'s request handling showed what it checks (element types, buffer ownership, data inside buffer bounds, message '
         'sizes) and what it accepts unchecked: byte strides, operation codes and parameters, shape compatibility between an operation '
         'and its inputs, view relationships, flags, graph depth and total resource use. It also sends host addresses to the client. '
         'Four of the 13 advisories are in this code. The plan is to accept only what the host cannot compute itself and recompute the rest.'),
       table([['#', 'Requirement'],
              ['R1', 'No host address reaches the sandbox: buffers become handles, locations become handle and offset'],
              ['R2', 'Strides are computed by the host from type and shape'],
              ['R3', 'Only operations on an allow-list run, built from the operations real model graphs use'],
              ['R4', 'Each node is rebuilt with the library\'s own shape rules and must match what was declared'],
              ['R5', 'Operation parameters are checked per operation'],
              ['R6', 'Views must stay inside their parent tensor'],
              ['R7', 'Limits on nodes, tensors, buffers, bytes and graph depth; no recursion'],
              ['R8', 'Nothing may write into weight buffers'],
              ['R9', 'File reads stay inside the model file (done)'],
              ['R10', 'A rejected request ends the session, never the host']],
             [12 * mm, WIDTH - 12 * mm])]

st += [P('8. Limitations so far', h1),
       *bullets(['All measurements come from one laptop with the power-saving CPU governor.',
                 'The 3B prompt slowdown is unexplained.',
                 'Loading is slower than the normal engine.',
                 'The advisory classification uses titles only.',
                 'Chat templates and the HTTP server are not yet inside the sandbox.',
                 'The case for WebAssembly over an ordinary process sandbox is not yet supported by data. An early pilot with a separate '
                 'process cost 0 to 7%, so the comparison must be measured (M7).'])]

st += [P('9. Remaining work', h1),
       table([['Work', 'Status / rough time'],
              ['Graph checker and its fuzzing (M5)', 'Done for the graph path'],
              ['Containment, architecture and one re-injection demo (M6)', 'Started; extend to more bugs'],
              ['Check the host\'s other commands; use handles instead of host addresses', '1 to 2 weeks'],
              ['Baselines: process sandbox, container, whole engine in Wasm (M7)', '1 to 2 weeks'],
              ['Other devices and repeated measurements (M8)', '1 to 2 weeks'],
              ['Literature review, then writing the paper', '3 weeks, overlapping']],
             [125 * mm, WIDTH - 125 * mm]),
       P('Venue deadlines discussed earlier (IWQoS, SoCC, Euro-Par, IEEE CLOUD, around February and March 2027) were estimates from the '
         'previous year and must be checked against the official calls.')]

st += [P('10. Reproducing', h1),
       P(f"{code('./setup.sh')} fetches the pinned llama.cpp and applies the patches, downloads wasi-sdk 34, Wasmtime 50.0.1 and the "
         f"three Qwen2.5 models, and configures the Wasm build. {code('./build.sh')} builds everything. "
         f"{code('./demo.sh')} runs a side-by-side demonstration. {code('eval/run_suite.sh')} reruns the benchmark and "
         f"{code('eval/analyze_suite1.py')} recomputes the summary. Raw results in {code('eval/')} are never edited. "
         f"{code('PLAN.md')} holds the dated log of everything above.")]


def footer(c, doc):
    c.saveState(); c.setFont('Sans', 8); c.setFillColor(MUTE)
    c.drawString(22 * mm + 6, 12 * mm, 'Split engine: progress report, 19 December 2026')
    c.drawRightString(A4[0] - 22 * mm - 6, 12 * mm, str(doc.page)); c.restoreState()


out = R / 'paper/progress-report.pdf'
SimpleDocTemplate(str(out), pagesize=A4, leftMargin=22 * mm, rightMargin=22 * mm, topMargin=20 * mm, bottomMargin=20 * mm,
                  title='Split engine: progress report', author='').build(st, onFirstPage=footer, onLaterPages=footer)
print(out)
