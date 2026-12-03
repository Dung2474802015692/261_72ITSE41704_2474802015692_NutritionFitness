"""Build the Final Project Report (DOCX) from the course template.

usage: python build_report.py <Template_Final-Project-Report.docx> <output.docx>

The text of the report is in this file. Figure, table and citation numbers are assigned here, so that captions,
cross-references and the reference list cannot disagree. check_report.py verifies the result.
"""
import copy
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import docx
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH as AL
from docx.enum.text import WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[2]
SRC, OUT = sys.argv[1], sys.argv[2]
TITLE = "Personal Nutrition and Fitness Logging Application (NutriLog)"
NAME, SID = "Nguyễn Dũng", "2474802015692"
DATE = "03/12/2026"
REPO = "https://github.com/Dung2474802015692/261_72ITSE41704_2474802015692_NutritionFitness"
FONT, MONO = "Times New Roman", "Consolas"
DIAG, SHOT = ROOT / "docs" / "diagrams", ROOT / "docs" / "screenshots"


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def count_lines(pattern):
    return sum(len(p.read_text(encoding="utf-8").splitlines()) for p in ROOT.glob(pattern))


COMMITS = git("log", "--format=%h|%ad|%s", "--date=format:%d/%m/%Y").splitlines()
N_COMMITS = len(COMMITS)
PY_LINES = count_lines("src/nutrilog/*.py")
TEST_LINES = count_lines("tests/*.py")
N_TEMPLATES = len(list((ROOT / "src/nutrilog/templates").rglob("*.html")))

# ---------------------------------------------------------------- numbering of figures, tables and citations

FIGURES = {"3": ["decomp", "use_case", "arch", "cls_domain", "cls_services", "cls_repos", "seq_goal", "seq_meal",
                 "dfd0", "dfd1", "erd", "s01", "s03", "s02", "code_csrf", "s04", "s05", "code_br03", "s06", "s07",
                 "s08", "code_br01", "s09", "s10", "s11", "s12", "s13", "s15", "s16", "s14", "code_owner"]}
TABLES = {"1": ["objectives", "timeline"],
          "2": ["fr", "nfr", "br", "users"],
          "3": ["uc", "proc", "db_tables", "meal_cols", "routes", "libs", "unimpl", "deliv", "tc",
                "defects", "perf", "changes"],
          "4": ["feedback"],
          "B": ["ai"], "C": ["contrib"], "D": ["autotests"]}
LABEL, ORDER = {}, []
for kind, groups in (("Figure", FIGURES), ("Table", TABLES)):
    for ch, keys in groups.items():
        for i, k in enumerate(keys, 1):
            LABEL[f"{kind[0]}:{k}"] = f"{kind} {ch}.{i}"
            ORDER.append(f"{kind[0]}:{k}")
_next_caption = {"F": iter([k for k in ORDER if k[0] == "F"]), "T": iter([k for k in ORDER if k[0] == "T"])}

REFS = {
    "guidelines": 'Van Lang University, "Course Guidelines for Students: Application Programming Project '
                  '(72ITSE41704)," Faculty of Information Technology, Semester 1, 2026–2027.',
    "pack": 'Van Lang University, "Self-study Materials Pack: Application Programming Project (72ITSE41704)," '
            'Faculty of Information Technology, 2026.',
    "catalogue": 'Van Lang University, "Suggested Project Titles: Application Programming Project (72ITSE41704)," '
                 'Faculty of Information Technology, 2026.',
    "proposal": f'{NAME}, "Personal Nutrition and Fitness Logging Application: Application Programming Project '
                f'Proposal," Van Lang University, Nov. 2026.',
    "mifflin": 'M. D. Mifflin, S. T. St Jeor, L. A. Hill, B. J. Scott, S. A. Daugherty, and Y. O. Koh, "A new '
               'predictive equation for resting energy expenditure in healthy individuals," The American Journal of '
               'Clinical Nutrition, vol. 51, no. 2, pp. 241–247, 1990.',
    "hall": 'K. D. Hall, "What is the required energy deficit per unit weight loss?" International Journal of '
            'Obesity, vol. 32, no. 3, pp. 573–576, 2008.',
    "who_bmi": 'World Health Organization, "Obesity: preventing and managing the global epidemic," WHO Technical '
               'Report Series 894, Geneva, 2000.',
    "met": 'B. E. Ainsworth et al., "2011 Compendium of Physical Activities: A second update of codes and MET '
           'values," Medicine & Science in Sports & Exercise, vol. 43, no. 8, pp. 1575–1581, 2011.',
    "fdc": 'U.S. Department of Agriculture, Agricultural Research Service, "FoodData Central." [Online]. '
           'Available: https://fdc.nal.usda.gov/',
    "fowler": 'M. Fowler, Patterns of Enterprise Application Architecture. Boston, MA, USA: Addison-Wesley, 2002.',
    "flask": 'Pallets, "Flask Documentation (3.1.x)." [Online]. Available: https://flask.palletsprojects.com/',
    "jinja": 'Pallets, "Jinja Documentation: Template Designer Documentation." [Online]. '
             'Available: https://jinja.palletsprojects.com/',
    "sqlite": 'SQLite Consortium, "SQLite Documentation: CREATE TABLE, foreign key support and transactions." '
              '[Online]. Available: https://www.sqlite.org/docs.html',
    "pysqlite": 'Python Software Foundation, "sqlite3: DB-API 2.0 interface for SQLite databases." [Online]. '
                'Available: https://docs.python.org/3/library/sqlite3.html',
    "owasp_pw": 'OWASP Foundation, "Password Storage Cheat Sheet." [Online]. Available: '
                'https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html',
    "owasp_csrf": 'OWASP Foundation, "Cross-Site Request Forgery Prevention Cheat Sheet." [Online]. Available: '
                  'https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html',
    "werkzeug": 'Pallets, "Werkzeug Documentation: Utilities, security helpers." [Online]. '
                'Available: https://werkzeug.palletsprojects.com/',
    "uml": 'Object Management Group, "OMG Unified Modeling Language (OMG UML), Version 2.5.1," formal/17-12-05, '
           'Dec. 2017.',
    "demarco": 'T. DeMarco, Structured Analysis and System Specification. New York, NY, USA: Yourdon Press, 1978.',
    "pytest": 'pytest development team, "pytest Documentation." [Online]. Available: https://docs.pytest.org/',
    "chartjs": 'Chart.js contributors, "Chart.js Documentation." [Online]. Available: https://www.chartjs.org/docs/',
    "nielsen": 'J. Nielsen, "10 Usability Heuristics for User Interface Design," Nielsen Norman Group, 1994, '
               'updated 2024. [Online]. Available: https://www.nngroup.com/articles/ten-usability-heuristics/',
    "matplotlib": 'J. D. Hunter, "Matplotlib: A 2D graphics environment," Computing in Science & Engineering, '
                  'vol. 9, no. 3, pp. 90–95, 2007.',
    "cdp": 'Chrome DevTools team, "Chrome DevTools Protocol." [Online]. '
           'Available: https://chromedevtools.github.io/devtools-protocol/',
}
CITED = []


def _cite(m):
    out = []
    for key in (k.strip().lstrip("@") for k in m.group(1).split(";")):
        if key not in REFS:
            raise KeyError(f"unknown reference {key}")
        if key not in CITED:
            CITED.append(key)
        out.append(f"[{CITED.index(key) + 1}]")
    return ", ".join(out)


def T(s):
    """Resolve {F:key}/{T:key} cross-references and [@key; @key] citations."""
    s = re.sub(r"\{([FT]:\w+)\}", lambda m: LABEL[m.group(1)], s)
    return re.sub(r"\[(@[\w; @]+)\]", _cite, s)


# ---------------------------------------------------------------- template: cover and declaration

d = docx.Document(SRC)
body = d.element.body


def own_text(p):
    return "".join(t.text or "" for r in p.findall(qn("w:r")) for t in r.findall(qn("w:t")))


def set_lines(p_el, lines):
    runs = p_el.findall(qn("w:r"))
    rpr = next((r.find(qn("w:rPr")) for r in runs if r.find(qn("w:rPr")) is not None), None)
    for r in runs:
        p_el.remove(r)
    for i, line in enumerate(lines):
        r = OxmlElement("w:r")
        if rpr is not None:
            r.append(copy.deepcopy(rpr))
        if i:
            r.append(OxmlElement("w:br"))
        t = OxmlElement("w:t")
        t.set(qn("xml:space"), "preserve")
        t.text = line
        r.append(t)
        p_el.append(r)


for p in list(body.iter(qn("w:p"))):
    txt = own_text(p).strip()
    if txt == "PROJECT TITLE":
        set_lines(p, [TITLE])
    elif txt.startswith("Presented by:"):
        # The template box holds three lines at 17 pt; seven lines at 13 pt fit the same box.
        set_lines(p, [f"Presented by: {NAME}", f"Student ID: {SID}", "Role: individual project (all roles)",
                      "Course: 72ITSE41704", "Class group: 261_72ITSE41704_01", "Advisor: Dr. Nguyen Tri Hai",
                      f"Submission date: {DATE}"])
        for r in p.findall(qn("w:r")):
            rpr = r.find(qn("w:rPr"))
            for tag in ("w:sz", "w:szCs"):
                el = rpr.find(qn(tag)) if rpr is not None else None
                if el is not None:
                    el.set(qn("w:val"), "26")
        jc = p.find(qn("w:pPr") + "/" + qn("w:jc"))
        if jc is not None:
            jc.set(qn("w:val"), "left")
    elif txt.startswith("Student ID:") or txt.startswith("Advisor:"):
        p.getparent().remove(p)
    elif txt.startswith("I, (Your Full Name)"):
        set_lines(p, [txt.replace("(Your Full Name)", NAME).replace("(Your Project Title)", TITLE)])
    elif txt.startswith("Ho Chi Minh City, Date"):
        set_lines(p, [f"Ho Chi Minh City, Date: {DATE}"])
    elif txt == "(Your Full Name)":
        set_lines(p, [NAME])

for top in body:   # the cover box now holds seven lines: make it taller
    if "Presented by:" in "".join(t.text or "" for t in top.iter(qn("w:t"))):
        for el in top.iter():
            if el.get("cy") == "1427018":
                el.set("cy", "1850000")

children = list(body)
start = next(i for i, ch in enumerate(children) if ch.tag == qn("w:p") and own_text(ch).strip() == "TABLE OF CONTENTS")
for ch in children[start:]:
    if ch.tag != qn("w:sectPr"):
        body.remove(ch)

# ---------------------------------------------------------------- styles

for name, size in (("Heading 1", 14), ("Heading 2", 13), ("Heading 3", 13)):
    st = d.styles[name]
    st.font.name, st.font.size, st.font.bold, st.font.italic = FONT, Pt(size), True, False
    st.font.color.rgb = RGBColor(0, 0, 0)
    fonts = st.element.get_or_add_rPr().get_or_add_rFonts()
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(a), FONT)
    for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
        fonts.attrib.pop(qn(a), None)
for name in ("Figure Caption", "Table Caption"):
    st = d.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    st.base_style = d.styles["Normal"]
    st.font.name, st.font.size, st.font.italic = FONT, Pt(12), True
    st.paragraph_format.alignment = AL.CENTER
    st.paragraph_format.space_before, st.paragraph_format.space_after = Pt(4), Pt(10)
    st.paragraph_format.line_spacing = 1.15

for level in (1, 2, 3):
    st = d.styles.add_style(f"TOC {level}", WD_STYLE_TYPE.PARAGRAPH)
    # Give it the id and name of Word's built-in style, so Word formats the TOC field with it.
    st.element.styleId, st.element.name_val = f"TOC{level}", f"toc {level}"
    st.element.attrib.pop(qn("w:customStyle"), None)
    st.base_style = d.styles["Normal"]
    st.font.name, st.font.size = FONT, Pt(12)
    st.paragraph_format.left_indent = Cm(0.6 * (level - 1))
    st.paragraph_format.space_after, st.paragraph_format.line_spacing = Pt(3), 1.15

HEADINGS, CAPTIONS = [], []


