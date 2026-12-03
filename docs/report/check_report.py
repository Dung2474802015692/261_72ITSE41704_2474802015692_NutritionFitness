"""Check a built report against Section 12.2 of the Guidelines.

usage: python check_report.py <Template_Final-Project-Report.docx> <report.docx>

Checks: every template heading and sub-item is present and in order; figures and tables are numbered in order,
captioned, and referred to in the text; every reference in the text has a caption; citations are numbered in
order of first use and match the reference list; no template placeholder is left.
"""
import re
import sys

import docx
from docx.oxml.ns import qn

TEMPLATE, REPORT = sys.argv[1], sys.argv[2]
errors, notes = [], []


def text_of(el):
    return "".join(t.text or "" for t in el.iter(qn("w:t")))


def own_text(p):
    return "".join(t.text or "" for r in p.findall(qn("w:r")) for t in r.findall(qn("w:t")))


rep = docx.Document(REPORT)
body = rep.element.body
blocks = list(body)
style_of = {}
for p in rep.paragraphs:
    style_of[p._p] = p.style.name if p.style is not None else ""

# ---- split the document: contents pages, main text, references
texts = [(el, text_of(el)) for el in blocks]
i_ch1 = next(i for i, (el, t) in enumerate(texts)   # the heading itself, not its entry in the contents
            if t.strip() == "CHAPTER 1: INTRODUCTION" and style_of.get(el) == "Heading 1")
i_refs = max(i for i, (el, t) in enumerate(texts) if t.strip() == "REFERENCES")
main = texts[i_ch1:i_refs]
refs = [t for el, t in texts[i_refs + 1:] if t.strip()]

# ---- 1. template headings and sub-items, in order
tpl = docx.Document(TEMPLATE)
tpl_lines = [p.text.strip() for p in tpl.paragraphs if p.text.strip()]
start = tpl_lines.index("CHAPTER 1: INTRODUCTION")
skip = {"If applicable", "For each function/module:", "Brief overview of each chapter.",
        "If applicable, include supporting documents such as charts, code snippets, reports, or certificates",
        "If any external sources are cited, follow a citation style like APA or IEEE"}
expected = [t for t in tpl_lines[start:] if t not in skip and not re.fullmatch(r"\[\d+\]", t)]
report_text = [t.strip() for el, t in texts]
pos = i_ch1
for item in expected:
    key = item.rstrip(". ").strip()
    found = next((k for k in range(pos, len(report_text)) if report_text[k].startswith(key)
                  or report_text[k].startswith(key.upper())), None)
    if found is None:
        errors.append(f"template item missing or out of order: {item!r}")
    else:
        pos = found
notes.append(f"template items checked: {len(expected)}")

# ---- 2. captions
caps = []
for k, (el, t) in enumerate(texts):
    if el.tag == qn("w:p") and style_of.get(el) in ("Figure Caption", "Table Caption"):
        m = re.match(r"(Figure|Table) ([0-9A-Z]+)\.(\d+)\. \S", t)
        if not m:
            errors.append(f"caption without a number: {t!r}")
            continue
        caps.append((m.group(1), m.group(2), int(m.group(3)), k, t))
seen = {}
for kind, ch, n, k, t in caps:
    prev = seen.get((kind, ch), 0)
    if n != prev + 1:
        errors.append(f"{kind} {ch}.{n} follows {kind} {ch}.{prev}")
    seen[(kind, ch)] = n
    if kind == "Table":
        nxt = blocks[k + 1]
        if nxt.tag != qn("w:tbl"):
            errors.append(f"Table {ch}.{n}: caption is not followed by a table")
    else:
        prv = blocks[k - 1]
        has_picture = prv.find(".//" + qn("w:drawing")) is not None
        is_code = "Consolas" in (prv.xml if hasattr(prv, "xml") else "")
        if not (has_picture or is_code):
            errors.append(f"Figure {ch}.{n}: caption is not below a picture or a code excerpt")
labels = {f"{kind} {ch}.{n}" for kind, ch, n, k, t in caps}
pictures = sum(1 for el, t in main for _ in el.iter(qn("w:drawing")))
notes.append(f"figures {sum(1 for c in caps if c[0] == 'Figure')}, tables {sum(1 for c in caps if c[0] == 'Table')}, "
             f"pictures in the main text {pictures}")

# ---- 3. cross-references
cap_idx = {k for _, _, _, k, _ in caps}
mentioned = set()
for k, (el, t) in enumerate(texts[i_ch1:], start=i_ch1):
    if k in cap_idx:
        continue
    for m in re.finditer(r"\b(Figure|Table) ([0-9A-Z]+\.\d+)", t):
        lab = f"{m.group(1)} {m.group(2)}"
        mentioned.add(lab)
        if lab not in labels:
            errors.append(f"text refers to {lab}, which has no caption")
for lab in sorted(labels - mentioned):
    errors.append(f"{lab} is never referred to in the text")

# ---- 4. citations
first_use = []
for el, t in main:
    for m in re.finditer(r"(?<![\w\]])\[(\d+)\]", t):   # not test ids such as range[0]
        n = int(m.group(1))
        if n not in first_use:
            first_use.append(n)
ref_nums = []
for t in refs:
    m = re.match(r"\[(\d+)\] \S", t)
    if m:
        ref_nums.append(int(m.group(1)))
if ref_nums != list(range(1, len(ref_nums) + 1)):
    errors.append(f"reference list is not numbered 1..n: {ref_nums}")
if first_use != list(range(1, len(first_use) + 1)):
    errors.append(f"citations are not numbered in order of first use: {first_use}")
for n in set(first_use) - set(ref_nums):
    errors.append(f"citation [{n}] has no reference")
for n in set(ref_nums) - set(first_use):
    errors.append(f"reference [{n}] is never cited")
notes.append(f"references {len(ref_nums)}, all cited in order of first use" if not
             [e for e in errors if "citation" in e or "reference" in e] else "references: see errors")

# ---- 5. placeholders left from the template
whole = "\n".join(report_text)
for ph in ("(Your Full Name)", "(Your Project Title)", "PROJECT TITLE", "Student ID: …", "If applicable"):
    if ph in whole:
        errors.append(f"template placeholder left: {ph!r}")
todo = whole.count("[To be completed by the student]")
if todo:
    notes.append(f"{todo} cell(s) in Appendix B still say [To be completed by the student]")

for n in notes:
    print("note:", n)
for e in errors:
    print("ERROR:", e)
print("OK" if not errors else f"{len(errors)} error(s)")
sys.exit(1 if errors else 0)
