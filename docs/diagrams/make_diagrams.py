"""Draw the report diagrams as PNG files in docs/diagrams.

Class boxes are read from src/nutrilog (dataclass fields, public methods) and ERD tables from schema.sql,
so the diagrams match the submitted code. Run from the repository root:

    .venv\\Scripts\\python -m pip install -r requirements-dev.txt
    .venv\\Scripts\\python docs\\diagrams\\make_diagrams.py
"""
from __future__ import annotations

import dataclasses
import inspect
import math
import sqlite3
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Ellipse, Polygon, Rectangle  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from nutrilog import domain, repositories, services  # noqa: E402

SANS, MONO = "Segoe UI", "Consolas"
INK, LINE = "#1f2933", "#334155"
FILL = {"domain": "#e3f1ea", "service": "#e5eefa", "repo": "#f6ecdc", "table": "#e3f1ea", "web": "#efe6f6"}
LH, CW = 15, 6.6            # line height and monospace character width, in pixels at 100 dpi


class Canvas:
    """Pixel coordinates, y pointing down. Saved at 200 dpi for print."""

    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.fig = plt.figure(figsize=(w / 100, h / 100), dpi=100)
        self.ax = self.fig.add_axes((0, 0, 1, 1))
        self.ax.set_xlim(0, w)
        self.ax.set_ylim(h, 0)
        self.ax.axis("off")

    def text(self, x, y, s, size=9, weight="normal", ha="left", va="center", style="normal", family=SANS,
             color=INK, z=5, bg=None):
        kw = {"bbox": {"fc": bg, "ec": "none", "pad": 1.5}} if bg else {}
        self.ax.text(x, y, s, fontsize=size, fontweight=weight, ha=ha, va=va, fontstyle=style, family=family,
                     color=color, zorder=z, **kw)

    def rect(self, x, y, w, h, fc="white", ec=LINE, lw=1.2, ls="-", z=1):
        self.ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=lw, ls=ls, zorder=z))

    def line(self, pts, color=LINE, lw=1.2, ls="-", z=2):
        xs, ys = zip(*pts)
        self.ax.plot(xs, ys, color=color, lw=lw, ls=ls, zorder=z, solid_capstyle="butt", dash_capstyle="butt")

    def head(self, tip, frm, kind="open", size=10):
        """Arrow head at `tip` pointing away from `frm`: open, filled, triangle (hollow) or diamond."""
        dx, dy = tip[0] - frm[0], tip[1] - frm[1]
        n = math.hypot(dx, dy) or 1
        ux, uy = dx / n, dy / n
        px, py = -uy, ux
        back = (tip[0] - ux * size, tip[1] - uy * size)
        left = (back[0] + px * size * 0.5, back[1] + py * size * 0.5)
        right = (back[0] - px * size * 0.5, back[1] - py * size * 0.5)
        if kind == "open":
            self.line([left, tip, right], lw=1.2, z=4)
        elif kind in ("filled", "triangle"):
            self.ax.add_patch(Polygon([tip, left, right], closed=True, fc=LINE if kind == "filled" else "white",
                                      ec=LINE, lw=1.2, zorder=4))
        elif kind == "diamond":
            far = (tip[0] - ux * size * 1.8, tip[1] - uy * size * 1.8)
            self.ax.add_patch(Polygon([tip, left, far, right], closed=True, fc=LINE, ec=LINE, lw=1, zorder=4))

    def save(self, name):
        self.fig.savefig(OUT / f"{name}.png", dpi=200, facecolor="white")
        plt.close(self.fig)
        print("wrote", OUT / f"{name}.png")


# ---------------------------------------------------------------- boxes and connectors

class Box:
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h

    def anchor(self, side, frac=0.5):
        return {"left": (self.x, self.y + self.h * frac), "right": (self.x + self.w, self.y + self.h * frac),
                "top": (self.x + self.w * frac, self.y), "bottom": (self.x + self.w * frac, self.y + self.h)}[side]


def class_box(cv, x, y, name, attrs, methods=None, stereotype=None, fill="domain", width=None) -> Box:
    """UML class: name compartment, attribute compartment, optional operation compartment."""
    longest = max([len(s) for s in attrs + (methods or [])] + [len(name) * 1.15, 10])
    w = width or longest * CW + 20
    head_h = LH * (2 if stereotype else 1) + 10
    attr_h = LH * len(attrs) + 10 if attrs else 12
    meth_h = (LH * len(methods) + 10 if methods else 12) if methods is not None else 0
    cv.rect(x, y, w, head_h, fc=FILL[fill])
    cy = y + 6 + LH / 2
    if stereotype:
        cv.text(x + w / 2, cy, f"«{stereotype}»", size=8, ha="center", style="italic")
        cy += LH
    cv.text(x + w / 2, cy, name, size=10, weight="bold", ha="center")
    cv.rect(x, y + head_h, w, attr_h)
    for i, a in enumerate(attrs):
        cv.text(x + 8, y + head_h + 5 + LH * (i + 0.5), a, size=8.5, family=MONO)
    if methods is not None:
        cv.rect(x, y + head_h + attr_h, w, meth_h)
        for i, m in enumerate(methods):
            cv.text(x + 8, y + head_h + attr_h + 5 + LH * (i + 0.5), m, size=8.5, family=MONO)
    return Box(x, y, w, head_h + attr_h + meth_h)