def add_parts(p, parts, size=13):
    for part in parts:
        text, bold = (part, False) if isinstance(part, str) else part
        r = p.add_run(T(text))
        r.font.name, r.font.size, r.bold = FONT, Pt(size), bold


def para(*parts, align=AL.JUSTIFY, size=13, after=6, keep=False):
    p = d.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.line_spacing, pf.space_before, pf.space_after, pf.keep_with_next = 1.5, Pt(0), Pt(after), keep
    add_parts(p, parts, size)
    return p


def lead(title, *text):
    return para((title + ". ", True), *text)


def bullet(*parts, level=0):
    p = d.add_paragraph()
    p.alignment = AL.JUSTIFY
    pf = p.paragraph_format
    pf.left_indent, pf.first_line_indent = Cm(1.0 + 0.6 * level), Cm(-0.5)
    pf.line_spacing, pf.space_after = 1.5, Pt(2)
    add_parts(p, ["•  " if level == 0 else "–  "] + list(parts))
    return p


def heading(text, level):
    p = d.add_paragraph(style=f"Heading {level}")
    p.alignment = AL.CENTER if level == 1 else AL.LEFT
    pf = p.paragraph_format
    pf.page_break_before = level == 1
    pf.space_before, pf.space_after, pf.keep_with_next = Pt(0 if level == 1 else 10), Pt(12 if level == 1 else 4), True
    r = p.add_run(text)
    r.font.name, r.font.size, r.bold = FONT, Pt(14 if level == 1 else 13), True
    r.font.color.rgb = RGBColor(0, 0, 0)
    HEADINGS.append((level, text))
    return p


H1 = lambda t: heading(t, 1)  # noqa: E731
H2 = lambda t: heading(t, 2)  # noqa: E731
H3 = lambda t: heading(t, 3)  # noqa: E731


def caption(key, text):
    full = f"{key[0]}:{key[1]}" if isinstance(key, tuple) else key
    expected = next(_next_caption[full[0]])
    assert full == expected, f"caption {full} out of order; expected {expected}"
    label = LABEL[full]
    p = d.add_paragraph(style="Figure Caption" if full[0] == "F" else "Table Caption")
    p.paragraph_format.keep_with_next = full[0] == "T"
    r = p.add_run(f"{label}. ")
    r.font.name, r.bold = FONT, True
    r = p.add_run(T(text))
    r.font.name = FONT
    CAPTIONS.append((full[0], f"{label}. {T(text)}"))
    return p


def figure(key, path, text, width=15.0):
    p = d.add_paragraph()
    p.alignment = AL.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(6)
    p.add_run().add_picture(str(path), width=Cm(width))
    caption("F:" + key, text)


def shade(el_pr, fill):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"), shd.set(qn("w:color"), "auto"), shd.set(qn("w:fill"), fill)
    el_pr.append(shd)


def code(key, text, blocks):
    """blocks: (relative path, first line marker, number of lines). The lines are copied from the file."""
    for rel, marker, n in blocks:
        lines = (ROOT / rel).read_text(encoding="utf-8").splitlines()
        hits = [i for i, line in enumerate(lines) if marker in line]
        assert len(hits) == 1, (rel, marker, hits)
        i = hits[0]
        chunk = textwrap.dedent("\n".join(lines[i:i + n])).splitlines()
        assert 1 <= len(chunk) <= 25
        lab = d.add_paragraph()
        lab.paragraph_format.space_before, lab.paragraph_format.space_after = Pt(6), Pt(2)
        lab.paragraph_format.keep_with_next = True
        r = lab.add_run(f"{rel}, lines {i + 1}–{i + n}")
        r.font.name, r.font.size, r.italic = FONT, Pt(10), True
        for j, line in enumerate(chunk):
            p = d.add_paragraph()
            pf = p.paragraph_format
            pf.line_spacing, pf.space_before, pf.space_after = 1.0, Pt(0), Pt(0)
            pf.left_indent, pf.keep_with_next = Cm(0.3), True
            shade(p._p.get_or_add_pPr(), "F2F4F7")
            r = p.add_run(line or " ")
            r.font.name, r.font.size = MONO, Pt(8.5)
            r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:hAnsi"), MONO)
    caption("F:" + key, text)


def set_borders(tbl):
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement("w:" + edge)
        el.set(qn("w:val"), "single"), el.set(qn("w:sz"), "4"), el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tbl._tbl.tblPr.append(borders)


def table(key, text, headers, rows, widths, size=10.5):
    caption("T:" + key, text)
    t = d.add_table(rows=1 + len(rows), cols=len(headers))
    t.autofit = False
    set_borders(t)
    assert abs(sum(widths) - 16.5) < 0.6, (key, sum(widths))
    for ri, row in enumerate([headers] + rows):
        assert len(row) == len(headers), (key, row)
        if ri == 0:
            trpr = t.rows[0]._tr.get_or_add_trPr()
            trpr.append(OxmlElement("w:tblHeader"))
        for ci, val in enumerate(row):
            cell = t.rows[ri].cells[ci]
            cell.width = Cm(widths[ci])
            for k, line in enumerate(T(str(val)).split("\n")):
                p = cell.paragraphs[0] if k == 0 else cell.add_paragraph()
                p.paragraph_format.line_spacing, p.paragraph_format.space_after = 1.0, Pt(1)
                r = p.add_run(line)
                r.font.name, r.font.size, r.bold = FONT, Pt(size), ri == 0
            if ri == 0:
                shade(cell._tc.get_or_add_tcPr(), "D9D9D9")
    after = d.add_paragraph()
    after.paragraph_format.space_after = Pt(4)
    return t


def field(p, instr):
    """Field begin/instr/separate in p; returns a function that closes the field in another paragraph."""
    def run_with(tag, **attrs):
        r = OxmlElement("w:r")
        el = OxmlElement(tag)
        for k, v in attrs.items():
            el.set(qn(k), v)
        if tag == "w:instrText":
            el.set(qn("xml:space"), "preserve")
            el.text = instr
        r.append(el)
        return r
    p._p.append(run_with("w:fldChar", **{"w:fldCharType": "begin"}))
    p._p.append(run_with("w:instrText"))
    p._p.append(run_with("w:fldChar", **{"w:fldCharType": "separate"}))
    return lambda q: q._p.append(run_with("w:fldChar", **{"w:fldCharType": "end"}))


def centered(text, page_break=True):
    p = d.add_paragraph()
    p.alignment = AL.CENTER
    p.paragraph_format.page_break_before = page_break
    p.paragraph_format.space_after = Pt(12)
    r = p.add_run(text)
    r.font.name, r.font.size, r.bold = FONT, Pt(14), True
    return p


# ---------------------------------------------------------------- contents pages (filled at the end)

LISTS = []
for title, instr in (("TABLE OF CONTENTS", ' TOC \\o "1-3" \\h \\z \\u '),
                     ("LIST OF FIGURES", ' TOC \\h \\z \\t "Figure Caption,1" '),
                     ("LIST OF TABLES", ' TOC \\h \\z \\t "Table Caption,1" ')):
    centered(title)
    anchor = d.add_paragraph()
    close = field(anchor, instr)
    LISTS.append((title, anchor, close))

# =================================================================== CHAPTER 1

H1("CHAPTER 1: INTRODUCTION")
H2("1.1 Background and Rationale")
lead("Reasons for selecting the topic",
     "Many people who decide to eat better or exercise more stop recording within a few weeks. Writing down every "
     "meal is slow when each food's values must be looked up and multiplied by hand, and a list of numbers does "
     "not tell a person whether a day was on track or whether a goal is realistic. The course catalogue lists this "
     "problem as topic 14, Personal Nutrition and Fitness Logging Application, rated Moderate [@catalogue]. This "
     "report describes NutriLog, the web application built for that topic by one student.")
para("The topic was chosen because it contains rules that can be stated precisely and tested without a user "
     "interface: nutrition arithmetic from portions, an energy target from a published equation [@mifflin], "
     "refusal of implausible goals, and streak and adherence measures. These rules give the project more than "
     "create, read, update and delete operations, as the minimum technical scope requires [@guidelines].")
lead("Importance and practical significance of the topic",
     "Food and body-weight records are personal data, so the application has to keep each person's records "
     "private and store passwords safely. A tool that accepts any goal can also encourage very fast weight loss. "
     "NutriLog therefore refuses goals outside stated limits and says which limit failed. The limits are design "
     "choices of this project; NutriLog does not give medical advice.")

H2("1.2 Objectives of the Project")
lead("General objectives",
     "To design, build and test a layered web application in which one person records food, recipes, exercise and "
     "body weight, receives a daily energy target, and follows progress, with every nutrition and goal rule "
     "enforced in a business layer that can be tested without a web page.")
lead("Specific objectives",
     "The proposal [@proposal] set six specific objectives. {T:objectives} lists them with the status reached in "
     "the submitted version.")
table("objectives", "Specific objectives from the proposal and their status",
      ["ID", "Objective (from the proposal)", "Status in the submitted version"], [
          ["SO-1", "Write FR-01 to FR-14 and NFR-01 to NFR-08", "Done. Section 2.3 lists them with their status."],
          ["SO-2", "Implement the six Must use cases and the Should use case UC-06 end to end",
           "Done. All seven use cases work (Section 3.3.2)."],
          ["SO-3", "Enforce BR-01 to BR-04 in the service layer, each with at least two unit tests",
           "Done. tests/test_rules.py has 28 unit tests on the rules and calculations, with positive and negative cases."],
          ["SO-4", "Document at least 12 test cases with expected and actual results, including defects",
           "Done. {T:tc} has 32 test cases; defect D-01 is reported in {T:defects}."],
          ["SO-5", "Meet NFR-01 (under one second) and NFR-02 (at most four interactions)",
           "Done on the seed data: slowest page 29.2 ms; a meal is logged in four interactions."],
          ["SO-6", "Tag releases v0.1, v0.2 and v1.0; a run guide that works from a fresh clone",
           "Partly. The run guide works from a fresh clone on Windows 11. Only v1.0 is tagged: v0.1 and v0.2 "
           "were not made at the time and are not created afterwards (Section 3.3.3)."],
      ], [1.4, 6.6, 8.5])

H2("1.3 Scope of the Study")
lead("Research scope",
     "The study covers how one adult records meals, recipes, workouts and body weight and uses a daily energy "
     "target to plan. The requirements come from documents, not from users: the course documents "
     "[@guidelines; @pack; @catalogue], the Mifflin–St Jeor equation [@mifflin], metabolic equivalent (MET) values "
     "[@met] and food composition data of the kind published in FoodData Central [@fdc]. User needs are therefore "
     "assumptions, not findings.")
lead("System/application scope",
     "The system includes accounts for Members and an Administrator; a profile, a goal and a daily energy target; "
     "a food database maintained by the Administrator; meal, workout and body-weight records with editing and "
     "deletion of a Member's own entries; recipes that can be logged as meals; and a daily summary, a 30-day "
     "progress page with streak and adherence, and a weekly summary. Out of scope are social features, barcode "
     "scanning, external food databases, wearables, reminders, native mobile applications, payments, medical "
     "advice and public deployment. All data are synthetic.")
lead("Organizational and time scope",
     f"One student, {NAME} (student ID {SID}), carried out the project alone. {{T:timeline}} compares the plan in "
     "the proposal with what happened, using the dates recorded in Git. The proposal was submitted on "
     "19–20/11/2026, in Week 10 instead of Week 3. It stated that the repository would be created on 20/11/2026; "
     "in fact the repository was created on 22/10/2026 with one skeleton commit, and the application described in "
     "this report was written and committed on 03/12/2026. The history therefore does not show development spread "
     "over the term, and this report does not claim that it does.")
table("timeline", "Planned and actual timeline",
      ["Phase", "Planned in the proposal", "Actual (from the Git history)"], [
          ["Repository", "Created on 20/11/2026", "Created on 22/10/2026: commit 71a79b6, a FastAPI skeleton "
                                                  "that was not developed further"],
          ["1. Requirements and proposal", "20–21/11/2026", "Proposal submitted 19–20/11/2026 (Week 10); "
                                                           "marked 7/10"],
          ["2. Analysis and design", "22/11/2026", "03/12/2026: diagrams generated from the code (commits 661f99a "
                                                   "and 4d36e24)"],
          ["3. Development", "23–27/11/2026; tags v0.1 (23/11) and v0.2 (25/11)",
           "03/12/2026: seven commits from dfff811 to e3bd053; tags v0.1 and v0.2 not created"],
          ["4. Testing and evaluation", "28/11/2026; tag v1.0", "03/12/2026: 52 automated tests, NFR checks, "
                                                               "fresh-clone check"],
          ["5. Report", "29–30/11/2026", "03/12/2026"],
      ], [3.6, 5.0, 7.9])

H2("1.4 Research Methodologies")
lead("Data collection",
     "Document analysis of the course guidelines, the self-study pack and the catalogue [@guidelines; @pack; "
     "@catalogue], and of the published equation and values used by the rules [@mifflin; @met; @hall; @who_bmi]. "
     "Each formula is cited where it is used.")
lead("Observation and practical investigation",
     "The proposal planned a comparison of the features of two existing nutrition applications. That comparison "
     "was not carried out, and no claim in this report rests on it (Section 3.3.3).")
lead("Data analysis",
     "Each functional requirement is traced to a use case, to a business rule where one applies, and to at least "
     "one test case ({T:fr} and {T:tc}).")
lead("Comparative and statistical methods",
     "The calculations of BR-02 are checked against values calculated by hand (TC-01 and TC-06). Response times "
     "for NFR-01 are summarised as the median and the slowest of 20 requests. No inferential statistics are used.")
lead("Interviews and surveys (if applicable)",
     "Not applicable. The student decided not to interview or survey users. Usability was checked only by the "
     "student's own walkthrough (NFR-02), which is a limitation stated in Section 3.4.2.")

H2("1.5 Structure of the Report")
para("Chapter 2 presents the theory behind the calculations and the software design, the current manual way of "
     "keeping such records, and the requirement analysis as built. Chapter 3 presents the analysis and design "
     "(decomposition, use cases, class and sequence diagrams, data flow, database and interface), each implemented "
     "function with its screenshot, the functions not completed, the testing and an evaluation. Chapter 4 "
     "summarises the work, responds to the lecturer's feedback on the proposal and states the skills gained. "
     "Appendix A gives the use-case specifications, Appendix B the declaration of AI-tool use, Appendix C the "
     "contribution table and Appendix D the list of automated tests. References follow the IEEE style.")

# =================================================================== CHAPTER 2

H1("CHAPTER 2: THEORETICAL BACKGROUND AND CURRENT SITUATION")
H2("2.1 Theoretical Background")
lead("Fundamental theories and concepts related to the topic",
     "Body weight changes when energy intake and energy expenditure differ over time. Expenditure at rest is "
     "estimated by the Mifflin–St Jeor equation, which predicts resting energy expenditure from weight, height, "
     "age and sex [@mifflin]:")
bullet("men: BMR = 10 × weight (kg) + 6.25 × height (cm) − 5 × age (years) + 5;")
bullet("women: BMR = 10 × weight (kg) + 6.25 × height (cm) − 5 × age (years) − 161.")
para("Total daily expenditure is the basal metabolic rate (BMR) multiplied by an activity factor. NutriLog uses "
     "four conventional factors: 1.2 (little or no exercise), 1.375 (light), 1.55 (moderate) and 1.725 (hard). "
     "These factors are design parameters of the project, not values from one cited source. A goal of losing or "
     "gaining a given mass per week is turned into a daily adjustment of 1,100 kcal per kilogram per week, which "
     "follows the common rule of about 7,700 kcal per kilogram of body mass. That rule is an approximation that "
     "overstates long-term weight loss [@hall], which is one more reason the application presents its target as a "
     "planning aid and not as advice.")
para("The body-mass index (BMI) is weight in kilograms divided by the square of height in metres. A BMI below 18.5 "
     "is classed as underweight [@who_bmi], so NutriLog refuses a target weight below that value. The energy "
     "spent in exercise is estimated as MET × body weight (kg) × duration (hours), where a MET value expresses the "
     "intensity of an activity as a multiple of resting expenditure [@met]. Streak and adherence are behaviour "
     "measures defined by this project (BR-04).")
lead("Relevant technologies, models, or frameworks",
     "The application follows a layered architecture: presentation, business logic and data access are separate, "
     "as the course requires [@guidelines; @pack]. Data access uses the Repository pattern: a repository class "
     "hides the SQL and returns domain objects, so the rules can be tested without a database [@fowler].")
bullet(("Flask and Jinja2. ", True), "Flask is a small Python web framework. NutriLog uses its application factory, "
       "blueprints for the three areas of the site (accounts, Member pages, food administration) and its "
       "session cookie [@flask]. Jinja2 templates escape values automatically, which prevents injected markup "
       "[@jinja].")
bullet(("SQLite. ", True), "A relational database stored in one file. NutriLog relies on foreign keys, CHECK "
       "constraints and transactions, all of which SQLite supports once foreign keys are switched on "
       "[@sqlite; @pysqlite].")
bullet(("Password hashing and form protection. ", True), "Passwords are stored as salted scrypt hashes made by "
       "Werkzeug [@werkzeug], as recommended for password storage [@owasp_pw]. Every form carries a "
       "synchronizer token against cross-site request forgery (CSRF) [@owasp_csrf].")
bullet(("UML and data flow diagrams. ", True), "Use-case, class and sequence diagrams follow UML 2.5.1 [@uml]. "
       "Data flow diagrams follow the structured-analysis notation of external entities, processes and data "
       "stores [@demarco].")
bullet(("Automated testing. ", True), "pytest runs unit tests on the rules and integration tests through Flask's "
       "test client [@pytest; @flask].")

H2("2.2 Current System/Process Analysis")
lead("Description of the current system or workflow",
     "Without a tool such as NutriLog, a person who wants to follow a goal keeps a notebook or a spreadsheet: "
     "for each meal they look up the food's values per 100 g, multiply by the portion, add up the day, and compare "
     "the total with a target worked out once with an online calculator. Exercise and weight are kept in other "
     "notes, if at all.")
lead("Existing problems and limitations",
     "The problems below are reasoned from this workflow, not measured; they are assumptions.")
bullet("Recording is slow and error-prone because each portion is multiplied by hand.")
bullet("A target from a calculator is not checked for plausibility: nothing stops a plan to lose 2 kg a week.")
bullet("A daily total on its own does not show the trend over weeks, and missed days go unnoticed.")
bullet("A spreadsheet shared or left open exposes personal data; it has no accounts or access control.")
lead("Practical observations collected during the internship",
     "Not applicable. The project was not carried out during an internship, and no field observation was made.")

H2("2.3 Requirement Analysis")
lead("Functional requirements",
     "{T:fr} lists the 14 functional requirements of the proposal with their priority and their status in the "
     "submitted version. All 14 are implemented.")
FR = [
    ("FR-01", "Must", "Register a Member with a unique username (3–30 letters, digits or underscores) and a "
                      "password of at least 8 characters; log in and log out.", "Implemented"),
    ("FR-02", "Must", "Require login on every page except login and registration; create Administrators only "
                      "with a command-line command.", "Implemented (flask create-admin)"),
    ("FR-03", "Must", "Save a profile: sex, age 13–120, height 100–250 cm, weight 30–300 kg, one of four "
                      "activity levels; refuse out-of-range values naming the field.", "Implemented"),
    ("FR-04", "Must", "Set a goal (lose, maintain, gain) with a weekly rate; show the target by BR-02 or refuse "
                      "it by BR-03.", "Implemented"),
    ("FR-05", "Must", "Administrator creates, edits and deactivates foods; energy 0–900 kcal per 100 g; "
                      "macronutrients non-negative, at most 100 g in total.", "Implemented"),
    ("FR-06", "Must", "Search active foods by part of the name, ignoring letter case.",
     "Implemented, including Vietnamese capitals"),
    ("FR-07", "Must", "Log a portion with date, meal type and amount 1–2,000 g; show its values by BR-01.",
     "Implemented"),
    ("FR-08", "Must", "Log a workout with date, exercise type (at least eight) and 1–600 minutes; energy = MET × "
                      "weight × hours.", "Implemented (10 exercise types)"),
    ("FR-09", "Must", "Show for a date the totals, the target and the energy remaining.", "Implemented"),
    ("FR-10", "Must", "Record body weight for a date; show weight and intake for the last 30 days as charts.",
     "Implemented (SVG charts)"),
    ("FR-11", "Must", "Show the current streak and the 30-day adherence by BR-04.", "Implemented"),
    ("FR-12", "Should", "Build a recipe from foods and grams with servings; show values per serving; log one "
                        "serving.", "Implemented"),
    ("FR-13", "Must", "Edit or delete own entries; never show one Member's data to another.", "Implemented"),
    ("FR-14", "Could", "Weekly summary: average daily energy, logged days, weight change over seven days.",
     "Implemented"),
]
table("fr", "Functional requirements and their status", ["ID", "Priority", "Requirement", "Status"],
      [list(r) for r in FR], [1.5, 1.6, 9.4, 4.0], size=10)
lead("Non-functional requirements",
     "{T:nfr} lists the eight measurable non-functional requirements and how each was checked. The business "
     "rules that the functional requirements refer to are in {T:br}.")
table("nfr", "Non-functional requirements and how each was checked", ["ID", "Requirement", "How checked; result"], [
    ["NFR-01 Performance", "Daily summary and 30-day chart load in under 1 s for a Member with 730 days at five "
                           "entries a day", "Timed with the seed data (5,283 entries); slowest 29.2 ms ({T:perf})"],
    ["NFR-02 Usability", "A meal is logged from the dashboard in at most four interactions",
     "Walkthrough by the student: four interactions (TC-30)"],
    ["NFR-03 Security", "Salted password hashes; ownership checked on every data page; at least three negative "
                        "ownership tests; session ends after 30 minutes idle",
     "TC-11, TC-17, TC-23, TC-24; session lifetime set to 30 minutes"],
    ["NFR-04 Reliability", "Data survive a restart; a recipe and its ingredients are written in one transaction",
     "SQLite file; TC-19 and TC-28 show that a refused save writes nothing"],
    ["NFR-05 Validation", "Every field validated; messages name the field and rule; no invalid input gives a "
                          "server error", "TC-29 posts invalid values to every form: no response 500 or above"],
    ["NFR-06 Portability", "Runs on Windows 10+ and Ubuntu 22.04+ with Python 3.12; one documented command; "
                           "verified from a fresh clone", "Fresh clone verified on Windows 11 (TC-32). Ubuntu "
                                                          "was not tested."],
    ["NFR-07 Testability", "At least two unit tests per business rule; services contain no SQL and no HTML",
     "28 unit tests in test_rules.py; services.py imports no database or template module"],
    ["NFR-08 Localisation", "UTF-8 storage and display; Vietnamese names stored, searched and shown correctly",
     "TC-20: \"CƠM\" finds \"Cơm trắng\""],
], [3.2, 6.6, 6.7], size=10)
table("br", "Business rules", ["ID", "Rule"], [
    ["BR-01 Nutrition from portions", "Values of an entry = values per 100 g × grams ÷ 100. A recipe's values per "
                                      "serving = sum of its ingredients ÷ servings. Energy is rounded to whole kcal "
                                      "and macronutrients to 0.1 g, half up. Amounts outside 1–2,000 g are refused."],
    ["BR-02 Daily target", "BMR by Mifflin–St Jeor [@mifflin]; expenditure = BMR × activity factor (1.2, 1.375, "
                           "1.55 or 1.725); target = expenditure + goal adjustment, where the adjustment is the "
                           "weekly rate × 1,100 kcal (negative to lose, positive to gain)."],
    ["BR-03 Plausible goals", "A goal is refused if (a) the loss is more than 1.0 kg a week, (b) the target is "
                              "below 1,200 kcal for a woman or 1,500 kcal for a man, or (c) the target weight gives "
                              "a BMI below 18.5. The message names the rule (BR-03a, b or c)."],
    ["BR-04 Streak and adherence", "A day is logged when it has at least one food entry. The streak is the number "
                                   "of consecutive logged days ending on the chosen day (zero if that day is not "
                                   "logged). Adherence = logged days ÷ days in the period."],
], [3.8, 12.7], size=10)
lead("User requirements",
     "NutriLog has three kinds of user. Their needs, stated as assumptions because no users were interviewed, are "
     "in {T:users}.")