def route(p1, s1, p2, s2, mx=None):
    """Orthogonal path between two anchors given the sides they leave from."""
    horiz = ("left", "right")
    if s1 in horiz and s2 in horiz:
        mx = mx if mx is not None else (p1[0] + p2[0]) / 2
        return [p1, (mx, p1[1]), (mx, p2[1]), p2]
    if s1 not in horiz and s2 not in horiz:
        my = (p1[1] + p2[1]) / 2
        return [p1, (p1[0], my), (p2[0], my), p2]
    if s1 in horiz:
        return [p1, (p2[0], p1[1]), p2]
    return [p1, (p1[0], p2[1]), p2]


def connect(cv, a, sa, b, sb, fa=0.5, fb=0.5, la="", lb="", label="", ls="-", head_b=None, head_a=None,
            crow_a=None, crow_b=None, mx=None):
    p1, p2 = a.anchor(sa, fa), b.anchor(sb, fb)
    pts = route(p1, sa, p2, sb, mx)
    cv.line(pts, ls=ls)
    if head_b:
        cv.head(pts[-1], pts[-2], head_b)
    if head_a:
        cv.head(pts[0], pts[1], head_a)
    for end, near, lab, crow, side in ((pts[0], pts[1], la, crow_a, sa), (pts[-1], pts[-2], lb, crow_b, sb)):
        if crow:
            crows_foot(cv, end, near, crow)
        if lab:
            off = {"left": (-6, -9, "right"), "right": (6, -9, "left"), "top": (6, -10, "left"),
                   "bottom": (6, 12, "left")}[side]
            cv.text(end[0] + off[0], end[1] + off[1], lab, size=8.5, ha=off[2], bg="white")
    if label:
        mid = pts[len(pts) // 2 - 1], pts[len(pts) // 2]
        cv.text((mid[0][0] + mid[1][0]) / 2, (mid[0][1] + mid[1][1]) / 2 - 9, label, size=8.5, ha="center",
                style="italic", bg="white")


def crows_foot(cv, end, near, kind):
    """ERD end marks: 'one' (bar), 'zero_one' (circle and bar), 'many' (three prongs), 'one_many'."""
    dx, dy = near[0] - end[0], near[1] - end[1]
    n = math.hypot(dx, dy) or 1
    ux, uy, px, py = dx / n, dy / n, -dy / n, dx / n
    at = lambda d: (end[0] + ux * d, end[1] + uy * d)  # noqa: E731
    if kind in ("many", "one_many"):
        base = at(12)
        for s in (-7, 0, 7):
            cv.line([base, (end[0] + px * s, end[1] + py * s)], z=4)
    if kind in ("one", "one_many", "zero_one"):
        b = at(16)
        cv.line([(b[0] + px * 6, b[1] + py * 6), (b[0] - px * 6, b[1] - py * 6)], z=4)
    if kind == "one":
        b = at(21)
        cv.line([(b[0] + px * 6, b[1] + py * 6), (b[0] - px * 6, b[1] - py * 6)], z=4)
    if kind == "zero_one":
        c = at(25)
        cv.ax.add_patch(Ellipse(c, 9, 9, fc="white", ec=LINE, lw=1.2, zorder=4))


# ---------------------------------------------------------------- reading the code

def type_name(t) -> str:
    return str(t).replace("typing.", "").replace("datetime.", "")


def fields_of(cls) -> list[str]:
    return [f"{f.name}: {type_name(f.type)}" for f in dataclasses.fields(cls)]


def operations_of(cls, include_dunder=()) -> list[str]:
    ops = []
    for name, member in cls.__dict__.items():
        if name.startswith("_") and name not in include_dunder:
            continue
        func = member.__func__ if isinstance(member, (staticmethod, classmethod)) else member
        if isinstance(member, property):
            ops.append(f"{name}: {type_name(inspect.signature(member.fget).return_annotation)}  «property»")
            continue
        if not inspect.isfunction(func):
            continue
        sig = inspect.signature(func)
        params = [p for p in sig.parameters if p not in ("self", "cls")]
        ret = sig.return_annotation
        ret = "" if ret is inspect.Signature.empty or ret in ("None", None) else f": {type_name(ret)}"
        prefix = "static " if isinstance(member, (staticmethod, classmethod)) else ""
        ops.append(f"{prefix}{name}({', '.join(params)}){ret}")
    return ops


def constants_of(cls) -> list[str]:
    return [f"{k} = {v!r}" if not isinstance(v, dict) else f"{k}: dict"
            for k, v in cls.__dict__.items() if k.isupper()]


# ---------------------------------------------------------------- 1. use-case diagram

def stick_actor(cv, x, y, label):
    cv.ax.add_patch(Ellipse((x, y - 34), 18, 18, fc="white", ec=LINE, lw=1.4, zorder=3))
    cv.line([(x, y - 25), (x, y + 5)], lw=1.4)
    cv.line([(x - 16, y - 14), (x + 16, y - 14)], lw=1.4)
    cv.line([(x - 13, y + 28), (x, y + 5), (x + 13, y + 28)], lw=1.4)
    cv.text(x, y + 42, label, size=10, weight="bold", ha="center")
    return (x, y - 5)


def use_case_diagram():
    cv = Canvas(1300, 760)
    cv.rect(270, 30, 760, 700, fc="#fbfcfd")
    cv.text(650, 52, "NutriLog", size=12, weight="bold", ha="center")
    cases = [("UC-01", "Register and log in"), ("UC-07", "Maintain the food database"),
             ("UC-02", "Set profile and goal"), ("UC-03", "Log a meal\n(edit or delete own entries)"),
             ("UC-06", "Build a recipe and log it"), ("UC-04", "Log a workout"),
             ("UC-05", "View daily summary,\nweight and progress")]
    pos = {}
    for i, (uc, title) in enumerate(cases):
        cx, cy = 560, 110 + i * 88
        cv.ax.add_patch(Ellipse((cx, cy), 250, 62, fc="#e5eefa", ec=LINE, lw=1.3, zorder=3))
        cv.text(cx, cy, f"{uc}\n{title}", size=9, ha="center", z=6)
        pos[uc] = (cx, cy)
    sx, sy = 880, pos["UC-03"][1]
    cv.ax.add_patch(Ellipse((sx, sy), 200, 50, fc="#f3f6f9", ec=LINE, lw=1.2, zorder=3))
    cv.text(sx, sy, "Search food\n(FR-06)", size=9, ha="center", z=6)
    cv.line([(pos["UC-03"][0] + 125, sy), (sx - 100, sy)], ls=(0, (5, 3)))
    cv.head((sx - 100, sy), (pos["UC-03"][0] + 125, sy))
    cv.text((pos["UC-03"][0] + 125 + sx - 100) / 2, sy - 10, "«include»", size=8, ha="center", style="italic", bg="white")
    a, b = pos["UC-06"], pos["UC-03"]
    cv.line([(a[0] + 60, a[1] - 29), (b[0] + 60, b[1] + 29)], ls=(0, (5, 3)))
    cv.head((b[0] + 60, b[1] + 29), (a[0] + 60, a[1] - 29))
    cv.text(a[0] + 66, (a[1] + b[1]) / 2, "«extend»\n(no food matches)", size=8, style="italic", bg="white")

    visitor = stick_actor(cv, 120, 120, "Visitor")
    member = stick_actor(cv, 120, 420, "Member")
    admin = stick_actor(cv, 1180, 150, "Administrator")
    edge = lambda uc, side: (pos[uc][0] + (-125 if side == "l" else 125), pos[uc][1])  # noqa: E731
    cv.line([visitor, edge("UC-01", "l")])
    for uc in ("UC-01", "UC-02", "UC-03", "UC-06", "UC-04", "UC-05"):
        cv.line([member, edge(uc, "l")])
    for uc in ("UC-01", "UC-07"):
        cv.line([admin, edge(uc, "r")])
    cv.text(650, 712, "Must: UC-01 to UC-05, UC-07.   Should: UC-06.   Weekly summary (FR-14, Could) is part of UC-05.",
            size=8.5, ha="center", color="#5f6c7b")
    cv.save("fig_use_case")


# ---------------------------------------------------------------- 2. layered architecture

def architecture_diagram():
    cv = Canvas(1200, 640)
    layers = [
        ("Presentation layer: Flask blueprints render Jinja2 templates", "#efe6f6",
         ["auth.py (UC-01)", "views.py (UC-02 to UC-06)", "admin.py (UC-07)", "cli.py (seed, create-admin)",
          "templates/*.html", "static/style.css", "SVG charts (views.py)"]),
        ("Business layer: no SQL, no HTML", "#e5eefa", ["AccountService", "NutritionService (BR-01)",
                                                        "GoalService (BR-02, BR-03)", "WorkoutService",
                                                        "ProgressService (BR-04)"]),
        ("Domain model", "#e3f1ea", ["User, Profile, Goal, FoodItem, Recipe, RecipeIngredient, MealEntry, "
                                     "ExerciseType, WorkoutEntry, WeightMeasurement, Nutrients"]),
        ("Data-access layer: all SQL", "#f6ecdc", ["UserRepository", "ProfileRepository", "FoodRepository",
                                                   "RecipeRepository", "MealRepository", "WorkoutRepository",
                                                   "ExerciseTypeRepository", "WeightRepository"]),
        ("Database", "#f3f6f9", ["SQLite file (schema.sql: 10 tables, foreign keys, CHECK constraints)"]),
    ]
    y = 20
    for title, fill, parts in layers:
        h = 92
        cv.rect(40, y, 1120, h, fc=fill)
        cv.text(56, y + 16, title, size=10.5, weight="bold")
        per_row = 4 if len(parts) > 5 else max(len(parts), 1)
        bw = (1120 - 32 - (per_row - 1) * 10) / per_row
        rows = math.ceil(len(parts) / per_row)
        bh = 24 if rows > 1 else 34
        for i, p in enumerate(parts):
            r, c = divmod(i, per_row)
            bx, by = 56 + c * (bw + 10), y + 32 + r * (bh + 6)
            cv.rect(bx, by, bw, bh, fc="white", z=2)
            cv.text(bx + bw / 2, by + bh / 2, p, size=8.8, ha="center", family=MONO if "." in p else SANS)
        y += h + 22
        if title != "Database":
            cv.line([(600, y - 22), (600, y)])
            if title == "Domain model":   # repositories build domain objects; the domain uses nothing below it
                cv.head((600, y - 22), (600, y), "filled", 8)
            else:
                cv.head((600, y), (600, y - 22), "filled", 8)
    cv.text(600, 615, "Arrows mean \"uses\". The presentation layer calls services for rules and repositories to load "
                      "and save; services and repositories both use the domain classes.", size=8.5, ha="center", color="#5f6c7b")
    cv.save("fig_architecture")


# ---------------------------------------------------------------- 3. domain class diagram

def domain_class_diagram():
    cv = Canvas(1640, 1010)
    d = domain
    B = {}
    B["User"] = class_box(cv, 640, 30, "User", fields_of(d.User), operations_of(d.User))
    B["Profile"] = class_box(cv, 30, 30, "Profile", fields_of(d.Profile), None)
    B["Goal"] = class_box(cv, 30, 225, "Goal", fields_of(d.Goal), None)
    B["Weight"] = class_box(cv, 1280, 30, "WeightMeasurement", fields_of(d.WeightMeasurement), None)
    B["Workout"] = class_box(cv, 1280, 240, "WorkoutEntry", fields_of(d.WorkoutEntry), None)
    B["Exercise"] = class_box(cv, 1280, 520, "ExerciseType", fields_of(d.ExerciseType), None)
    B["Meal"] = class_box(cv, 640, 330, "MealEntry", fields_of(d.MealEntry), None)
    B["Recipe"] = class_box(cv, 30, 470, "Recipe", fields_of(d.Recipe), operations_of(d.Recipe))
    B["Ingredient"] = class_box(cv, 30, 790, "RecipeIngredient", fields_of(d.RecipeIngredient), None)
    B["Food"] = class_box(cv, 640, 700, "FoodItem", fields_of(d.FoodItem), None)
    B["Nutrients"] = class_box(cv, 1080, 760, "Nutrients", fields_of(d.Nutrients),
                               operations_of(d.Nutrients, include_dunder=("__add__",)), stereotype="value object")
    c = lambda *a, **k: connect(cv, *a, **k)  # noqa: E731
    c(B["User"], "left", B["Profile"], "right", 0.25, 0.5, "1", "0..1")
    c(B["User"], "left", B["Goal"], "right", 0.55, 0.5, "1", "0..1")
    c(B["User"], "left", B["Recipe"], "right", 0.85, 0.2, "1", "*", mx=585)
    c(B["User"], "right", B["Weight"], "left", 0.3, 0.5, "1", "*")
    c(B["User"], "right", B["Workout"], "left", 0.7, 0.4, "1", "*")
    c(B["User"], "bottom", B["Meal"], "top", 0.5, 0.5, "1", "*")
    c(B["Workout"], "bottom", B["Exercise"], "top", 0.5, 0.5, "*", "1")
    c(B["Recipe"], "bottom", B["Ingredient"], "top", 0.5, 0.5, "", "1..*", head_a="diamond")
    c(B["Ingredient"], "right", B["Food"], "left", 0.5, 0.6, "*", "1")
    c(B["Meal"], "bottom", B["Food"], "top", 0.5, 0.5, "*", "0..1")
    c(B["Meal"], "left", B["Recipe"], "right", 0.6, 0.7, "*", "0..1", mx=612)
    c(B["Food"], "right", B["Nutrients"], "left", 0.4, 0.5, "", "per_100g 1", head_a="diamond")
    c(B["Meal"], "right", B["Nutrients"], "top", 0.75, 0.5, "", "nutrients 1", head_a="diamond")
    cv.text(820, 995, "Associations to User are held as user_id; MealEntry keeps a copy of the nutrient values, so "
                      "later food changes do not alter it.", size=8.5, ha="center", color="#5f6c7b")
    cv.save("fig_class_domain")


# ---------------------------------------------------------------- 4. service-layer class diagram

def service_class_diagram():
    cv = Canvas(1640, 780)
    s = services
    B = {}
    B["Account"] = class_box(cv, 30, 30, "AccountService", ["users: UserRepository"],
                             operations_of(s.AccountService), fill="service")
    B["Nutrition"] = class_box(cv, 30, 230, "NutritionService", constants_of(s.NutritionService),
                               operations_of(s.NutritionService), fill="service")
    B["Goal"] = class_box(cv, 590, 30, "GoalService", constants_of(s.GoalService), operations_of(s.GoalService),
                          fill="service")
    B["Workout"] = class_box(cv, 590, 420, "WorkoutService", [], operations_of(s.WorkoutService), fill="service")
    B["Progress"] = class_box(cv, 590, 600, "ProgressService", [], operations_of(s.ProgressService),
                              fill="service")
    B["Breakdown"] = class_box(cv, 1290, 30, "TargetBreakdown", fields_of(s.TargetBreakdown), None,
                               fill="domain")
    B["Daily"] = class_box(cv, 1290, 560, "DailySummary", fields_of(s.DailySummary),
                           operations_of(s.DailySummary), fill="domain")
    B["Weekly"] = class_box(cv, 1290, 280, "WeeklySummary", fields_of(s.WeeklySummary), None, fill="domain")
    B["VE"] = class_box(cv, 30, 640, "ValidationError", ["field: str", "message: str"], None,
                        stereotype="exception", fill="domain")
    dep = dict(ls=(0, (5, 3)), head_b="open")
    connect(cv, B["Goal"], "right", B["Breakdown"], "left", 0.3, 0.5, label="«create»", **dep)
    connect(cv, B["Progress"], "right", B["Weekly"], "left", 0.5, 0.5, label="«create»", mx=1110, **dep)
    connect(cv, B["Progress"], "right", B["Daily"], "left", 0.8, 0.5, label="«create»", mx=1180, **dep)
    connect(cv, B["Nutrition"], "bottom", B["VE"], "top", 0.3, 0.3, label="«throws»", **dep)
    cv.text(820, 765, "AccountService, GoalService and WorkoutService also raise ValidationError. Module-level helpers "
                      "parse_number, parse_choice and parse_date convert form text and name the field.",
            size=8.5, ha="center", color="#5f6c7b")
    cv.save("fig_class_services")


# ---------------------------------------------------------------- 5. repository class diagram

def repository_class_diagram():
    cv = Canvas(1640, 560)
    r = repositories
    classes = [r.UserRepository, r.ProfileRepository, r.FoodRepository, r.RecipeRepository, r.MealRepository,
               r.ExerciseTypeRepository, r.WorkoutRepository, r.WeightRepository]
    base = class_box(cv, 700, 20, "_Repository", ["conn: sqlite3.Connection"], ["__init__(conn)"],
                     stereotype="abstract", fill="repo")
    boxes, x, y, row_h = [], 20, 200, 0
    for cls in classes:
        ops = operations_of(cls)
        w = max(len(o) for o in ops + [cls.__name__]) * CW + 20
        if x + w > 1620:
            x, y = 20, y + row_h + 40
            row_h = 0
        b = class_box(cv, x, y, cls.__name__, [], ops, fill="repo", width=w)
        boxes.append(b)
        row_h = max(row_h, b.h)
        x += w + 18
    hub_y = 170
    cv.line([(base.x + base.w / 2, base.y + base.h), (base.x + base.w / 2, hub_y)])
    cv.head((base.x + base.w / 2, base.y + base.h), (base.x + base.w / 2, base.y + base.h + 20), "triangle", 14)
    xs = [b.x + b.w / 2 for b in boxes if b.y == 200]
    cv.line([(min(xs), hub_y), (max(xs), hub_y)])
    for b in boxes:
        if b.y == 200:
            cv.line([(b.x + b.w / 2, hub_y), (b.x + b.w / 2, b.y)])
        else:
            cv.line([(b.x + b.w / 2, b.y), (b.x + b.w / 2, b.y - 20), (8, b.y - 20), (8, hub_y), (min(xs), hub_y)])
    cv.text(820, 545, "Every query on personal data filters by user_id; get() returns None for another Member's "
                      "record, which the web layer turns into 404.", size=8.5, ha="center", color="#5f6c7b")
    cv.save("fig_class_repositories")


# ---------------------------------------------------------------- 6. sequence diagrams

def sequence(name, participants, steps, width=1500):
    n = len(participants)
    gap = (width - 300) / (n - 1)
    xs = {key: 150 + i * gap for i, (key, _, _) in enumerate(participants)}
    top, step = 135, 36
    height = top + 30 + step * sum(1 for s in steps if s[0] not in ("end",)) + 40
    cv = Canvas(width, int(height))
    for key, label, kind in participants:
        x = xs[key]
        if kind == "actor":
            stick_actor(cv, x, 58, label)
        else:
            bw = max(len(label) * 7.2 + 20, 110)
            cv.rect(x - bw / 2, 30, bw, 44, fc=FILL["service"] if kind == "service" else
                    FILL["repo"] if kind == "repo" else FILL["web"] if kind == "web" else "#f3f6f9")
            cv.text(x, 52, label, size=9, weight="bold", ha="center")
    y = top + 10
    frames, frame_stack = [], []
    for s in steps:
        kind = s[0]
        if kind in ("msg", "ret"):
            _, a, b, label = s
            x1, x2 = xs[a], xs[b]
            cv.line([(x1, y), (x2, y)], ls="-" if kind == "msg" else (0, (5, 3)))
            cv.head((x2, y), (x1, y), "filled" if kind == "msg" else "open", 9)
            cv.text((x1 + x2) / 2, y - 9, label, size=8.5, ha="center", bg="white",
                    family=MONO if kind == "msg" else SANS)
        elif kind == "self":
            _, a, label = s
            x = xs[a]
            cv.line([(x, y - 6), (x + 30, y - 6), (x + 30, y + 8), (x + 4, y + 8)])
            cv.head((x + 4, y + 8), (x + 30, y + 8), "filled", 8)
            cv.text(x + 36, y + 1, label, size=8.5, family=MONO, bg="white")
        elif kind == "alt":
            frame_stack.append({"y0": y - 14, "label": s[1], "elses": [], "x0": xs[s[2]] - 50, "x1": xs[s[3]] + 50})
            y += 8
        elif kind == "else":
            frame_stack[-1]["elses"].append((y - 14, s[1]))
            y += 8
        elif kind == "end":
            f = frame_stack.pop()
            f["y1"] = y - 14
            frames.append(f)
            continue
        y += step
    for f in frames:
        cv.rect(f["x0"], f["y0"], f["x1"] - f["x0"], f["y1"] - f["y0"], fc="none", z=3)
        cv.ax.add_patch(Polygon([(f["x0"], f["y0"]), (f["x0"] + 40, f["y0"]), (f["x0"] + 40, f["y0"] + 12),
                                 (f["x0"] + 32, f["y0"] + 20), (f["x0"], f["y0"] + 20)], closed=True,
                                fc="white", ec=LINE, lw=1.2, zorder=4))
        cv.text(f["x0"] + 6, f["y0"] + 10, "alt", size=8.5, weight="bold")
        cv.text(f["x0"] + 48, f["y0"] + 10, f"[{f['label']}]", size=8.5, style="italic")
        for ey, elabel in f["elses"]:
            cv.line([(f["x0"], ey), (f["x1"], ey)], ls=(0, (5, 3)), z=3)
            cv.text(f["x0"] + 8, ey + 10, f"[{elabel}]", size=8.5, style="italic")
    for key, _, kind in participants:
        cv.line([(xs[key], 76 if kind != "actor" else 116), (xs[key], y)], ls=(0, (4, 4)), color="#94a3b8", lw=1,
                z=0)
    cv.save(name)


def sequence_log_meal():
    p = [("m", "Member", "actor"), ("v", "views.meal_create", "web"), ("ns", "NutritionService", "service"),
         ("fr", "FoodRepository", "repo"), ("mr", "MealRepository", "repo"), ("db", "SQLite", "db")]
    steps = [
        ("msg", "m", "v", "POST /meals (food_id, grams, entry_date, meal_type)"),
        ("self", "v", "parse_date(); parse_choice()"),
        ("msg", "v", "ns", "parse_grams(raw)"),
        ("ret", "ns", "v", "grams"),
        ("msg", "v", "fr", "get(food_id)"),
        ("msg", "fr", "db", "SELECT * FROM food_item WHERE id = ?"),
        ("ret", "fr", "v", "FoodItem"),
        ("alt", "food exists, is active and 1 <= grams <= 2000", "m", "db"),
        ("msg", "v", "ns", "for_portion(food, grams)"),
        ("ret", "ns", "v", "Nutrients (per 100 g x grams / 100, rounded)  BR-01"),
        ("msg", "v", "mr", "add(MealEntry)"),
        ("msg", "mr", "db", "INSERT INTO meal_entry ... (values copied)"),
        ("ret", "v", "m", "302 to dashboard, \"Logged 200 g of Xoài: 120 kcal\""),
        ("else", "ValidationError (field named)"),
        ("ret", "v", "m", "302 back to the search, message names the field; nothing saved"),
        ("end",),
    ]
    sequence("fig_seq_log_meal", p, steps)


def sequence_set_goal():
    p = [("m", "Member", "actor"), ("v", "views.profile", "web"), ("gs", "GoalService", "service"),
         ("pr", "ProfileRepository", "repo"), ("db", "SQLite", "db")]
    steps = [
        ("msg", "m", "v", "POST /profile (sex, age, height, weight, activity, goal, rate, target)"),
        ("msg", "v", "gs", "validate_profile(...)"),
        ("ret", "gs", "v", "Profile (each value in range, FR-03)"),
        ("msg", "v", "gs", "plan_goal(profile, goal_type, rate, target)"),
        ("self", "gs", "breakdown(): BMR x activity factor + rate x 1,100  (BR-02)"),
        ("self", "gs", "check BR-03 a, b, c"),
        ("alt", "goal is plausible", "m", "db"),
        ("ret", "gs", "v", "Goal(daily_target_kcal)"),
        ("msg", "v", "pr", "save_with_goal(profile, goal)"),
        ("msg", "pr", "db", "BEGIN; UPSERT profile; UPSERT goal; COMMIT"),
        ("ret", "v", "m", "302, \"Your daily energy target is 2,006 kcal\""),
        ("else", "goal refused or value out of range"),
        ("ret", "gs", "v", "ValidationError(\"Goal refused (BR-03a) ...\")"),
        ("ret", "v", "m", "400, form shown again with the message; nothing saved"),
        ("end",),
    ]
    sequence("fig_seq_set_goal", p, steps, width=1400)


# ---------------------------------------------------------------- 7. ERD from schema.sql

def read_schema():
    conn = sqlite3.connect(":memory:")
    conn.executescript((ROOT / "src" / "nutrilog" / "schema.sql").read_text(encoding="utf-8"))
    tables = {}
    for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY rowid"):
        cols = conn.execute(f"PRAGMA table_info({name})").fetchall()
        fks = {r[3]: r[2] for r in conn.execute(f"PRAGMA foreign_key_list({name})")}
        uniq = set()
        for idx in conn.execute(f"PRAGMA index_list({name})"):
            if idx[2]:
                info = conn.execute(f"PRAGMA index_info({idx[1]})").fetchall()
                if len(info) == 1:
                    uniq.add(info[0][2])
        rows = []
        for _, col, typ, notnull, _, pk in cols:
            keys = ",".join(k for k, on in (("PK", pk), ("FK", col in fks), ("UQ", col in uniq)) if on)
            rows.append(f"{keys:<6} {col}: {typ}{'' if notnull or pk else '?'}")
        tables[name] = rows
    return tables


def erd():
    t = read_schema()
    cv = Canvas(1640, 1000)
    B = {}
    place = {"app_user": (640, 30), "profile": (30, 30), "goal": (30, 235), "weight_measurement": (1250, 30),
             "workout_entry": (1250, 250), "exercise_type": (1250, 560), "meal_entry": (640, 330),
             "recipe": (30, 450), "recipe_ingredient": (30, 700), "food_item": (640, 700)}
    for name, (x, y) in place.items():
        B[name] = class_box(cv, x, y, name, t[name], None, fill="table")
    assert set(B) == set(t), f"tables not placed: {set(t) - set(B)}"
    c = lambda *a, **k: connect(cv, *a, **k)  # noqa: E731
    c(B["app_user"], "left", B["profile"], "right", 0.25, 0.5, crow_a="one", crow_b="zero_one")
    c(B["app_user"], "left", B["goal"], "right", 0.55, 0.5, crow_a="one", crow_b="zero_one")
    c(B["app_user"], "left", B["recipe"], "right", 0.85, 0.2, crow_a="one", crow_b="many", mx=585)
    c(B["app_user"], "right", B["weight_measurement"], "left", 0.3, 0.5, crow_a="one", crow_b="many")
    c(B["app_user"], "right", B["workout_entry"], "left", 0.7, 0.4, crow_a="one", crow_b="many")
    c(B["app_user"], "bottom", B["meal_entry"], "top", 0.5, 0.5, crow_a="one", crow_b="many")
    c(B["exercise_type"], "top", B["workout_entry"], "bottom", 0.5, 0.5, crow_a="one", crow_b="many")
    c(B["recipe"], "bottom", B["recipe_ingredient"], "top", 0.5, 0.5, crow_a="one", crow_b="one_many")
    c(B["food_item"], "left", B["recipe_ingredient"], "right", 0.5, 0.5, crow_a="one", crow_b="many")
    c(B["food_item"], "top", B["meal_entry"], "bottom", 0.5, 0.5, crow_a="zero_one", crow_b="many")
    c(B["recipe"], "right", B["meal_entry"], "left", 0.7, 0.6, crow_a="zero_one", crow_b="many", mx=612)
    cv.text(1250, 800, "Keys:  PK primary key,  FK foreign key,\nUQ unique,  ? nullable.\n"
                       "CHECK constraints keep amounts in range,\nmeal_type in four values and dates as\n"
                       "YYYY-MM-DD (see schema.sql).", size=8.5, va="top", color="#5f6c7b")
    cv.save("fig_erd")


# ---------------------------------------------------------------- 9. functional decomposition

MODULES = [
    ("M1 Accounts", ["Register (FR-01)", "Log in / log out (FR-01)", "Create admin by CLI (FR-02)"]),
    ("M2 Profile and goal", ["Save profile (FR-03)", "Plan goal, BR-02/03 (FR-04)", "Show target breakdown"]),
    ("M3 Food database", ["Search foods (FR-06)", "Add or edit food (FR-05)", "Deactivate food (FR-05)"]),
    ("M4 Logging", ["Log meal, BR-01 (FR-07)", "Edit / delete entry (FR-13)", "Log workout (FR-08)",
                    "Record weight (FR-10)"]),
    ("M5 Summary and progress", ["Daily summary (FR-09)", "Streak, adherence (FR-11)", "30-day charts (FR-10)",
                                 "Weekly summary (FR-14)"]),
    ("M6 Recipes", ["Build recipe (FR-12)", "Values per serving", "Log one serving", "Delete recipe"]),
]


def decomposition_diagram():
    cv = Canvas(1500, 410)
    cv.rect(600, 20, 300, 44, fc=FILL["web"])
    cv.text(750, 42, "NutriLog", size=11, weight="bold", ha="center")
    bw, gap, top = 226, 16, 120
    cv.line([(750, 64), (750, 92)])
    first, last = 24 + bw / 2, 24 + 5 * (bw + gap) + bw / 2
    cv.line([(first, 92), (last, 92)])
    for i, (mod, funcs) in enumerate(MODULES):
        x = 24 + i * (bw + gap)
        cv.line([(x + bw / 2, 92), (x + bw / 2, top)])
        cv.rect(x, top, bw, 40, fc=FILL["service"])
        cv.text(x + bw / 2, top + 20, mod, size=9.5, weight="bold", ha="center")
        cv.line([(x + 14, top + 40), (x + 14, top + 40 + 58 * len(funcs) - 21)])
        for j, f in enumerate(funcs):
            fy = top + 62 + j * 58
            cv.line([(x + 14, fy + 17), (x + 30, fy + 17)])
            cv.rect(x + 30, fy, bw - 30, 34)
            cv.text(x + 30 + (bw - 30) / 2, fy + 17, f, size=8.6, ha="center")
    cv.save("fig_decomposition")


# ---------------------------------------------------------------- 10. data flow diagrams

def _process(cv, cx, cy, num, name, w=200, h=74):
    cv.ax.add_patch(Ellipse((cx, cy), w, h, fc="#e5eefa", ec=LINE, lw=1.3, zorder=3))
    cv.text(cx, cy, f"{num}\n{name}", size=9, ha="center", z=6)
    return Box(cx - w / 2, cy - h / 2, w, h)


def _store(cv, x, y, sid, name, w=250):
    cv.rect(x, y, 46, 34, fc="#f6ecdc", ec=LINE)
    cv.line([(x, y), (x + w, y)])
    cv.line([(x, y + 34), (x + w, y + 34)])
    cv.text(x + 23, y + 17, sid, size=9, weight="bold", ha="center")
    cv.text(x + 56, y + 17, name, size=8.8, family=MONO)
    return Box(x, y, w, 34)


def _flow(cv, p1, p2, label="", both=False, dy=-9):
    cv.line([p1, p2], lw=1.1)
    cv.head(p2, p1, "filled", 8)
    if both:
        cv.head(p1, p2, "filled", 8)
    if label:
        cv.text((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2 + dy, label, size=8.2, ha="center", style="italic",
                bg="white")


def dfd_context():
    cv = Canvas(1300, 360)
    cv.rect(40, 130, 170, 90, fc=FILL["web"])
    cv.text(125, 175, "Member", size=10.5, weight="bold", ha="center")
    cv.rect(1090, 130, 170, 90, fc=FILL["web"])
    cv.text(1175, 175, "Administrator", size=10.5, weight="bold", ha="center")
    cv.ax.add_patch(Ellipse((650, 175), 300, 170, fc="#e5eefa", ec=LINE, lw=1.4, zorder=3))
    cv.text(650, 175, "0\nNutriLog", size=11, weight="bold", ha="center", z=6)
    _flow(cv, (210, 150), (502, 150), "credentials, profile, goal, meals,\nworkouts, weights, recipes", dy=-22)
    _flow(cv, (502, 200), (210, 200), "daily target, summary, charts,\nstreak, adherence, refusal messages", dy=24)
    _flow(cv, (1090, 150), (798, 150), "credentials, food values per 100 g", dy=-12)
    _flow(cv, (798, 200), (1090, 200), "food list, validation messages", dy=14)
    cv.text(650, 330, "Context diagram (level 0). Rectangles are external entities; the circle is the whole system.",
            size=8.5, ha="center", color="#5f6c7b")
    cv.save("fig_dfd_context")


def dfd_level1():
    cv = Canvas(1620, 900)
    cv.rect(30, 90, 140, 690, fc=FILL["web"])
    cv.text(100, 435, "Member", size=10.5, weight="bold", ha="center")
    cv.rect(1460, 300, 140, 90, fc=FILL["web"])
    cv.text(1530, 345, "Administrator", size=10, weight="bold", ha="center")
    px = 430
    P = {k: _process(cv, px, y, n, t) for k, y, n, t in (
        ("p1", 130, "1", "Authenticate"), ("p2", 245, "2", "Plan goal\n(BR-02, BR-03)"),
        ("p3", 360, "3", "Log meal (BR-01)"), ("p4", 475, "4", "Log workout\nand weight"),
        ("p5", 590, "5", "Build recipe\n(BR-01)"), ("p6", 720, "6", "Summarise progress\n(BR-04)"))}
    P["p7"] = _process(cv, 1240, 345, "7", "Maintain foods")
    sx = 820
    S = {k: _store(cv, sx, y, sid, name) for k, y, sid, name in (
        ("d1", 80, "D1", "app_user"), ("d2", 205, "D2", "profile, goal"), ("d3", 328, "D3", "food_item"),
        ("d4", 450, "D4", "meal_entry"), ("d5", 560, "D5", "recipe, recipe_ingredient"),
        ("d6", 680, "D6", "workout_entry, exercise_type"), ("d7", 790, "D7", "weight_measurement"))}
    member_in = {"p1": "username, password", "p2": "profile, goal", "p3": "search text, grams",
                 "p4": "duration, weight", "p5": "ingredients, servings", "p6": "chosen date"}
    member_out = {"p1": "session or error", "p2": "target or BR-03 refusal", "p3": "entry values, error",
                  "p4": "kcal burned, error", "p5": "values per serving", "p6": "summary, charts, streak"}
    for k, b in P.items():
        if k == "p7":
            continue
        y = b.y + b.h / 2
        _flow(cv, (170, y - 10), (b.x + 4, y - 10), member_in[k], dy=-11)
        _flow(cv, (b.x + 4, y + 10), (170, y + 10), member_out[k], dy=12)
    right = lambda k: (P[k].x + P[k].w - 2, P[k].y + P[k].h / 2)  # noqa: E731
    left = lambda k, f=0.5: (sx, S[k].y + 34 * f)  # noqa: E731
    _flow(cv, right("p1"), left("d1"), both=True)                 # write account, read hash
    _flow(cv, right("p2"), left("d2"))                            # profile and goal in one transaction
    _flow(cv, left("d3", 0.3), right("p3"))                       # read food values
    _flow(cv, right("p3"), left("d4", 0.3))                       # write entry
    _flow(cv, left("d6", 0.3), right("p4"))                       # read MET
    _flow(cv, right("p4"), left("d6", 0.7))                       # write workout
    _flow(cv, right("p4"), left("d7", 0.3))                       # write weight
    _flow(cv, left("d3", 0.7), right("p5"))                       # read foods
    _flow(cv, right("p5"), left("d5", 0.5))                       # write recipe
    _flow(cv, right("p5"), left("d4", 0.7))                       # log one serving
    for k in ("d2", "d4", "d6", "d7"):
        _flow(cv, left(k, 0.85 if k != "d7" else 0.7), right("p6"))   # read for the summary
    _flow(cv, (1460, 335), (P["p7"].x + P["p7"].w - 2, 335), "food values", dy=-11)
    _flow(cv, (P["p7"].x + P["p7"].w - 2, 355), (1460, 355), "list, errors", dy=13)
    _flow(cv, (P["p7"].x + 2, 345), (sx + 250, 345), both=True)
    cv.text(810, 870, "Level 1. Arrows between processes and stores show reading (store to process) and writing "
                      "(process to store). Every Member flow is filtered by user_id.", size=8.5, ha="center",
            color="#5f6c7b")
    cv.save("fig_dfd_level1")


if __name__ == "__main__":
    decomposition_diagram()
    dfd_context()
    dfd_level1()
    use_case_diagram()
    architecture_diagram()
    domain_class_diagram()
    service_class_diagram()
    repository_class_diagram()
    sequence_log_meal()
    sequence_set_goal()
    erd()