table("users", "User roles and their requirements", ["Role", "Description", "Needs (assumed)", "Permissions"], [
    ["Visitor", "Anyone without a session", "Create an account quickly; understand why a password is refused",
     "Login and registration pages only"],
    ["Member", "A person following a nutrition or weight goal", "Log a meal in a few steps; see the day's balance "
                                                               "at a glance; know if the goal is realistic; see the "
                                                               "trend; keep data private",
     "Own profile, goal, entries, recipes and weights; read the active food list"],
    ["Administrator", "Maintains the shared food database", "Add and correct foods without changing what Members "
                                                            "have already logged", "Food database; created only by "
                                                                                   "the command line"],
], [2.6, 3.6, 6.0, 4.3], size=10)

# =================================================================== CHAPTER 3

H1("CHAPTER 3: SYSTEM ANALYSIS, DESIGN, AND IMPLEMENTATION")
H2("3.1 Problem Description and System Objectives")
lead("Problem statement",
     "A person following a nutrition or weight goal needs to record food and exercise quickly, see each day "
     "against a target that is plausible, and see progress over weeks, while keeping the data private. The manual "
     "workflow of Section 2.2 makes recording slow, does not check the goal and does not show the trend.")
lead("Objectives of the proposed solution",
     "NutriLog computes portion values automatically (BR-01), derives a daily target from a cited equation "
     "(BR-02), refuses implausible goals with a reason (BR-03), and shows streak, adherence and 30-day charts "
     "(BR-04, FR-10, FR-11). Each Member sees only their own data (FR-13, NFR-03).")
lead("Scope of the system",
     "The scope is that of Section 1.3: seven use cases, two roles with different permissions plus the Visitor, "
     "ten domain classes and ten database tables.")

H2("3.2 System Analysis and Design")
H3("3.2.1 Functional Analysis")
lead("Functional decomposition diagram",
     "{F:decomp} breaks the system into the six modules of the proposal and the functions of each, with the "
     "requirement each function meets.")
figure("decomp", DIAG / "fig_decomposition.png", "Functional decomposition of NutriLog into six modules", 16.0)
lead("Use case diagram (if applicable)",
     "{F:use_case} shows the seven use cases and their actors. A Visitor becomes a Member by registering. Logging "
     "a meal includes searching the food database; when no food matches, the Member can build a recipe instead, "
     "shown as an extension. {T:uc} links each use case to its requirements and the screens that implement it. "
     "Appendix A gives the full specification of each use case.")
figure("use_case", DIAG / "fig_use_case.png", "UML use-case diagram of NutriLog", 14.5)
table("uc", "Use cases and their implementation", ["ID", "Use case", "Actor", "Priority", "Requirements", "Screens"], [
    ["UC-01", "Register and log in", "Visitor, Member, Administrator", "Must", "FR-01, FR-02",
     "{F:s01}, {F:s02}"],
    ["UC-02", "Set profile and goal", "Member", "Must", "FR-03, FR-04; BR-02, BR-03", "{F:s04}, {F:s05}"],
    ["UC-03", "Log a meal; edit or delete own entries", "Member", "Must", "FR-06, FR-07, FR-13; BR-01",
     "{F:s06} to {F:s08}"],
    ["UC-04", "Log a workout", "Member", "Must", "FR-08", "{F:s09}"],
    ["UC-05", "View daily summary, weight and progress", "Member", "Must", "FR-09 to FR-11, FR-14; BR-04",
     "{F:s03}, {F:s10}"],
    ["UC-06", "Build a recipe and log it", "Member", "Should", "FR-12; BR-01", "{F:s11} to {F:s13}"],
    ["UC-07", "Maintain the food database", "Administrator", "Must", "FR-05", "{F:s15}, {F:s16}"],
], [1.4, 3.8, 2.9, 1.6, 3.6, 3.2], size=10)
lead("Architecture and class design",
     "The functions are realised in the layers of {F:arch}. The presentation layer (Flask blueprints and "
     "templates) parses requests and renders pages. It calls services for every rule and repositories to load "
     "and save. Services contain no SQL and no HTML (NFR-07), and repositories contain all the SQL. The domain "
     "classes are used by both and depend on nothing below them.")
figure("arch", DIAG / "fig_architecture.png", "Layered architecture of NutriLog", 15.0)
para("The class diagrams are drawn by a script, docs/diagrams/make_diagrams.py, that reads the attributes and "
     "method signatures from the Python classes themselves, so they match the submitted code. {F:cls_domain} "
     "shows the ten domain classes and the Nutrients value object; {F:cls_services} the five service classes and "
     "their rules; {F:cls_repos} the eight repositories. Every repository method that reads or changes a "
     "Member's data takes the user's id, which is how ownership (FR-13) is enforced in the data-access layer.")
figure("cls_domain", DIAG / "fig_class_domain.png", "UML class diagram of the domain model (src/nutrilog/domain.py)",
       16.0)
figure("cls_services", DIAG / "fig_class_services.png",
       "UML class diagram of the service layer (src/nutrilog/services.py)", 16.0)
figure("cls_repos", DIAG / "fig_class_repositories.png",
       "UML class diagram of the data-access layer (src/nutrilog/repositories.py)", 16.0)
lead("Sequence diagrams",
     "{F:seq_goal} follows UC-02. The view asks GoalService to validate the profile and to plan the goal; if "
     "BR-03 refuses the goal, a ValidationError carries the message back and nothing is written. Otherwise the "
     "profile and the goal are saved in one transaction. {F:seq_meal} follows UC-03, from the search to the saved "
     "entry, with the nutrient values computed by NutritionService before the repository stores them.")
figure("seq_goal", DIAG / "fig_seq_set_goal.png", "Sequence diagram of UC-02 Set profile and goal", 16.0)
figure("seq_meal", DIAG / "fig_seq_log_meal.png", "Sequence diagram of UC-03 Log a meal", 16.0)

H3("3.2.2 Data Flow Analysis")
lead("Data flow diagrams (DFD)",
     "{F:dfd0} is the context diagram: the whole system as one process with its two external entities. "
     "{F:dfd1} opens that process into seven processes and the seven data stores they read and write. Each data "
     "store corresponds to one or two tables of {T:db_tables}.")
figure("dfd0", DIAG / "fig_dfd_context.png", "Context data flow diagram (level 0)", 15.0)
figure("dfd1", DIAG / "fig_dfd_level1.png", "Level 1 data flow diagram", 16.0)
lead("Process descriptions", "{T:proc} describes each process of {F:dfd1}.")
table("proc", "Process descriptions for the level 1 DFD", ["Process", "Input", "Processing", "Output; stores"], [
    ["1 Authenticate", "Username, password", "Check the username rule and password length on registration; "
                                             "compare the password with the stored hash on login",
     "Session or message; D1"],
    ["2 Plan goal", "Profile, goal type, rate, target weight", "Validate ranges; compute BMR, expenditure and "
                                                              "target (BR-02); check BR-03", "Target or refusal; D2"],
    ["3 Log meal", "Search text, food, grams, date, meal type", "Find active foods ignoring case; compute values "
                                                               "by BR-01; store a copy of the values",
     "Entry values or message; reads D3, writes D4"],
    ["4 Log workout and weight", "Exercise, minutes, date; weight", "Find the latest weight on or before the date "
                                                                    "(else the profile weight); MET × weight × hours",
     "Energy spent or message; reads D6, D7, writes D6, D7"],
    ["5 Build recipe", "Name, servings, up to eight ingredients", "Validate; sum the ingredients; divide by "
                                                                  "servings; store in one transaction",
     "Values per serving; reads D3, writes D5, D4"],
    ["6 Summarise progress", "Chosen date", "Totals, remaining energy, streak, adherence, 30-day series, weekly "
                                            "summary (BR-04, FR-14)", "Summary and charts; reads D2, D4, D6, D7"],
    ["7 Maintain foods", "Name, values per 100 g", "Validate FR-05 limits and unique name; deactivate instead of "
                                                   "delete", "Food list or message; D3"],
], [3.0, 3.6, 6.2, 3.7], size=10)

H3("3.2.3 Database Design")
lead("Entity Relationship Diagram (ERD)",
     "{F:erd} is drawn by the same script from the schema that the application creates, read through SQLite's "
     "table_info and foreign_key_list pragmas, so it matches src/nutrilog/schema.sql.")
figure("erd", DIAG / "fig_erd.png", "Entity relationship diagram generated from schema.sql", 16.0)
lead("Database schema",
     "The schema has ten tables ({T:db_tables}). Every personal table has a user_id foreign key with ON DELETE "
     "CASCADE. CHECK constraints repeat the main validation limits, so that a value that passed a faulty check in "
     "code would still be refused by the database. Dates are stored as ISO text (YYYY-MM-DD) and checked with a "
     "GLOB pattern. Foods are deactivated, never deleted, and a meal entry stores a copy of its values, so later "
     "changes to a food never change what a Member logged (UC-07, alternative 4a).")
table("db_tables", "Tables of the database", ["Table", "Purpose", "Keys and main constraints"], [
    ["app_user", "Accounts", "PK id; username UNIQUE, case ignored; role in (member, admin)"],
    ["profile", "One profile per user", "PK and FK user_id; CHECK on age, height, weight, sex, activity level"],
    ["goal", "One goal per user with the stored target", "PK and FK user_id; goal type in three values; rate 0–2 kg"],
    ["food_item", "Shared food database", "PK id; name UNIQUE; energy 0–900; protein + carbohydrate + fat ≤ 100; "
                                          "is_active"],
    ["recipe", "A Member's recipes", "PK id; FK user_id; UNIQUE (user_id, name); servings 1–50"],
    ["recipe_ingredient", "Foods in a recipe", "PK (recipe_id, food_id); FK to recipe (cascade) and food_item; "
                                               "grams 1–2,000"],
    ["meal_entry", "Logged portions with copied values", "PK id; FK user_id, food_id, recipe_id; see {T:meal_cols}"],
    ["exercise_type", "Exercises with MET values", "PK id; name UNIQUE; met > 0"],
    ["workout_entry", "Logged workouts", "PK id; FK user_id, exercise_type_id; minutes 1–600; index on "
                                         "(user_id, entry_date)"],
    ["weight_measurement", "Body weights", "PK id; FK user_id; UNIQUE (user_id, measured_on); 30–300 kg"],
], [3.6, 4.6, 8.3], size=10)
lead("Table structures and relationships",
     "{T:meal_cols} shows the structure of the busiest table, meal_entry. A meal entry belongs to one user and "
     "comes either from a food or from a recipe. If the recipe is deleted, recipe_id is set to NULL and the entry "
     "is kept with its label and values. An index on (user_id, entry_date) serves the daily summary and the "
     "30-day chart.")
table("meal_cols", "Structure of the meal_entry table", ["Column", "Type", "Constraint", "Meaning"], [
    ["id", "INTEGER", "PRIMARY KEY", "Entry identifier"],
    ["user_id", "INTEGER", "NOT NULL, FK app_user ON DELETE CASCADE", "Owner of the entry"],
    ["entry_date", "TEXT", "NOT NULL, GLOB YYYY-MM-DD", "Local date of the meal"],
    ["meal_type", "TEXT", "breakfast, lunch, dinner or snack", "Meal of the day"],
    ["food_id", "INTEGER", "FK food_item, nullable", "Source food, if any"],
    ["recipe_id", "INTEGER", "FK recipe ON DELETE SET NULL", "Source recipe, if any"],
    ["label", "TEXT", "NOT NULL", "Name shown, kept after the source changes"],
    ["grams", "REAL", "> 0", "Amount eaten"],
    ["kcal", "INTEGER", ">= 0", "Energy, copied at logging time"],
    ["protein_g, carbs_g, fat_g", "REAL", ">= 0", "Macronutrients, copied at logging time"],
], [3.8, 2.0, 5.6, 5.1], size=10)

H3("3.2.4 Interface Design")
lead("User interface mockups/screenshots",
     "No wireframes were drawn before the pages were built; this is listed in Section 3.3.3. The interface is "
     "documented with screenshots of the running application on the seed data, taken by the script "
     "docs/screenshots/capture.py through the Chrome DevTools Protocol of a headless Edge browser [@cdp]. "
     "Every page shares one top menu and the same layout: a page title, cards for forms and results, and a message "
     "bar that names the field and the rule when an input is refused. The design was checked against Nielsen's "
     "heuristics, in particular visibility of status (the message bar), error prevention (limits shown next to "
     "the fields) and recognition rather than recall (the target breakdown is shown next to the profile form) "
     "[@nielsen]. {F:s01} shows the login page and {F:s03} the dashboard, the Member's home page.")
figure("s01", SHOT / "s01_login.png", "Login page", 14.0)
figure("s03", SHOT / "s03_dashboard.png", "Dashboard of the Member lan_nguyen on 03/12/2026", 14.0)
lead("Navigation flow",
     "After login, a Member lands on the dashboard; an Administrator sees one extra menu item, Food database. A "
     "new Member is sent to the profile page after registration so that a target exists before the first meal. "
     "{T:routes} lists the pages and where each leads.")
table("routes", "Pages and navigation", ["Page (URL)", "Who", "Reached from", "Leads to"], [
    ["Log in (/login), Register (/register)", "Visitor", "Any page when not logged in", "Dashboard; Profile after "
                                                                                       "registration"],
    ["Dashboard (/?d=date)", "Member", "Menu; after logging anything", "Log meal, Log workout, Edit entry, "
                                                                       "previous and next day"],
    ["Profile and goal (/profile)", "Member", "Menu; after registration", "Dashboard after saving"],
    ["Log meal (/meals/new)", "Member", "Menu; dashboard button", "Dashboard after saving; Build recipe when no "
                                                                  "food matches"],
    ["Edit entry (/meals/id/edit)", "Member (own entries)", "Dashboard row", "Dashboard"],
    ["Workouts (/workouts)", "Member", "Menu; dashboard button", "Dashboard after saving"],
    ["Progress (/progress)", "Member", "Menu", "Record weight (same page)"],
    ["Recipes (/recipes, /recipes/new, /recipes/id)", "Member (own recipes)", "Menu", "Log one serving → Dashboard"],
    ["Food database (/admin/foods, …/new, …/id/edit)", "Administrator", "Menu", "Food list after saving"],
], [5.2, 2.8, 4.0, 4.5], size=10)

H2("3.3 System Development and Implementation")
H3("3.3.1 Technologies and Tools Used")
lead("Programming languages",
     "Python 3.12 for the application, the tests and the scripts; HTML and CSS in Jinja2 templates; SQL for the "
     "schema and the repositories. Python was chosen for short, readable code and because sqlite3 is in its "
     "standard library [@pysqlite].")
lead("Frameworks/libraries",
     "Flask 3.1 with Jinja2 and Werkzeug [@flask; @jinja; @werkzeug]: a small framework in which routes and "
     "templates are visible in the code. {T:libs} lists every third-party library with its licence and purpose, "
     "as the course requires [@guidelines].")
lead("Database systems",
     "SQLite 3 through Python's sqlite3 module: no server to install, one file that survives restarts, and "
     "support for foreign keys, CHECK constraints and transactions [@sqlite].")
lead("Development tools/platforms",
     "Git and GitHub for version control; pytest for tests [@pytest]; Visual Studio Code; Windows 11; Claude Code, "
     "an AI assistant (Appendix B); Matplotlib to draw the diagrams from the code [@matplotlib]; and Microsoft "
     "Edge, driven by a script, for the screenshots.")
table("libs", "Third-party libraries and their licences", ["Library", "Version", "Licence", "Purpose", "Used in"], [
    ["Flask", "3.1.3", "BSD-3-Clause", "Web framework", "Application"],
    ["Werkzeug", "3.1.9", "BSD-3-Clause", "Request handling, password hashing", "Application"],
    ["Jinja2", "3.1.6", "BSD-3-Clause", "HTML templates", "Application"],
    ["MarkupSafe, itsdangerous, click, blinker", "3.0.4, 2.2.0, 8.5.1, 1.9.0",
     "BSD-3-Clause (blinker: MIT)", "Dependencies of Flask: escaping, signed session cookie, command line, "
                                    "signals", "Application"],
    ["pytest (with pluggy, iniconfig)", "9.2.0", "MIT", "Automated tests", "Tests"],
    ["Matplotlib", "3.11.2", "Matplotlib licence (PSF-based)", "Drawing the diagrams",
     "docs/diagrams only"],
    ["websockets", "17.4", "BSD-3-Clause", "Talking to the browser when taking screenshots", "docs/screenshots only"],
    ["SQLite; Python", "3.x; 3.12.10", "Public domain; PSF licence", "Database engine; language", "Application"],
], [3.9, 2.4, 3.2, 4.6, 2.4], size=10)
lead("What was generated",
     "No code generator or scaffolding tool was used; Flask generates no CRUD code. The diagrams in this report "
     "were generated by make_diagrams.py from the code and the schema, and the screenshots by capture.py. The "
     "application, the tests and these scripts were written with the help of an AI assistant, as declared in "
     "Appendix B.")

H3("3.3.2 Implemented Functions")
para(f"The submitted version has {PY_LINES:,} lines of Python in src/nutrilog, {N_TEMPLATES} HTML templates and "
     f"{TEST_LINES} lines of tests. Each function below follows the template: description, input and output, "
     "screenshots, and implementation details. The screenshots use the synthetic seed data; the Member "
     "lan_nguyen is a woman of 24 losing 0.5 kg a week.")

# F1
para(("Function 1. Accounts and access control (UC-01; FR-01, FR-02)", True), keep=True)
lead("Function description", "A Visitor registers as a Member and any user logs in and out. Every page except "
                             "login and registration requires a session. Administrators are created only with "
                             "the command flask create-admin, never through the web.")
lead("Input/output", "Input: username, password, password confirmation. Output: a session and the dashboard (or "
                     "the profile page after registration), or a message that names the failed rule. A wrong "
                     "password gives \"Invalid username or password\" without saying which part was wrong.")
lead("Screenshots/interfaces", "{F:s02} shows a registration refused for a seven-character password (TC-07).")
figure("s02", SHOT / "s02_register_refused.png", "Registration refused for a seven-character password (TC-07)", 13.0)
lead("Implementation details",
     "AccountService.register checks the username pattern, the password length, the confirmation and the "
     "uniqueness of the name (ignoring case), then stores a salted scrypt hash. Sessions expire after 30 minutes "
     "of inactivity. The redirect after login follows only local paths, so a link such as /login?next=//evil.example "
     "cannot send the user to another site (TC-14). Every POST request must carry the session's CSRF token "
     "({F:code_csrf}). The check first requires that the session has a token at all: the first version compared "
     "an empty token with an empty string and accepted it, which the tests found (defect D-01).")
code("code_csrf", "CSRF check applied to every POST request", [("src/nutrilog/__init__.py", "@app.before_request", 7)])

# F2
para(("Function 2. Profile, goal and daily energy target (UC-02; FR-03, FR-04; BR-02, BR-03)", True), keep=True)
lead("Function description", "The Member enters a profile and a goal. The page shows how the target is "
                             "calculated, step by step, next to the form.")
lead("Input/output", "Input: sex, age, height, weight, activity level, goal type, weekly rate and target weight. "
                     "Output: the saved profile and goal with the daily target, or a refusal naming the field or "
                     "the rule (BR-03a, b or c).")
lead("Screenshots/interfaces", "{F:s04} shows the saved profile of lan_nguyen: BMR 1,306 kcal × 1.375 = 1,795 "
                               "kcal, minus 550 kcal for 0.5 kg a week, gives a target of 1,245 kcal. {F:s05} "
                               "shows the same profile with a rate of 1.5 kg a week, refused by BR-03a.")
figure("s04", SHOT / "s04_profile.png", "Profile and goal page with the target breakdown", 14.0)
figure("s05", SHOT / "s05_profile_refused.png", "Goal refused by rule BR-03a for a loss of 1.5 kg per week", 14.0)
lead("Implementation details",
     "GoalService.validate_profile parses each field with its range. GoalService.plan_goal computes the target and "
     "applies the three checks of BR-03 in order ({F:code_br03}). Each refusal is a ValidationError that carries "
     "the field and a message, which the view shows; the service knows nothing about web pages. Only when both "
     "the profile and the goal are valid does ProfileRepository.save_with_goal write them, in one transaction, "
     "so a refused goal leaves no half-saved profile (TC-19).")
code("code_br03", "Plausibility checks of rule BR-03 in GoalService.plan_goal",
     [("src/nutrilog/services.py", 'if goal_type == "lose" and weekly_rate > cls.MAX_LOSS_PER_WEEK', 13)])

# F3
para(("Function 3. Meal logging, editing and deletion (UC-03; FR-06, FR-07, FR-13; BR-01)", True), keep=True)
lead("Function description", "The Member searches the food database, enters the grams in the row of the food "
                             "and saves. Entries can be edited or deleted from the dashboard.")
lead("Input/output", "Input: date, meal type, search text, grams (1–2,000). Output: the entry with its energy and "
                     "macronutrients, shown on the dashboard, or a message naming the field.")
lead("Screenshots/interfaces", "{F:s06} shows a search for \"cơm\" while logging lunch. {F:s07} shows the "
                               "dashboard after saving 180 g of cooked white rice (130 kcal per 100 g gives 234 "
                               "kcal); the day is now 192 kcal over the target, shown in red. {F:s08} shows the "
                               "edit page of another entry.")
figure("s06", SHOT / "s06_meal_search.png", "Searching the food database for \"cơm\" while logging lunch", 14.0)
figure("s07", SHOT / "s07_meal_logged.png", "Dashboard after logging 180 g of cooked white rice", 14.0)
figure("s08", SHOT / "s08_meal_edit.png", "Editing a meal entry", 13.0)
lead("Implementation details",
     "The search uses SQLite's instr with a casefold function registered from Python, because SQLite's own lower() "
     "only folds ASCII letters; this is what lets \"CƠM\" find \"Cơm trắng\" (NFR-08). The values of a portion are "
     "computed by NutritionService ({F:code_br01}) and copied into the entry. When an entry is edited, its values "
     "are scaled from the entry itself, not from the food, so an Administrator's later change to the food does "
     "not alter past records.")
code("code_br01", "Portion and per-serving calculation of rule BR-01 in NutritionService",
     [("src/nutrilog/services.py", "def for_portion(cls, food: FoodItem, grams: float)", 20)])

# F4
para(("Function 4. Workout logging (UC-04; FR-08)", True), keep=True)
lead("Function description", "The Member logs an exercise and its duration; the energy spent is estimated.")
lead("Input/output", "Input: date, one of ten exercise types, minutes (1–600). Output: the workout with its "
                     "estimated energy, or a message. If no body weight is known, the Member is sent to the "
                     "profile page first (TC-25).")
lead("Screenshots/interfaces", "{F:s09} shows the workout form and the recent workouts of lan_nguyen.")
figure("s09", SHOT / "s09_workouts.png", "Workout log with energy estimated from MET values", 14.0)
lead("Implementation details",
     "WorkoutService.estimate_kcal returns MET × weight × minutes ÷ 60, rounded. The weight is the latest "
     "measurement on or before the workout date, or else the profile weight. MET values for the ten exercise "
     "types follow the 2011 Compendium [@met]. Workouts are shown on the dashboard but not added back to the "
     "remaining energy, because the activity factor in BR-02 already counts planned exercise.")

# F5
para(("Function 5. Daily summary, weight and progress (UC-05; FR-09 to FR-11, FR-14; BR-04)", True), keep=True)
lead("Function description", "The dashboard shows one day; the progress page shows the last 30 days and the "
                             "weekly summary, and records body weight.")
lead("Input/output", "Input: a date (default today); a body weight and its date. Output: target, intake, "
                     "remaining energy, exercise, streak, adherence, the meals and workouts of the day ({F:s03}); "
                     "the 30-day intake chart against the target, the weight chart and the weekly summary "
                     "({F:s10}).")
lead("Screenshots/interfaces", "{F:s10} shows the progress page of lan_nguyen: a streak of 7 days, an "
                               "adherence of 93% (28 of 30 days logged), and a weight change of −0.2 kg this week.")
figure("s10", SHOT / "s10_progress.png", "Progress page: 30-day intake chart, weight chart and weekly summary", 14.0)
lead("Implementation details",
     "ProgressService computes the daily summary, the streak, the adherence and the weekly summary from plain "
     "Python values, so they are unit-tested without a database (TC-05). The charts are SVG drawn on the server "
     "instead of the Chart.js library planned in the proposal [@chartjs]: two simple charts did not justify a "
     "JavaScript library, and the page works without internet access. A data table under the charts gives the "
     "same values for screen readers. Recording a weight twice on one date replaces the first value.")

# F6
para(("Function 6. Recipes (UC-06; FR-12; BR-01)", True), keep=True)
lead("Function description", "The Member builds a recipe from up to eight foods, sees its values per serving and "
                             "logs one serving as a meal.")
lead("Input/output", "Input: name, servings (1–50), foods and grams. Output: the recipe with its total and "
                     "per-serving values; a meal entry of one serving.")
lead("Screenshots/interfaces", "{F:s11} shows the recipe list. {F:s12} shows a new recipe for two servings with "
                               "five ingredients (800 g, 676 kcal in total), and {F:s13} the saved recipe with "
                               "338 kcal per serving.")
figure("s11", SHOT / "s11_recipes.png", "Recipe list", 13.0)
figure("s12", SHOT / "s12_recipe_new.png", "Building the recipe \"Bún tôm rau sống\" with five ingredients", 13.0)
figure("s13", SHOT / "s13_recipe_detail.png", "Saved recipe with values per serving", 13.0)
lead("Implementation details",
     "NutritionService.per_serving sums the ingredients and rounds once at the end, which avoids rounding errors "
     "that would come from rounding each ingredient. RecipeRepository.add writes the recipe and its ingredients in "
     "one transaction; a recipe with an ingredient that does not exist writes nothing (TC-28). A logged serving "
     "stores the weight of one serving (total grams ÷ servings), so it can be edited in grams like any entry.")

# F7
para(("Function 7. Food database (UC-07; FR-05)", True), keep=True)
lead("Function description", "The Administrator lists, adds, edits, deactivates and reactivates foods.")
lead("Input/output", "Input: name and values per 100 g. Output: the updated list, or a message naming the field. "
                     "A Member who opens these pages receives 403 Forbidden (TC-18).")
lead("Screenshots/interfaces", "{F:s15} shows the food list with 63 foods. {F:s16} shows a food refused because "
                               "950 kcal per 100 g exceeds the limit (TC-09).")
figure("s15", SHOT / "s15_admin_foods.png", "Food database maintained by the Administrator", 14.0)
figure("s16", SHOT / "s16_admin_food_refused.png", "Food refused because 950 kcal per 100 g exceeds the limit "
                                                     "(TC-09)", 13.0)
lead("Implementation details",
     "NutritionService.validate_food checks the energy range and that protein, carbohydrate and fat do not exceed "
     "100 g in total; FoodRepository.name_taken refuses a duplicate name, ignoring case. Deactivation hides a food "
     "from search and recipes but keeps it for the entries that refer to it (TC-21).")

# F8
para(("Function 8. Ownership of data (FR-13, NFR-03)", True), keep=True)
lead("Function description", "A Member can see and change only their own entries, workouts, weights and recipes.")
lead("Input/output", "Input: any URL with the id of a record. Output: the record if it belongs to the Member; "
                     "otherwise 404 Not found, so that the existence of other Members' records is not revealed.")
lead("Screenshots/interfaces", "{F:s14} shows lan_nguyen opening the edit page of an entry that belongs to "
                               "minh_tran.")
figure("s14", SHOT / "s14_not_found.png", "Another Member's meal entry returns Not found (TC-11)", 13.0)
lead("Implementation details",
     "Ownership is enforced in the SQL itself: the repository looks a record up by its id and the user's id "
     "together ({F:code_owner}), and update and delete statements carry the same condition. A view cannot forget "
     "the check by mistake, because there is no repository method that fetches a Member's record by id alone.")
code("code_owner", "Ownership check: the entry is looked up by its id and the user's id together",
     [("src/nutrilog/views.py", "def _own_meal(entry_id: int) -> MealEntry:", 5),
      ("src/nutrilog/repositories.py", "def get(self, entry_id: int, user_id: int) -> MealEntry | None:", 3)])

H3("3.3.3 Unimplemented or Incomplete Functions")
lead("Planned functions not completed",
     "All 14 functional requirements are implemented. The items in {T:unimpl} were planned in the proposal or "
     "required by the course and were not completed.")
table("unimpl", "Planned items not completed", ["Item", "Planned in", "What exists", "Reason"], [
    ["Release tags v0.1 and v0.2", "Proposal Section 2.4; Guidelines Section 7",
     "Tag v1.0 on the submitted commit only", "The work was not done in those weeks. Tags created now would carry "
                                               "today's date and misrepresent the history."],
    ["Commits spread over the term", "Guidelines Sections 6.2 and 7", "One skeleton commit on 22/10/2026; the "
                                                                     "application on 03/12/2026",
     "Development started late; the history is reported as it is ({T:timeline})."],
    ["Wireframes", "Proposal Section 1.5", "Screenshots of the built pages (Section 3.2.4)",
     "The pages were built directly; wireframes drawn afterwards would not be design evidence."],
    ["Comparison with two existing applications", "Proposal Section 1.4", "None", "Not done in the time "
                                                                                  "available."],
    ["Portability check on Ubuntu (NFR-06)", "Proposal NFR-06", "Fresh-clone check on Windows 11",
     "No Ubuntu machine was used. The README gives the Ubuntu commands, which are untested."],
    ["Food and MET values checked one by one", "Proposal Section 3.1 (seed data)",
     "63 foods and 10 exercise types entered by hand", "The values were not compared entry by entry with "
                                                       "FoodData Central [@fdc] or the Compendium [@met]. They are "
                                                       "demonstration data, not reference data."],
], [3.6, 3.3, 4.2, 5.4], size=10)
lead("Reasons and limitations",
     "The common reason is time: the proposal was submitted in Week 10 and the application was written in one "
     "day. The Must scope was built first, as the proposal's risk plan required, and nothing was dropped from "
     "the functional scope.")

H3("3.3.4 Other Deliverables")
lead("APIs",
     "NutriLog has no public API: the server renders HTML pages, and the form endpoints are listed in {T:routes}. "
     "Two command-line commands are provided: flask create-admin and flask seed.")
lead("Documentation", "{T:deliv} lists the documents and supporting files in the repository " + REPO + ".")
table("deliv", "Other deliverables in the repository", ["Path", "Content"], [
    ["README.md", "Run guide for Windows and Ubuntu, sample accounts, configuration, status"],
    ["requirements.txt, requirements-dev.txt", "Pinned dependencies for the application and for the diagram script"],
    [".env.example", "The two optional settings (secret key, database path); no secret is committed"],
    ["src/nutrilog/schema.sql", "The database schema, applied at every start"],
    ["src/nutrilog/cli.py, seed_data.py", "create-admin and seed commands; 63 foods, 10 exercise types, three "
                                          "Members with 730 days of synthetic data"],
    ["tests/", "52 automated tests"],
    ["docs/test-log.md", "Test results, defect D-01, NFR measurements"],
    ["docs/changes-from-proposal.md, docs/proposal-feedback.md", "Differences from the proposal; the lecturer's "
                                                                 "feedback and the action taken"],
    ["docs/diagrams/", "make_diagrams.py and the 11 diagrams of this report"],
    ["docs/screenshots/", "capture.py and the 16 screenshots of this report"],
    ["docs/report/", "build_report.py builds this report from the course template; check_report.py checks its "
                     "numbering, cross-references and citations"],
    ["docs/submission-checklist.md", "The self-check of Section 12 of the Guidelines"],
], [6.0, 10.5], size=10)
lead("Deployment files",
     "The application runs locally with Flask's development server, which the README starts with one command. "
     "There is no production deployment, Dockerfile or hosted instance; public deployment is out of scope.")
lead("Supporting materials", "The seed command, the diagram script and the screenshot script let anyone rebuild "
                             "the data, the diagrams and the screenshots of this report from a fresh clone.")

H2("3.4 Testing and Evaluation")
H3("3.4.1 Testing Process")
lead("Test cases",
     "{T:tc} lists 32 test cases. TC-01 to TC-12 are the test cases planned in the proposal; TC-13 to TC-29 were "
     "added while the application was built; TC-30 to TC-32 are manual checks of non-functional requirements. "
     "Every automated test case names the test function that runs it, listed in Appendix D.")
TC = [
    ["TC-01", "BMR for a man (BR-02)", "None", "Man, 30 y, 175 cm, 70 kg", "1,648.75, shown as 1,649 kcal",
     "1,648.75; 1,649 kcal", "Pass"],
    ["TC-02", "Refuse loss above 1 kg/week (BR-03a)", "Man, 90 kg", "Lose 1.5 kg/week, target 80 kg",
     "Refused; message names BR-03a", "As expected ({F:s05})", "Pass"],
    ["TC-03", "Portion values (BR-01)", "Food of 250 kcal/100 g", "150 g", "375 kcal", "375 kcal", "Pass"],
    ["TC-04", "Zero amount refused (FR-07)", "Member logged in", "0 g of rice", "\"Amount must be between 1 and "
                                                                             "2000 g\"; nothing stored",
     "As expected", "Pass"],
    ["TC-05", "Streak and adherence (BR-04)", "Days 1–3 logged, day 4 not", "Day 3; period days 1–4",
     "Streak 3; adherence 75%", "3; 0.75", "Pass"],
    ["TC-06", "BMR for a woman (BR-02)", "None", "Woman, 25 y, 165 cm, 60 kg", "1,345.25 kcal", "1,345.25 kcal",
     "Pass"],
    ["TC-07", "Short password refused (FR-01)", "Registration page", "Password \"abc1234\" (7 characters)",
     "HTTP 400; message names the password rule", "As expected ({F:s02})", "Pass"],
    ["TC-08", "Height out of range (FR-03)", "None", "Height 99 cm", "Refused; field Height named",
     "As expected", "Pass"],
    ["TC-09", "Food energy limit (FR-05)", "Administrator logged in", "950 kcal per 100 g",
     "HTTP 400; \"Energy must be between 0 and 900\"", "As expected ({F:s16})", "Pass"],
    ["TC-10", "Recipe per serving (FR-12)", "None", "Recipe of 600 kcal, 3 servings", "200 kcal per serving",
     "200 kcal", "Pass"],
    ["TC-11", "Other Member's entry hidden (FR-13)", "alice has an entry; bob logged in",
     "bob opens /meals/<id>/edit", "404 Not found", "404 ({F:s14})", "Pass"],
    ["TC-12", "Minimum target for a woman (BR-03b)", "Woman, 25 y, 150 cm, 50 kg, sedentary",
     "Lose 0.5 kg/week (target 832 kcal)", "Refused; message names BR-03b", "As expected", "Pass"],
    ["TC-13", "CSRF token required (NFR-03)", "New session without a token", "POST /login without csrf_token",
     "HTTP 400", "First run: accepted (defect D-01). After the fix: 400", "Fail, then Pass"],
    ["TC-14", "No redirect to another site", "Login page", "next=//evil.example", "Redirect to /",
     "Redirect to /", "Pass"],
    ["TC-15", "Duplicate username, any case", "alice exists", "Register \"ALICE\"", "HTTP 400; \"already taken\"",
     "As expected", "Pass"],
    ["TC-16", "Login failure message", "alice exists", "Wrong password", "HTTP 401; \"Invalid username or "
                                                                         "password\"", "As expected", "Pass"],
    ["TC-17", "Passwords hashed (NFR-03)", "alice registered", "Read app_user", "Hash starts with scrypt:; no "
                                                                                "clear text", "As expected", "Pass"],
    ["TC-18", "Admin pages closed to Members", "alice logged in", "GET /admin/foods", "403 Forbidden", "403",
     "Pass"],
    ["TC-19", "Refused goal saves nothing (NFR-04)", "No profile", "Lose 1.5 kg/week", "HTTP 400; profile "
                                                                                       "table empty",
     "As expected", "Pass"],
    ["TC-20", "Vietnamese search (NFR-08)", "Foods seeded", "\"CƠM\"; \"ức\"", "Finds Cơm trắng; finds Ức gà",
     "As expected", "Pass"],
    ["TC-21", "Deactivated food (UC-07)", "alice logged rice; admin deactivates rice", "Search \"cơm\"; log "
                                                                                      "rice again",
     "No match; old entry kept; new log refused with a message", "As expected", "Pass"],
    ["TC-22", "Editing rescales values (FR-13)", "Entry 100 g, 130 kcal", "200 g, dinner",
     "200 g, 260 kcal, dinner", "200 g, 260 kcal, dinner", "Pass"],
    ["TC-23", "Other Member cannot edit", "alice's entry of 100 g", "bob posts 999 g", "404; still 100 g",
     "As expected", "Pass"],
    ["TC-24", "Other Member cannot delete", "alice's entry and recipe", "bob deletes entry; opens and deletes "
                                                                        "recipe", "404 three times; data kept",
     "As expected", "Pass"],
    ["TC-25", "Workout needs a weight (FR-08)", "No profile or weight", "30 min, MET 9.8; then weight 70 kg",
     "Sent to profile; then about 343 kcal", "As expected", "Pass"],
    ["TC-26", "Weight out of range", "Member logged in", "25 kg", "\"Weight must be between 30 and 300 kg\"",
     "As expected", "Pass"],
    ["TC-27", "Recipe built and logged (FR-12)", "Two foods", "300 g + 200 g, 2 servings; log one",
     "360 kcal per serving; entry of 250 g", "\"Cơm gà (1 serving)\", 250 g, 360 kcal", "Pass"],
    ["TC-28", "Recipe in one transaction (NFR-04)", "Member logged in", "Ingredient id 999", "HTTP 400; no recipe "
                                                                                             "stored",
     "As expected", "Pass"],
    ["TC-29", "No server error on bad input (NFR-05)", "Member logged in", "Invalid values in seven forms and URLs",
     "Every status below 500", "As expected", "Pass"],
    ["TC-30", "Meal in four interactions (NFR-02)", "lan_nguyen on the dashboard", "Log meal, type XOÀI, 200 g, "
                                                                                   "Save", "At most 4 interactions",
     "4; entry of 120 kcal shown", "Pass (manual)"],
    ["TC-31", "Response time (NFR-01)", "minh_tran with 5,283 entries", "20 requests per page",
     "Under 1 s", "Slowest 29.2 ms ({T:perf})", "Pass (measured)"],
    ["TC-32", "Fresh clone (NFR-06)", "Windows 11, Python 3.12.10", "Clone, install, test, seed, run",
     "Tests pass; application starts", "52 passed; login page HTTP 200", "Pass (Windows only)"],
]
table("tc", "Test cases", ["ID", "Purpose", "Precondition", "Input", "Expected result", "Actual result",
                           "Pass/ fail"], TC, [1.3, 2.7, 2.5, 2.7, 3.0, 2.8, 1.5], size=8.5)
lead("Testing methods",
     "Three methods were used. Unit tests in tests/test_rules.py exercise the business rules on domain objects, "
     "with no database or web page, including boundary values such as exactly 1.0 kg a week (accepted) and amounts "
     "of 0, −5 and 2,000.5 g (refused). Integration tests in tests/test_web.py drive the application through "
     "Flask's test client with a fresh temporary database for each test, logging in as different users to test "
     "ownership; a helper reads the CSRF token from each form as a browser would. Manual checks cover what the "
     "test client cannot: the four-interaction walkthrough (NFR-02), response times (NFR-01) and the fresh "
     "clone (NFR-06).")
lead("Results",
     f"On {DATE}, all 52 automated tests passed (Windows 11, Python 3.12.10). One defect was found and fixed "
     "({T:defects}). {T:perf} gives the response times measured with the seed data; the figures exclude network "
     "and browser rendering time.")
table("defects", "Defect found and fixed", ["ID", "Found by", "Defect", "Fix"], [
    ["D-01", "TC-13 (test_post_without_csrf_token_is_rejected)", "A POST from a new session without a CSRF token "
                                                                 "was accepted: the session had no token, and an "
                                                                 "empty string equals an empty string.",
     "The check now fails when the session has no token ({F:code_csrf})."],
], [1.3, 4.2, 6.0, 5.0], size=10)
table("perf", "NFR-01 response times (20 requests per page, Member minh_tran)", ["Page", "Median", "Slowest"], [
    ["Dashboard /", "4.8 ms", "29.2 ms"],
    ["Progress /progress (30-day charts)", "5.1 ms", "17.2 ms"],
    ["Meal search /meals/new?q=c", "3.1 ms", "12.9 ms"],
    ["Workouts /workouts", "3.2 ms", "8.4 ms"],
], [8.5, 4.0, 4.0])

H3("3.4.2 System Evaluation")
lead("Advantages and strengths", "")
bullet("The rules sit in one layer and are tested directly: 28 unit tests cover BR-01 to BR-04 and the other "
       "calculations, including "
       "boundaries and refusals.")
bullet("Every refusal names the field and the rule, and no invalid input in the tests produced a server error.")
bullet("Privacy is enforced in the SQL, and three tests show that one Member cannot read, change or delete another "
       "Member's data.")
bullet("Past records are stable: entries keep a copy of their values, and foods are deactivated, not deleted.")
bullet("The diagrams are generated from the code and the schema, so they match the submitted repository.")
bullet("Pages respond in under 30 ms with two years of data, and the application needs no internet access.")
lead("Limitations and weaknesses", "")
bullet("The Git history does not show work across the term; it shows a skeleton in October and the application "
       "in one day in December. v0.1 and v0.2 do not exist.")
bullet("No users were interviewed or observed, so the user needs are assumptions and usability was checked only "
       "by the student.")
bullet("The seed food and MET values were entered by hand and have not been verified one by one against their "
       "sources; they must not be used as reference data.")
bullet("The goal limits and activity factors are design choices; the 7,700 kcal per kilogram rule overstates "
       "long-term weight change [@hall].")
bullet("The application was tested on Windows only and runs on Flask's development server; it is not ready for "
       "public deployment (no HTTPS configuration, no rate limiting of login attempts).")
bullet("A large part of the code was written with an AI assistant (Appendix B). The student must be able to "
       "explain every part on request, as the course requires [@guidelines].")

H3("3.4.3 Comparison Between Theory and Practice")
lead("Application of academic knowledge in practical work",
     "The layered architecture of the self-study pack [@pack] was applied strictly: the test for NFR-07 is simply "
     "that services.py imports nothing from the database or template modules. The Repository pattern [@fowler] "
     "made ownership a property of the data-access layer instead of a check repeated in each page. Database theory "
     "was applied through keys, CHECK constraints that repeat the validation rules, and transactions for every "
     "multi-row save.")
lead("Differences between theoretical models and real-world implementation",
     "Some decisions in the proposal changed when the application was built. {T:changes} lists them with the "
     "reasons. In each case the requirement stayed the same and the way of meeting it changed.")
table("changes", "Differences between the proposal and the built system", ["Proposal", "Built", "Reason"], [
    ["Charts with Chart.js [@chartjs]", "SVG charts drawn by the server, with a data table", "Two simple charts did "
                                                                                             "not justify a library; "
                                                                                             "works offline"],
    ["Profile and goal saved as two records", "Saved in one transaction", "A refused goal must save nothing "
                                                                          "(UC-02, 4a)"],
    ["Energy remaining (FR-09)", "Target − intake; workouts shown but not added back", "The activity factor "
                                                                                       "already counts exercise"],
    ["Editing an entry (FR-13)", "Values scaled from the entry itself", "Past entries must not change when a food "
                                                                        "changes"],
    ["Logged recipe", "Stores the weight of one serving and the per-serving values", "Lets the entry be edited in "
                                                                                     "grams"],
    ["Repository skeleton of 22/10/2026 (FastAPI, PostgreSQL)", "Flask and SQLite", "The proposal chose Flask "
                                                                                    "and SQLite"],
    ["No protection against forged requests", "CSRF token on every form; local redirects only",
     "Basic security for forms that change data [@owasp_csrf]"],
], [5.0, 5.5, 6.0], size=10)

# =================================================================== CHAPTER 4

H1("CHAPTER 4: CONCLUSION")
H2("4.1 Summary")
lead("Summary of completed work",
     "NutriLog was built as proposed: a layered Flask and SQLite web application with seven use cases, two roles, "
     "ten domain classes, four business rules and 14 functional requirements, all implemented. It has 52 "
     "automated tests that pass, 32 documented test cases, generated UML, ERD and data flow diagrams that match "
     "the code, and a run guide verified from a fresh clone on Windows.")
para("The lecturer marked the proposal 7/10 and listed five points to improve. The Guidelines state that the "
     "final report is marked partly on whether that feedback was used [@guidelines]. {T:feedback} records each "
     "point and the action taken.")
table("feedback", "Lecturer feedback on the proposal and the action taken", ["#", "Feedback", "Action"], [
    ["1", "Submitted very late (19–20/11/2026, Week 10)", "Cannot be changed. Stated in Sections 1.3 and 3.3.3 "
                                                         "without excuse."],
    ["2", "The plan covered 10 days, not 10 weeks", "Cannot be changed for the past. {T:timeline} shows the actual "
                                                   "dates from Git next to the plan; no weekly rows are invented."],
    ["3", "No use-case diagram or other figures", f"Chapter 3 has {len(FIGURES['3'])} numbered figures: "
                                                  "decomposition, use-case, architecture, class, sequence, data flow "
                                                  "and ER diagrams, code excerpts and screenshots, each referred to "
                                                  "in the text."],
    ["4", "Table numbering errors (\"Table .\", Table 2 before Table 1)", "Caption numbers are now fixed text "
                                                                          "assigned by the build script in order, "
                                                                          "and a check script confirms that every "
                                                                          "number appears once, in order, and that "
                                                                          "every reference has a caption."],
    ["5", "Repository creation date stated as 20/11", "Corrected: the repository was created on 22/10/2026 "
                                                      "(Section 1.3, {T:timeline})."],
], [0.8, 5.4, 10.3], size=10)
lead("Achievements and outcomes", "")
bullet("All Must, Should and Could requirements of the proposal are implemented and tested.")
bullet("The business rules are enforced in one layer, with refusals that name the rule.")
bullet("Each Member's data is protected by ownership checks in the SQL, CSRF tokens and hashed passwords.")
bullet("The design documentation is generated from the code, so it cannot drift from it.")
lead("Limitations and future work",
     "The limitations are those of Section 3.4.2. Future work, in order of value: verify each seed food against "
     "FoodData Central and record its source id; test with a few real users and measure the time to log a day; "
     "test on Ubuntu; add login rate limiting and HTTPS for any deployment; and let Members export their data.")

H2("4.2 Knowledge and Skills Gained")
lead("Technical skills",
     "Structuring a web application in layers so that its rules can be tested without the web; designing a "
     "relational schema with constraints, cascades and transactions; storing passwords and protecting forms; "
     "writing unit and integration tests from requirements, including boundary and negative cases; and generating "
     "design diagrams from code.")
lead("Professional skills",
     "Reporting a project honestly when it did not follow its plan: stating the real dates, listing what was not "
     "done, and declaring the use of an AI assistant with the parts it produced. Responding point by point to a "
     "reviewer's feedback.")
lead("Practical experience",
     "Building the Must scope first under time pressure; checking a project from a fresh clone; and reviewing "
     "AI-assisted code against the requirements and the tests before submitting it.")

# =================================================================== APPENDICES

H1("APPENDICES")
H2("Appendix A. Use-Case Specifications")
para("Each use case lists its actor, related requirements, precondition, main flow, alternative flows and "
     "postcondition, updated to the behaviour of the submitted version. Alternative flows are numbered after the "
     "main-flow step they replace.")
UCS = [
    ("UC-01 Register and log in",
     "Actor: Visitor (becomes a Member), Member, Administrator. Related: FR-01, FR-02. Precondition: none for "
     "registration; an account exists for login. Main flow: (1) the Visitor opens the registration form and enters "
     "a username and a password twice; (2) the system checks the username pattern, the password length and that "
     "the username is unused, ignoring case; (3) the system stores a salted hash, creates the Member and starts a "
     "session; (4) the profile page opens with a welcome message. Alternatives: 2a. Rule broken or username taken: "
     "refused with HTTP 400 and the rule named. 4a. At login, a wrong username or password: \"Invalid username or "
     "password\", HTTP 401, without saying which part was wrong. Postcondition: the account exists and the user "
     "is logged in. Administrators are created only by flask create-admin."),
    ("UC-02 Set profile and goal",
     "Actor: Member. Related: FR-03, FR-04; BR-02, BR-03. Precondition: logged in. Main flow: (1) the Member enters "
     "sex, age, height, weight and activity level; (2) the Member chooses lose, maintain or gain with a weekly "
     "rate and a target weight; (3) the system validates each range; (4) the system computes the target (BR-02) "
     "and checks BR-03; (5) the profile and goal are saved in one transaction and the target is shown with its "
     "breakdown. Alternatives: 3a. A value out of range: refused, field named. 4a. BR-03 fails: refused with "
     "BR-03a, b or c named; nothing is saved. 2a. Maintain: the rate and target weight are ignored. Postcondition: "
     "profile and goal saved; the dashboard uses the new target."),
    ("UC-03 Log a meal",
     "Actor: Member. Related: FR-06, FR-07, FR-13; BR-01. Precondition: logged in. Main flow: (1) the Member opens "
     "Log meal and chooses the date and meal type; (2) the Member types part of a food name and searches; (3) the "
     "Member enters grams in the row of a food and saves; (4) the system computes the values (BR-01), stores the "
     "entry with a copy of its values and shows the dashboard of that date. Alternatives: 2a. No food matches: the "
     "page says that new foods are added by the Administrator and links to Build a recipe (UC-06). 3a. Grams "
     "outside 1–2,000 or not a number: refused, field named. Extensions: the Member edits an entry (values scaled "
     "from the entry) or deletes it. A request for another Member's entry returns 404. Postcondition: the entry is "
     "saved and included in the day's totals."),
    ("UC-04 Log a workout",
     "Actor: Member. Related: FR-08. Precondition: logged in. Main flow: (1) the Member chooses the date, an "
     "exercise and the minutes; (2) the system validates the values; (3) the system takes the latest weight on or "
     "before the date, else the profile weight, and estimates MET × weight × hours; (4) the workout is saved and "
     "the dashboard shows it. Alternatives: 2a. Minutes outside 1–600: refused. 3a. No weight known: the Member is "
     "sent to the profile page with a message. Postcondition: the workout is saved."),
    ("UC-05 View daily summary, weight and progress",
     "Actor: Member. Related: FR-09 to FR-11, FR-14; BR-04. Precondition: logged in. Main flow: (1) the Member "
     "opens the dashboard for a date; (2) the system shows target, intake, remaining energy, exercise, streak and "
     "adherence, and the day's meals and workouts; (3) the Member opens Progress and sees the 30-day charts and "
     "the weekly summary; (4) the Member records a body weight. Alternatives: 2a. No target yet: the dashboard "
     "asks the Member to set the profile and goal. 4a. Weight outside 30–300 kg: refused. 4b. A weight already "
     "exists for the date: it is replaced. Postcondition: only a weight record may have changed."),
    ("UC-06 Build a recipe and log it",
     "Actor: Member. Related: FR-12; BR-01. Precondition: logged in; active foods exist. Main flow: (1) the Member "
     "enters a name and the servings; (2) the Member chooses up to eight foods with grams; (3) the system "
     "validates and computes the values per serving; (4) the recipe and its ingredients are saved in one "
     "transaction; (5) the Member logs one serving for a date and meal. Alternatives: 1a. Servings outside 1–50 or "
     "a name already used: refused. 2a. An ingredient not found, repeated, or with grams out of range: refused; "
     "nothing is saved. Postcondition: the recipe is stored; a logged serving is a meal entry. Deleting a recipe "
     "keeps the meals already logged from it."),
    ("UC-07 Maintain the food database",
     "Actor: Administrator. Related: FR-05, FR-02. Precondition: logged in as Administrator. Main flow: (1) the "
     "Administrator opens Food database and chooses to add or edit a food; (2) enters the name and values per "
     "100 g; (3) the system checks the energy range, the sum of macronutrients and the uniqueness of the name; "
     "(4) the food is saved. Alternatives: 3a. A value out of range or a duplicate name: refused, field named. 4a. "
     "The Administrator deactivates a food: it disappears from search and recipes, and existing entries keep "
     "their values. Postcondition: the food list is updated; past entries are unchanged."),
]
for title, text in UCS:
    para((title, True), after=2, keep=True)
    para(text, after=8)

H2("Appendix B. Declaration of AI-Tool Use")
para("{T:ai} follows the form in Appendix B of the Guidelines [@guidelines]. The last column must be completed "
     "by the student before submission, stating what was checked, against which source, and how.")
AI_TOOL = "Claude (AI assistant by Anthropic), used through Claude Code"
TODO = "[To be completed by the student]"
table("ai", "Declaration of AI-tool use", ["Tool", "What it was used for", "Which part of the work",
                                           "How the output was verified"], [
    [AI_TOOL, "Writing the application code: domain classes, services, repositories, views, templates, style "
              "sheet and command-line commands", "src/nutrilog", TODO],
    [AI_TOOL, "Writing the seed data, including the nutrient values of the 63 foods and the MET values of the 10 "
              "exercise types, from the assistant's general knowledge (not copied from the databases)",
     "src/nutrilog/seed_data.py, cli.py", TODO],
    [AI_TOOL, "Writing the automated tests, which found defect D-01; measuring NFR-01", "tests/, docs/test-log.md",
     TODO],
    [AI_TOOL, "Writing the scripts that draw the diagrams from the code and take the screenshots",
     "docs/diagrams, docs/screenshots", TODO],
    [AI_TOOL, "Drafting the README, the documents in docs/ and the text of this report, and building the report "
              "in the course template", "README.md, docs/, this report", TODO],
], [3.4, 5.6, 3.6, 3.9], size=10)
para("We declare that we understand every part of the submitted work and can explain it on request.")

H2("Appendix C. Individual Contribution Table")
para("{T:contrib} gives the contribution of the only member. The commit count is that of the repository at "
     "the time this report was built.")
table("contrib", "Individual contribution", ["Member", "Main responsibilities", "Main artefacts produced",
                                             "Commits", "Share of work (%)", "Signature"], [
    [f"{NAME} ({SID})", "All roles of an individual project: analysis, design, implementation, testing, report",
     "Proposal; NutriLog application; tests; diagrams; screenshots; this report",
     f"{N_COMMITS} (all commits)", "100", NAME],
    ["Total", "", "", str(N_COMMITS), "100", ""],
], [3.0, 3.8, 3.8, 2.0, 1.8, 2.1], size=10)

H2("Appendix D. Automated Test Log")
TESTS = subprocess.run([str(ROOT / ".venv/Scripts/python.exe"), "-m", "pytest", "--collect-only", "-q"], cwd=ROOT, capture_output=True,
                       text=True, encoding="utf-8").stdout
TEST_IDS = [line.strip() for line in TESTS.splitlines() if "::" in line]
assert len(TEST_IDS) >= 52, TEST_IDS
para(f"{{T:autotests}} lists the automated tests as collected by pytest. On {DATE} every test passed. The column "
     "Test case links the "
     "test to {T:tc} where it implements one.")
LINK = {"tc01": "TC-01", "tc02": "TC-02", "tc03": "TC-03", "tc04": "TC-04", "tc05": "TC-05", "tc06": "TC-06",
        "tc07": "TC-07", "tc08": "TC-08", "tc09": "TC-09", "tc10": "TC-10", "tc11": "TC-11", "tc12": "TC-12",
        "csrf": "TC-13", "redirect": "TC-14", "duplicate_username": "TC-15", "wrong_password": "TC-16",
        "stored_hashed": "TC-17", "admin_pages": "TC-18", "refused_goal": "TC-19", "vietnamese": "TC-20",
        "deactivated": "TC-21", "rescales": "TC-22", "cannot_edit": "TC-23", "cannot_delete": "TC-24",
        "needs_a_weight": "TC-25", "weight_out_of_range": "TC-26", "recipe_built": "TC-27",
        "bad_ingredient": "TC-28", "never_cause_server_error": "TC-29"}
rows = []
for i, tid in enumerate(TEST_IDS, 1):
    f, name = tid.split("::")
    tc = next((v for k, v in LINK.items() if k in name), "")
    rows.append([str(i), f.replace("tests/", ""), name, tc, "Pass"])
table("autotests", "Automated tests and their results", ["#", "File", "Test", "Test case", "Result"], rows,
      [0.9, 2.6, 9.6, 1.9, 1.5], size=8.5)

# =================================================================== REFERENCES

H1("REFERENCES")
for i, key in enumerate(CITED, 1):
    p = para(f"[{i}] {REFS[key]}", after=4, align=AL.LEFT)
    p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = Cm(1.0), Cm(-1.0)
unused = set(REFS) - set(CITED)
assert not unused, f"references never cited: {unused}"
for kind in ("F", "T"):
    leftover = list(_next_caption[kind])
    assert not leftover, f"captions never created: {leftover}"

# ---------------------------------------------------------------- fill the contents pages


def entry(anchor_el, text, indent_cm, after_el):
    p = OxmlElement("w:p")
    ppr = OxmlElement("w:pPr")
    ind = OxmlElement("w:ind")
    ind.set(qn("w:left"), str(int(indent_cm * 567)))
    sp = OxmlElement("w:spacing")
    sp.set(qn("w:after"), "60")
    ppr.append(sp), ppr.append(ind)
    p.append(ppr)
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    f = OxmlElement("w:rFonts")
    for a in ("w:ascii", "w:hAnsi", "w:cs"):
        f.set(qn(a), FONT)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "26")
    rpr.append(f), rpr.append(sz)
    r.append(rpr)
    t = OxmlElement("w:t")
    t.set(qn("xml:space"), "preserve")
    t.text = text
    r.append(t)
    p.append(r)
    after_el.addnext(p)
    return p


import docx.text.paragraph as _dp  # noqa: E402

for title, anchor, close in LISTS:
    if title == "TABLE OF CONTENTS":
        items = [(text, (lvl - 1) * 0.6) for lvl, text in HEADINGS]
    else:
        items = [(text, 0) for kind, text in CAPTIONS if kind == ("F" if "FIGURES" in title else "T")]
    last = anchor._p
    first_text, rest = items[0], items[1:]
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.set(qn("xml:space"), "preserve")
    t.text = first_text[0]
    r.append(t)
    anchor._p.append(r)
    for text, ind in rest:
        last = entry(anchor._p, text, ind, last)
    close(_dp.Paragraph(last, anchor._parent))

# ---------------------------------------------------------------- page numbers in the footer (not on the cover)

sec = d.sections[0]
sec.different_first_page_header_footer = True
footer_xml = sec.footer._element.xml
if "PAGE" not in footer_xml:
    fp = sec.footer.paragraphs[0] if sec.footer.paragraphs else sec.footer.add_paragraph()
    fp.alignment = AL.CENTER
    close = field(fp, " PAGE ")
    r = fp.add_run("1")
    close(fp)

d.core_properties.title = TITLE
d.core_properties.author = NAME
d.save(OUT)
print("saved", Path(OUT).name)
print(f"figures {sum(1 for k, _ in CAPTIONS if k == 'F')}, tables {sum(1 for k, _ in CAPTIONS if k == 'T')}, "
      f"references {len(CITED)}, commits {N_COMMITS}")
