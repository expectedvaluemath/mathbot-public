"""Manim renderer: smooth animated versions of every scene in scenes.CATALOG.
Numbers on screen are computed from real simulations, exactly like the matplotlib scenes."""
import math
import os
import textwrap
import tempfile

import numpy as np
from .render import LEAD
from .scenes import FIELDS, FUNCS, FUNCS3, SERIES, SOLIDS, TAYLOR0
from manim import (DEGREES, DOWN, IN, LEFT, RIGHT, UP, ApplyMatrix, Arrow, ArrowVectorField, Axes, Circle, Create,
                   DashedLine, Dot, Dot3D, FadeIn, FadeOut, Flash, GrowArrow, GrowFromCenter, GrowFromEdge,
                   Group, LaggedStart, Line, Line3D, MoveAlongPath, NumberPlane, ParametricFunction, Polygon, Prism,
                   Rectangle, ReplacementTransform, Scene, Surface, SVGMobject, Text, ThreeDAxes, ThreeDScene,
                   ValueTracker, VGroup, VMobject, Write, always_redraw, config, rate_functions, tempconfig)

# one warm accent on near-black, serif type, thin lines: the calm "textbook" look of top math Reels
BG, FG, MUTED = "#05070b", "#e8e6e3", "#7a808c"
A, B, C = "#f0a33a", "#9aa3b0", "#3fcf7f"
FONT = "CMU Serif"
OUT = 0.3  # seconds for each segment's fade-out
V_TOP = 2.4  # Shorts: scene labels sit below the pinned question (header)
L_TOP = 1.15  # long videos: scene labels sit below the pinned formula/concept line


PLAIN = False  # labels are laid out but invisible, for the thumbnail's picture


def T(s, size=40, color=FG, weight="NORMAL"):
    return Text(str(s), font=FONT, font_size=size, color=color, weight=weight, fill_opacity=0 if PLAIN else 1)


def axes(vertical, x_range, y_range, xlabel="", ylabel="", log_x=False):
    w, h = (6.8, 6.0) if vertical else (11.0, 4.5)
    ax = Axes(x_range=x_range, y_range=y_range, x_length=w, y_length=h, tips=False,
              axis_config={"color": MUTED, "stroke_width": 1.5})
    labs = VGroup()
    # tick numbers as Text: Manim's default numbers need LaTeX, which we don't install
    for val in np.arange(x_range[0], x_range[1] + 1e-9, x_range[2])[1:]:
        labs.add(T(fmt_num(val), 22, MUTED, "NORMAL").next_to(ax.c2p(val, y_range[0]), DOWN, buff=0.15))
    for val in np.arange(y_range[0], y_range[1] + 1e-9, y_range[2])[1:]:
        labs.add(T(fmt_num(val), 22, MUTED, "NORMAL").next_to(ax.c2p(x_range[0], val), LEFT, buff=0.15))
    if xlabel:
        labs.add(T(xlabel, 26, MUTED, "NORMAL").next_to(ax.x_axis, DOWN, buff=0.55))
    if ylabel:
        labs.add(T(ylabel, 26, MUTED, "NORMAL").rotate(math.pi / 2).next_to(ax.y_axis, LEFT, buff=0.85))
    g = VGroup(ax, labs).move_to(UP * 0.6 + RIGHT * 0.1 if vertical else UP * 0.05)
    return ax, g


def fmt_num(v):
    return f"{v:,.0f}" if abs(v - round(v)) < 1e-9 else f"{v:.2g}"


def nice_step(hi, n=5):
    raw = hi / n
    mag = 10 ** math.floor(math.log10(raw))
    return next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)


def thin(x, y, k=300):
    idx = np.unique(np.linspace(0, len(x) - 1, min(k, len(x))).astype(int))
    return x[idx], y[idx]


# ---------------- scenes: each plays animations within budget b (seconds) ----------------

def s_title(sc, p, b, v, rng):
    t = T(p.get("text", ""), 58 if v else 66).scale_to_fit_width(min(8.2 if v else 12.5, T(p.get("text", ""), 66).width))
    sub = T(p.get("subtitle", ""), 34, A, "NORMAL").next_to(t, DOWN, buff=0.4)
    g = VGroup(t, sub).move_to(UP * 0.6)
    sc.play(Write(t), run_time=min(1.0, b * 0.4))
    sc.play(FadeIn(sub, shift=UP * 0.2), run_time=min(0.5, b * 0.2))
    return min(1.0, b * 0.4) + min(0.5, b * 0.2)


def s_text(sc, p, b, v, rng):
    lines = [T(l, 48 if v else 54) for l in p.get("lines", [])] or [T(" ")]
    for l in lines:
        l.scale_to_fit_width(min(l.width, 8.2 if v else 12.5))
    g = VGroup(*lines).arrange(DOWN, buff=0.45).move_to(UP * 0.6)
    each = b * 0.8 / len(lines)  # spread over the narration, so the card never just sits there
    pop = min(0.45, each)
    for i, l in enumerate(lines):
        if i == len(lines) - 1 and len(lines) > 1:
            l.set_color(A)  # punchline gets the accent
        sc.play(FadeIn(l, shift=UP * 0.3, scale=1.08), run_time=pop)
        if each - pop > 0.05 and i < len(lines) - 1:
            sc.wait(each - pop)
    return each * (len(lines) - 1) + pop


def math_tex(tex, color=FG):
    """LaTeX-style math via matplotlib mathtext (Computer Modern), so no TeX install is needed."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    path = os.path.join(tempfile.mkdtemp(), "eq.svg")
    with matplotlib.rc_context({"svg.fonttype": "path", "mathtext.fontset": "cm"}):
        fig = plt.figure()
        fig.patch.set_visible(False)  # else Write() draws a box round the formula
        fig.text(0, 0, f"${tex}$", fontsize=40)
        fig.savefig(path, transparent=True, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    return SVGMobject(path).set_color(color).set_stroke(width=0)


def header_line(text):
    """Long videos' top line: '$...$' renders as math, anything else as a plain serif label."""
    if not text:
        return VGroup()
    if text.startswith("$") and text.endswith("$"):
        try:
            m = math_tex(text.strip("$")).scale_to_fit_height(0.6)
        except Exception:  # mathtext can't parse it: show it as text instead of crashing
            m = T(text.strip("$"), 38)
    else:
        m = T(text, 42, A) if text.endswith("?") else T(text, 34)  # the video's question looks like the Short's
    m.scale_to_fit_width(min(m.width, 12))
    return m.to_edge(UP, buff=0.3)


def s_equation(sc, p, b, v, rng):
    base = shared_base(sc)
    eq = math_tex(p["latex"].strip().strip("$"))
    eq.scale_to_fit_width(min(eq.width * 3, 7.0 if v else 9.0)).move_to(UP * 0.9)
    note = T(p.get("note", ""), 32, A).next_to(eq, DOWN, buff=0.6)
    note.scale_to_fit_width(min(note.width, 8.2 if v else 12))
    if base:  # keep the graph/surface: dim it and lay the equation over it
        t = min(0.5, b * 0.2)
        dim(sc, base, t)
        fixed(sc, eq, note)  # after the veil, so the equation sits on top of it
        sc.play(Write(eq), run_time=min(1.4, b * 0.4))
        sc.play(FadeIn(note, shift=UP * 0.2), run_time=min(0.5, b * 0.2))
        return t + min(1.4, b * 0.4) + min(0.5, b * 0.2)
    sc.play(Write(eq), run_time=b * 0.5)
    sc.play(Write(note) if p.get("note") else FadeIn(note), run_time=b * 0.3)
    return b * 0.8


# imported here because life.py uses the constants above
FLOWS = {"glass_bridge", "crowd", "coins", "dice", "loot_boxes",  # scenes that can grow out of the last one's shapes
         "dial", "pizza", "calculator", "hill", "rubber_sheet", "pin_board", "custom",
         "bar", "drop_chance", "law_of_large_numbers", "clt_dice", "birthday"}

from .life import LIFE, _text, enter, hero_in, leave  # noqa: E402
from . import props  # noqa: E402,F401  adds its scenes to LIFE


def s_monty_hall(sc, p, b, v, rng):
    n = int(p.get("games", 3000))
    car, pick = rng.integers(0, 3, n), rng.integers(0, 3, n)
    k = np.arange(1, n + 1)
    stay = np.cumsum(car == pick) / k
    switch = 1 - stay
    ax, g = axes(v, [0, n, nice_step(n)], [0, 1, 0.25], "games played", "win rate")
    ref = VGroup(DashedLine(ax.c2p(0, 2 / 3), ax.c2p(n, 2 / 3), color=A, stroke_opacity=.4),
                 DashedLine(ax.c2p(0, 1 / 3), ax.c2p(n, 1 / 3), color=B, stroke_opacity=.4))
    tr = ValueTracker(2)

    def curve(y, col):
        def f():
            m = max(2, int(tr.get_value()))
            xs, ys = thin(k[:m], y[:m])
            return ax.plot_line_graph(xs, ys, add_vertex_dots=False, line_color=col, stroke_width=3)
        return always_redraw(f)

    lab = always_redraw(lambda: VGroup(
        T(f"switch {switch[int(tr.get_value()) - 1]:.1%}", 30, A),
        T(f"stay {stay[int(tr.get_value()) - 1]:.1%}", 30, B)).arrange(RIGHT, buff=0.6)
        .next_to(ax, UP, buff=0.25))
    intro = min(0.6, b * 0.15)
    sc.play(FadeIn(g), FadeIn(ref), run_time=intro)
    sc.add(curve(switch, A), curve(stay, B), lab)
    run = b - intro - 0.4
    sc.play(tr.animate.set_value(n), run_time=max(0.5, run), rate_func=rate_functions.ease_in_out_sine)
    return intro + max(0.5, run)


def s_birthday(sc, p, b, v, rng):
    maxn, hl = int(p.get("max_people", 70)), int(p.get("highlight", 23))
    ns = np.arange(1, maxn + 1)
    pr = 1 - np.cumprod((365 - ns + 1) / 365)
    ax, g = axes(v, [0, maxn, nice_step(maxn)], [0, 1, 0.25], "people in the room", "chance of a match")
    graph = ax.plot_line_graph(ns, pr, add_vertex_dots=False, line_color=A, stroke_width=3)
    half = DashedLine(ax.c2p(0, .5), ax.c2p(maxn, .5), color=MUTED, stroke_opacity=.6)
    intro = min(0.6, b * 0.15)
    sc.play(FadeIn(g), enter(sc, half, FadeIn(half)), run_time=intro)
    draw = max(0.6, (b - intro) * 0.8)
    sc.play(Create(graph), run_time=draw, rate_func=rate_functions.linear)
    dot = Dot(ax.c2p(hl, pr[hl - 1]), color=FG, radius=0.08)
    lab = T(f"{hl} people → {pr[hl-1]:.1%}", 34, A).next_to(dot, RIGHT + DOWN * 0.3, buff=0.2)
    pop = min(0.6, (b - intro - draw) * 0.8)
    sc.play(GrowFromCenter(dot), Flash(dot, color=A), FadeIn(lab, shift=LEFT * 0.2), run_time=max(0.2, pop))
    return intro + draw + max(0.2, pop)


def s_law_of_large_numbers(sc, p, b, v, rng):
    prob, n = float(p.get("p", 0.5)), int(p.get("flips", 3000))
    k = np.arange(1, n + 1)
    run = np.cumsum(rng.random(n) < prob) / k
    ax, g = axes(v, [0, n, nice_step(n)], [0, 1, 0.25], p.get("xlabel", "trials"), p.get("ylabel", "running proportion"))
    truth = DashedLine(ax.c2p(0, prob), ax.c2p(n, prob), color=C, stroke_opacity=.8)
    tr = ValueTracker(2)
    line = always_redraw(lambda: ax.plot_line_graph(*thin(k[:max(2, int(tr.get_value()))], run[:max(2, int(tr.get_value()))]),
                                                     add_vertex_dots=False, line_color=A, stroke_width=3))
    lab = always_redraw(lambda: T(f"after {int(tr.get_value()):,}: {run[int(tr.get_value()) - 1]:.3f}", 30)
                        .next_to(ax, UP, buff=0.25))
    intro = min(0.6, b * 0.15)
    sc.play(FadeIn(g), enter(sc, truth, Create(truth)), run_time=intro)
    sc.add(line, lab)
    t = max(0.5, b - intro - 0.4)
    sc.play(tr.animate.set_value(n), run_time=t, rate_func=lambda x: x ** 2)  # slow start shows the chaos
    leave(sc, line)
    return intro + t


def s_clt_dice(sc, p, b, v, rng):
    d, n = int(p.get("dice", 3)), int(p.get("rolls", 6000))
    sums = rng.integers(1, 7, (n, d)).sum(axis=1)
    vals = np.arange(d, 6 * d + 1)
    mu, sd = 3.5 * d, math.sqrt(d * 35 / 12)
    peak = 1 / (sd * math.sqrt(2 * math.pi))
    ax, g = axes(v, [d - 1, 6 * d + 1, max(1, nice_step(5 * d))], [0, round(peak * 1.4, 2), nice_step(peak * 1.4, 4)],
                 f"sum of {d} dice", "share of rolls")
    tr = ValueTracker(1)

    def bars():
        m = max(1, int(tr.get_value()))
        share = np.bincount(sums[:m] - d, minlength=len(vals)) / m
        grp = VGroup()
        for x, s in zip(vals, share):
            if s > 0:
                bl, tr_ = ax.c2p(x - 0.42, 0), ax.c2p(x + 0.42, s)
                grp.add(Rectangle(width=tr_[0] - bl[0], height=max(tr_[1] - bl[1], 1e-3), fill_color=B,
                                  fill_opacity=0.55, stroke_width=0).move_to((bl + tr_) / 2))
        return grp
    hist = always_redraw(bars)
    cnt = always_redraw(lambda: T(f"{int(tr.get_value()):,} rolls", 30).next_to(ax, UP, buff=0.25))
    intro = min(0.6, b * 0.12)
    first = bars()
    sc.play(FadeIn(g), enter(sc, first, FadeIn(first)), run_time=intro)
    sc.remove(first)
    sc.add(hist, cnt)
    grow = max(0.5, (b - intro) * 0.7)
    sc.play(tr.animate.set_value(n), run_time=grow, rate_func=lambda x: x ** 2)
    normal = ax.plot(lambda x: math.exp(-(x - mu) ** 2 / (2 * sd ** 2)) / (sd * math.sqrt(2 * math.pi)),
                     x_range=[d, 6 * d], color=A, stroke_width=3.5)
    end = max(0.3, min(1.0, b - intro - grow - 0.1))
    sc.play(Create(normal), run_time=end)
    leave(sc, hist)
    return intro + grow + end


def s_drop_chance(sc, p, b, v, rng):
    prob = float(p.get("p", 0.001))
    nmax = math.ceil(math.log(0.01) / math.log(1 - prob)) * 1.05
    ax, g = axes(v, [0, nmax, nice_step(nmax)], [0, 1, 0.25], p.get("xlabel", "attempts"), "chance you've got it")
    title = T(p.get("label", f"p = {prob:g} per attempt"), 34, FG).next_to(ax, UP, buff=0.3 if v else 0.12)
    curve = ax.plot(lambda x: 1 - (1 - prob) ** x, x_range=[0, nmax], color=A, stroke_width=3.5)
    intro = min(0.6, b * 0.15)
    draw = max(0.6, (b - intro) * 0.45)
    if hero_in(sc):
        draw = min(draw, 1.2 - intro)
        sc.play(FadeIn(g), FadeIn(title), enter(sc, curve), run_time=intro + draw)
    else:
        sc.play(FadeIn(g), FadeIn(title), run_time=intro)
        sc.play(Create(curve), run_time=draw, rate_func=rate_functions.linear)
    marks = []
    for q, col in [(0.5, A), (0.9, C), (0.99, FG)]:
        nq = math.log(1 - q) / math.log(1 - prob)
        dot = Dot(ax.c2p(nq, q), color=col, radius=0.09)
        lab = T(f"{q:.0%}: {math.ceil(nq):,}", 28, col).next_to(dot, DOWN + RIGHT * 0.2, buff=0.15)
        if lab.get_right()[0] > ax.get_right()[0]:
            lab.next_to(dot, DOWN + LEFT * 0.2, buff=0.15)
        marks.append(LaggedStart(GrowFromCenter(dot), FadeIn(lab, shift=UP * 0.15), lag_ratio=0.3))
    pops = max(0.4, (b - intro - draw) * 0.8)
    sc.play(LaggedStart(*marks, lag_ratio=0.5), run_time=pops)
    leave(sc, curve)
    return intro + draw + pops


def s_bar(sc, p, b, v, rng):
    vals = [float(x) for x in p["values"]]
    names = [str(x) for x in p["labels"]]
    fmt = p.get("value_fmt", "{:.2f}")
    top = max(vals) * 1.25
    n = len(vals)
    ax, g = axes(v, [0, n, 1], [0, top, nice_step(top, 4)])
    g[1].remove(*[m for m in g[1] if m.get_center()[1] < ax.c2p(0, 0)[1] - 0.05])  # drop numeric x ticks
    cols = [A, B, C, "#6f8fb3", "#b58ad6", "#d9d9d9"]
    bars, labs, names_m = VGroup(), VGroup(), VGroup()
    for i, (val, nm) in enumerate(zip(vals, names)):
        bl, tr_ = ax.c2p(i + 0.15, 0), ax.c2p(i + 0.85, val)
        bar = Rectangle(width=tr_[0] - bl[0], height=tr_[1] - bl[1], fill_color=cols[i % 6], fill_opacity=0.95,
                        stroke_width=0).move_to((bl + tr_) / 2)
        bars.add(bar)
        labs.add(T(fmt.format(val), 28).next_to(bar, UP, buff=0.12))
        names_m.add(T(nm, 24, MUTED, "NORMAL").next_to(ax.c2p(i + 0.5, 0), DOWN, buff=0.2))
    title = T(p.get("title", ""), 34)
    title.scale_to_fit_width(min(title.width, 8.2 if v else 12)).next_to(ax, UP, buff=0.5 if v else 0.2)
    intro = min(0.5, b * 0.15)
    grow = max(0.5, (b - intro) * 0.6)
    if hero_in(sc):  # the last scene's shapes become the bars
        grow = min(grow, 0.9)
        sc.play(FadeIn(g), FadeIn(names_m), FadeIn(title), enter(sc, bars), run_time=intro + grow)
    else:
        sc.play(FadeIn(g), FadeIn(names_m), FadeIn(title), run_time=intro)
        sc.play(LaggedStart(*[GrowFromEdge(bar, DOWN) for bar in bars], lag_ratio=0.2), run_time=grow)
    lab = max(0.2, (b - intro - grow) * 0.7)
    sc.play(LaggedStart(*[FadeIn(l, shift=UP * 0.15) for l in labs], lag_ratio=0.5), run_time=lab)
    leave(sc, bars)
    return intro + grow + lab


def s_regression(sc, p, b, v, rng):
    n = int(p.get("n", 60))
    x = rng.uniform(0, 10, n)
    y = p.get("intercept", 2) + p.get("slope", 1.5) * x + rng.normal(0, p.get("noise", 2), n)
    b1, b0 = np.polyfit(x, y, 1)
    r = np.corrcoef(x, y)[0, 1]
    lo, hi = math.floor(y.min() - 1), math.ceil(y.max() + 1)
    ax, g = axes(v, [0, 10, 2], [lo, hi, nice_step(hi - lo)], p.get("xlabel", "x"), p.get("ylabel", "y"))
    dots = VGroup(*[Dot(ax.c2p(a, c), color=FG, radius=0.05) for a, c in zip(x, y)])
    line = Line(ax.c2p(0, b0), ax.c2p(10, b0 + 10 * b1), color=A, stroke_width=3.5)
    lab = T(f"ŷ = {b0:.2f} + {b1:.2f}x    r = {r:.2f}", 30).next_to(ax, UP, buff=0.25)
    intro = min(0.5, b * 0.12)
    sc.play(FadeIn(g), run_time=intro)
    pts = max(0.5, (b - intro) * 0.6)
    sc.play(LaggedStart(*[GrowFromCenter(d) for d in dots], lag_ratio=0.05), run_time=pts)
    fit = max(0.3, (b - intro - pts) * 0.7)
    sc.play(Create(line), FadeIn(lab, shift=UP * 0.15), run_time=fit)
    return intro + pts + fit


# ---------------- calculus: consecutive segments on the same function share one graph ----------------

def in_range(fn, xr, yr):
    """Sub-interval of xr where fn stays on screen (contiguous for every FUNCS entry)."""
    xs = np.linspace(xr[0] + 1e-3, xr[1], 400)
    ok = xs[(fn(xs) >= yr[0]) & (fn(xs) <= yr[1])]
    return [ok.min(), ok.max()]


def on_screen(sc, parts):
    return all(m in sc.mobjects for m in parts)


def dim(sc, parts, t):
    """Veil the shared graph/surface so an equation can sit on top of it (no opacity juggling)."""
    veil = Rectangle(width=30, height=30, fill_color=BG, fill_opacity=0.72, stroke_width=0)
    fixed(sc, veil)
    sc.bring_to_front(*[m for m in getattr(sc, "_pinned", ()) if m in sc.mobjects])  # header/hook/dots stay bright
    sc._dimmed = (parts, veil)
    sc.play(FadeIn(veil), run_time=t)


def undim(sc, parts, t):
    d = getattr(sc, "_dimmed", None)
    if not d or d[0] is not parts or d[1] not in sc.mobjects:
        return 0.0
    sc._dimmed = None
    sc.play(FadeOut(d[1]), run_time=t)
    return t


def shared_base(sc):
    """The graph or surface currently on screen, if any."""
    for attr in ("_mv", "_calc"):
        old = getattr(sc, attr, None)
        if old and on_screen(sc, old[1]):
            return old[1]
    la = getattr(sc, "_la", None)
    return (la,) if la is not None and la in sc.mobjects else None


def calc_base(sc, name, v, b):
    """Reuse the graph left on screen by the previous calculus segment, else draw it."""
    old = getattr(sc, "_calc", None)
    live = old and on_screen(sc, old[1])
    if live and old[0] == name:
        return old[2], old[3], undim(sc, old[1], 0.4)
    f, _, _, xr, yr = FUNCS[name]
    ax, g = axes(v, xr, yr)
    graph = ax.plot(f, x_range=[xr[0] + 1e-3, xr[1]], color=A, stroke_width=6)
    name_lab = T("f(x) = " + {"x^2": "x²", "x^3-3x": "x³ − 3x", "sin": "sin x", "sqrt": "√x", "exp": "eˣ"}.get(name, name), 30, A).next_to(ax, UP, buff=0.2).to_edge(LEFT, buff=0.6)
    base = (g, graph, name_lab)
    t = min(1.0, b * 0.3)
    if live:  # different function: morph the old graph into the new one
        o_g, o_graph, o_lab = old[1]
        sc.play(FadeOut(o_g), FadeIn(g), ReplacementTransform(o_graph, graph), FadeOut(o_lab), FadeIn(name_lab), run_time=t)
    else:
        sc.play(FadeIn(g), FadeIn(name_lab), Create(graph), run_time=t)
    sc._calc = (name, base, ax, graph)
    return ax, graph, t


def s_calculus(sc, p, b, v, rng):
    name = p.get("f") if p.get("f") in FUNCS else "x^2"
    f, df, F, xr, yr = FUNCS[name]
    mode = p.get("mode", "curve")
    a = float(np.clip(p.get("a", (xr[0] + xr[1]) / 2), xr[0] + 0.2, xr[1] - 0.2))
    ax, graph, used = calc_base(sc, name, v, b)
    left = max(0.2, b - used)
    t0 = min(0.4, left * 0.15)  # overlay fade-in
    lab_pos = lambda m: m.next_to(ax, UP, buff=0.8)  # below the axes is where captions go
    if mode == "curve" or (mode == "taylor" and name not in TAYLOR0):
        x = ValueTracker(xr[0] + 1e-3)  # a point walks the curve while the voice talks about it
        sc.add(always_redraw(lambda: Dot(ax.c2p(x.get_value(), f(x.get_value())), color=FG, radius=0.12)),
               always_redraw(lambda: lab_pos(T(f"x = {x.get_value():.2f}   f(x) = {f(x.get_value()):.2f}", 32))))
        sc.play(x.animate.set_value(xr[1]), run_time=left, rate_func=rate_functions.ease_in_out_sine)
        return used + left
    if mode == "taylor":
        d = TAYLOR0[name]
        degs = [k for k in range(1, 14) if d(k) != 0] or [1]
        degs = degs[:6]
        step = left / len(degs)
        poly = lab = None
        for n in degs:
            cs = [d(k) / math.factorial(k) for k in range(n + 1)]
            pn = lambda x, cs=cs: sum(c * x ** k for k, c in enumerate(cs))
            new = ax.plot(pn, x_range=in_range(pn, xr, yr), color=B, stroke_width=5)
            new_lab = lab_pos(T(f"degree {n} Taylor polynomial", 32, B))
            if poly is None:
                sc.play(Create(new), FadeIn(new_lab), run_time=step)
            else:
                sc.play(ReplacementTransform(poly, new), ReplacementTransform(lab, new_lab), run_time=step)
            poly, lab = new, new_lab
        return used + left
    if mode == "limit":
        hole = Circle(radius=0.1, color=C, stroke_width=4).move_to(ax.c2p(a, f(a)))
        d = ValueTracker(min(1.0, (xr[1] - xr[0]) / 3))
        dots = always_redraw(lambda: VGroup(*[Dot(ax.c2p(a + s * d.get_value(), f(a + s * d.get_value())), color=B, radius=0.1)
                                              for s in (-1, 1)]))
        lab = always_redraw(lambda: lab_pos(T(f"x = {a + d.get_value():.3f}   f(x) = {f(a + d.get_value()):.3f}", 32)))
        sc.play(Create(hole), FadeIn(dots), run_time=t0)
        sc.add(lab)
        sc.play(d.animate.set_value(0.001), run_time=left - t0, rate_func=rate_functions.ease_out_cubic)
        return used + left
    if mode == "derivative":
        h = ValueTracker(min(1.5, xr[1] - a))
        sec = always_redraw(lambda: ax.get_secant_slope_group(a, graph, dx=h.get_value(), secant_line_length=5,
                                                              secant_line_color=C, dx_line_color=MUTED, dy_line_color=MUTED))
        lab = always_redraw(lambda: lab_pos(T(f"h = {h.get_value():.3f}   slope = {(f(a + h.get_value()) - f(a)) / h.get_value():.3f}", 32)))
        t2 = min(0.5, left * 0.2)
        sc.play(FadeIn(sec), FadeIn(lab), run_time=t0)
        sc.play(h.animate.set_value(0.001), run_time=left - t0 - t2, rate_func=rate_functions.ease_in_out_sine)
        fin = lab_pos(T(f"f'({a:g}) = {df(a):.3g}", 36, C))
        sc.remove(lab)
        sc.play(FadeIn(fin), run_time=t2)
        return used + left
    if mode in ("slope_function", "optimize"):
        lo, hi = in_range(df, xr, yr)
        x = ValueTracker(lo)
        tan = always_redraw(lambda: ax.get_secant_slope_group(x.get_value(), graph, dx=1e-3, secant_line_length=3,
                                                              secant_line_color=C, dx_line_color=BG, dy_line_color=BG))
        trace = always_redraw(lambda: ax.plot(df, x_range=[lo, max(lo + 1e-3, x.get_value())], color=B, stroke_width=5))
        lab = always_redraw(lambda: lab_pos(T(f"slope at x = {x.get_value():.2f}:  {df(x.get_value()):.2f}", 32)))
        tm = min(1.0, left * 0.3) if mode == "optimize" else 0
        sc.play(FadeIn(tan), FadeIn(lab), run_time=t0)
        sc.add(trace)
        sc.play(x.animate.set_value(hi), run_time=left - t0 - tm,
                rate_func=rate_functions.linear)
        if mode == "optimize":  # f' = 0 where the slope graph crosses zero
            xs = np.linspace(xr[0] + 1e-3, xr[1], 2000)
            crit = [xs[i] for i in range(len(xs) - 1) if np.sign(df(xs[i])) != np.sign(df(xs[i + 1]))]
            marks = VGroup()
            for c in crit:
                kind = "max" if df(c - 0.01) > 0 else "min"
                dot = Dot(ax.c2p(c, f(c)), color=C, radius=0.12)
                marks.add(dot, T(f"{kind}: f'(x) = 0", 26, C).next_to(dot, UP if kind == "max" else DOWN, buff=0.2))
            sc.remove(lab, tan)
            if len(marks):
                sc.play(LaggedStart(*[FadeIn(m, scale=1.3) for m in marks], lag_ratio=0.2), run_time=tm)
            else:  # no max/min on screen (e.g. x² on [0, 3]); keep the segment's timing
                sc.wait(tm)
        return used + left
    lo, hi = float(p.get("a", xr[0])), float(p.get("b", xr[1]))
    lo, hi = max(xr[0], min(lo, hi)), min(xr[1], max(lo, hi))
    lo = max(lo, 1e-3)
    if hi - lo < 0.5:
        lo, hi = max(xr[0], 1e-3), xr[1]
    exact = F(hi) - F(lo)
    if mode == "riemann":
        ns = [4, 8, 16, 32, 64]
        step = left / len(ns)
        rects = lab = None
        for n in ns:
            dx = (hi - lo) / n
            approx = sum(f(lo + i * dx) for i in range(n)) * dx
            new = ax.get_riemann_rectangles(graph, x_range=[lo, hi], dx=dx, color=[A, B], fill_opacity=0.6, stroke_width=1)
            new_lab = lab_pos(T(f"{n} rectangles: {approx:.3f}   exact: {exact:.3f}", 32))
            if rects is None:
                sc.play(FadeIn(new), FadeIn(new_lab), run_time=step)
            else:
                sc.play(ReplacementTransform(rects, new), ReplacementTransform(lab, new_lab), run_time=step)
            rects, lab = new, new_lab
        return used + step * len(ns)
    # mode "area": accumulate area from lo to x (the fundamental theorem of calculus)
    x = ValueTracker(lo + 1e-3)
    area = always_redraw(lambda: ax.get_area(graph, x_range=[lo, x.get_value()], color=[A, B], opacity=0.45))
    edge = always_redraw(lambda: DashedLine(ax.c2p(x.get_value(), 0), ax.c2p(x.get_value(), f(x.get_value())), color=C))
    lab = always_redraw(lambda: lab_pos(T(f"area from {round(lo, 2):g} to {x.get_value():.2f} = {F(x.get_value()) - F(lo):.3f}", 32)))
    sc.add(area, edge, lab)
    sc.play(x.animate.set_value(hi), run_time=left, rate_func=rate_functions.ease_in_out_sine)
    return used + left


# ---------------- linear algebra: one shared background grid across consecutive segments ----------------

def _vec(p, key, default):
    try:
        x, y = (float(c) for c in p.get(key, default))
        return np.array([np.clip(x, -3.5, 3.5), np.clip(y, -3.5, 3.5)])
    except Exception:
        return np.array(default, float)


def _mat(p):
    try:
        m = np.array(p.get("matrix"), float).reshape(2, 2)
        return np.clip(m, -3, 3)
    except Exception:
        return np.array([[2.0, 1.0], [1.0, 2.0]])


def la_base(sc, v, b):
    old = getattr(sc, "_la", None)
    if old is not None and old in sc.mobjects:
        return old, undim(sc, (old,), 0.4)
    xr, yr = ([-4.5, 4.5, 1], [-7, 7, 1]) if v else ([-8, 8, 1], [-4.5, 4.5, 1])
    plane = NumberPlane(x_range=xr, y_range=yr, axis_config={"stroke_color": MUTED, "stroke_width": 2},
                        background_line_style={"stroke_color": MUTED, "stroke_width": 1, "stroke_opacity": 0.3})
    sc._la = plane
    t = min(0.8, b * 0.3)
    sc.play(Create(plane, lag_ratio=0.02), run_time=t)
    return plane, t


def arrow(plane, v, color, start=(0, 0)):
    return Arrow(plane.c2p(*start), plane.c2p(start[0] + v[0], start[1] + v[1]), buff=0, color=color,
                 stroke_width=7, max_tip_length_to_length_ratio=0.2, max_stroke_width_to_length_ratio=12)


def vlabel(text, arr, color, direction=UP + RIGHT):
    return T(text, 30, color).next_to(arr.get_end(), direction, buff=0.12)


def fmt_v(v):
    return f"({v[0]:g}, {v[1]:g})"


def s_linear_algebra(sc, p, b, v, rng):
    mode = p.get("mode", "vectors")
    plane, used = la_base(sc, v, b)
    left = max(0.2, b - used)
    t0 = left * 0.6 if mode == "vectors" else min(0.6, left * 0.25)
    vv, ww, M = _vec(p, "v", [2, 1]), _vec(p, "w", [-1, 2]), _mat(p)
    top = lambda m: m.to_edge(UP, buff=V_TOP if v else L_TOP).add_background_rectangle(color=BG, opacity=0.85)
    av, aw = arrow(plane, vv, A), arrow(plane, ww, B)
    lv, lw = vlabel("v", av, A), vlabel("w", aw, B)
    if mode in ("vectors", "add", "span", "dot"):
        sc.play(GrowArrow(av), GrowArrow(aw), FadeIn(lv), FadeIn(lw), run_time=t0)
        rest = left - t0
        if mode == "vectors":
            sc.play(FadeIn(top(T(f"v = {fmt_v(vv)}    w = {fmt_v(ww)}", 34))), run_time=min(0.5, rest))
            return used + t0 + min(0.5, rest)
        if mode == "add":
            moved = arrow(plane, ww, B, start=vv)
            s = vv + ww
            sc.play(ReplacementTransform(aw.copy(), moved), run_time=rest * 0.45)
            sm = arrow(plane, s, C)
            sc.play(GrowArrow(sm), FadeIn(vlabel("v + w", sm, C)),
                    FadeIn(top(T(f"v + w = {fmt_v(s)}", 34, C))), run_time=rest * 0.55)
            return used + left
        if mode == "dot":
            d = float(vv @ ww)
            proj = d / float(vv @ vv) * vv
            drop = DashedLine(plane.c2p(*ww), plane.c2p(*proj), color=MUTED)
            pa = arrow(plane, proj, C)
            sc.play(Create(drop), run_time=rest * 0.4)
            sc.play(GrowArrow(pa), FadeIn(top(T(f"v · w = {d:g}   (shadow of w on v × |v|)", 32, C))),
                    run_time=rest * 0.6)
            return used + left
        # span: every combination a·v + b·w
        det = vv[0] * ww[1] - vv[1] * ww[0]
        xs, ys = plane.x_range, plane.y_range
        pts = [a * vv + c * ww for a in np.arange(-4, 4.01, 0.5) for c in np.arange(-4, 4.01, 0.5)]
        pts = [q for q in pts if xs[0] < q[0] < xs[1] and ys[0] < q[1] < ys[1]]
        dots = VGroup(*[Dot(plane.c2p(*q), radius=0.05, color=C) for q in pts])
        msg = "span of v and w: the whole plane" if abs(det) > 1e-9 else "v and w line up: the span is just a line"
        sc.play(LaggedStart(*[FadeIn(d_, scale=0.5) for d_ in dots], lag_ratio=0.01), FadeIn(top(T(msg, 32, C))),
                run_time=rest)
        return used + left
    if mode == "scale":
        c = float(np.clip(p.get("c", 2), -3, 3))
        k = ValueTracker(1)
        sv = always_redraw(lambda: arrow(plane, vv * k.get_value() if abs(k.get_value()) > 0.02 else vv * 0.02, A))
        lab = always_redraw(lambda: top(T(f"{k.get_value():.2f} × v = {fmt_v(np.round(vv * k.get_value(), 2))}", 34)))
        sc.play(GrowArrow(av), run_time=t0)
        sc.remove(av)
        sc.add(sv, lab)
        sc.play(k.animate.set_value(c), run_time=left - t0, rate_func=rate_functions.ease_in_out_sine)
        return used + left
    # transform / determinant / eigen: a bright copy of the grid is moved by the matrix
    grid = NumberPlane(x_range=[-12, 12, 1], y_range=[-12, 12, 1], faded_line_ratio=0,  # big: stays full-screen when turned
                       axis_config={"stroke_color": A, "stroke_width": 3},
                       background_line_style={"stroke_color": A, "stroke_width": 2, "stroke_opacity": 0.55})
    ih, jh = arrow(plane, [1, 0], C), arrow(plane, [0, 1], B)
    moving = VGroup(grid, ih, jh)
    rows = f"[{M[0, 0]:g}  {M[0, 1]:g}]\n[{M[1, 0]:g}  {M[1, 1]:g}]"
    det = float(np.linalg.det(M))
    extra = VGroup()
    msg = f"matrix  {rows.splitlines()[0]}  {rows.splitlines()[1]}:  î → {fmt_v(M[:, 0])},  ĵ → {fmt_v(M[:, 1])}"
    if mode == "determinant":
        sq = Polygon(*[plane.c2p(*q) for q in [(0, 0), (1, 0), (1, 1), (0, 1)]], color=C, fill_opacity=0.45, stroke_width=0)
        moving.add(sq)
        msg = f"area scales by det = {det:g}" + ("  (orientation flips)" if det < 0 else "")
    if mode == "eigen":
        moving.remove(ih, jh)
        vals, vecs = np.linalg.eig(M)
        if np.all(np.isreal(vals)) and abs(vals[0] - vals[1]) > 1e-9:
            for lam, e, col in zip(vals.real, vecs.T.real, (C, B)):
                e = e / np.linalg.norm(e) * 2
                extra.add(DashedLine(plane.c2p(*(-4 * e)), plane.c2p(*(4 * e)), color=col, stroke_opacity=0.7))
                moving.add(arrow(plane, e, col))
            msg = "eigenvectors stay on their line:  λ = " + ",  ".join(f"{x:.3g}" for x in vals.real)
        else:
            msg = "no real eigenvectors: every vector gets turned"
    sc.play(FadeIn(moving), FadeIn(extra), run_time=t0)
    sc.play(ApplyMatrix(M, moving, about_point=plane.c2p(0, 0)), FadeIn(top(T(msg, 30 if v else 32))),
            run_time=left - t0, rate_func=rate_functions.ease_in_out_sine)
    return used + left


# ---------------- Calc 2/3: series, 3D solids and surfaces, vector fields ----------------

def fixed(sc, *ms):
    """Text that stays flat on screen while the 3D camera moves."""
    sc.add_fixed_in_frame_mobjects(*ms)
    return ms[0] if len(ms) == 1 else ms


def top_text(sc, s, v, size=32, color=FG):
    m = T(s, size if not v else size - 2, color).to_edge(UP, buff=V_TOP if v else L_TOP)
    return fixed(sc, m)


def fixed_redraw(sc, fn):
    """always_redraw for flat text in 3D: each redrawn letter must be pinned to the screen again."""
    m = fixed(sc, fn())
    m.add_updater(lambda x: (x.become(fn()), sc.add_fixed_in_frame_mobjects(x)))
    return m


def go_3d(sc, t, v, phi=65, theta=-50):
    sc._3d = True
    sc.move_camera(phi=phi * DEGREES, theta=theta * DEGREES, zoom=1.25 if v else 0.85, run_time=t)


def spin(sc, rate=0.12):
    sc.stop_ambient_camera_rotation()
    sc.begin_ambient_camera_rotation(rate=rate)


def s_series(sc, p, b, v, rng):
    name = p.get("series") if p.get("series") in SERIES else "geometric"
    term, lim, label = SERIES[name]
    n = 30
    sums = np.cumsum([term(k) for k in range(1, n + 1)])
    hi = max(sums.max(), lim or 0) * 1.2
    lo = min(0, sums.min())
    ax, g = axes(v, [0, n, 5], [lo, hi, nice_step(hi - lo, 4)], "terms added", "running total")
    title = T(label, 34).next_to(ax, UP, buff=0.3)
    intro = min(0.6, b * 0.15)
    parts = [g, title]
    if lim is not None:
        parts.append(DashedLine(ax.c2p(0, lim), ax.c2p(n, lim), color=C))
        parts.append(T(f"limit {lim:.4f}", 26, C).next_to(ax.c2p(n, lim), UP + LEFT * 0.5, buff=0.1))
    sc.play(*[FadeIn(m) for m in parts], run_time=intro)
    k = ValueTracker(1)
    dots = always_redraw(lambda: VGroup(*[Dot(ax.c2p(i + 1, sums[i]), radius=0.06, color=A) for i in range(int(k.get_value()))]))
    lab = always_redraw(lambda: T(f"after {int(k.get_value())} terms: {sums[int(k.get_value()) - 1]:.4f}", 30)
                        .next_to(title, DOWN, buff=0.15))
    sc.add(dots, lab)
    sc.play(k.animate.set_value(n), run_time=max(0.3, b - intro), rate_func=rate_functions.ease_out_sine)
    return b


def s_revolve(sc, p, b, v, rng):
    f, _, _, xr, yr = SOLIDS[p.get("f", "sqrt")]  # an unknown f fails (text fallback): another shape would be a wrong picture
    lo, hi = float(p.get("a", max(xr[0], 0.01))), float(p.get("b", xr[1]))
    lo, hi = max(xr[0], min(lo, hi), 1e-3), min(xr[1], max(lo, hi))
    if hi - lo < 0.5:
        lo, hi = max(xr[0], 1e-3), xr[1]
    r = max(abs(yr[0]), abs(yr[1]))
    ax = ThreeDAxes(x_range=xr, y_range=[-r, r, yr[2]], z_range=[-r, r, yr[2]], x_length=6 if v else 8,
                    y_length=4, z_length=4, axis_config={"color": MUTED})
    xs = np.linspace(lo, hi, 2000)
    vol = math.pi * float(np.sum(f(xs) ** 2) * (xs[1] - xs[0]))
    curve = ax.plot(f, x_range=[lo, hi], color=A, stroke_width=6)
    title = top_text(sc, "spin the curve around the x-axis", v)
    t0 = min(0.6, b * 0.12)
    sc.play(FadeIn(ax), Create(curve), FadeIn(title), run_time=t0)
    t1 = min(1.2, b * 0.2)
    go_3d(sc, t1, v, phi=70, theta=-60)
    ang = ValueTracker(0.01)
    solid = always_redraw(lambda: Surface(lambda u, w: ax.c2p(u, f(u) * np.cos(w), f(u) * np.sin(w)),
                                          u_range=[max(lo, 0.1), hi], v_range=[0, ang.get_value()], resolution=(16, 24),
                                          fill_opacity=0.55, checkerboard_colors=[A, "#3aa8cc"],
                                          stroke_width=0))
    sc.add(solid)
    spin(sc, 0.1)
    t2 = max(0.3, (b - t0 - t1) * 0.75)
    sc.play(ang.animate.set_value(2 * math.pi), run_time=t2, rate_func=rate_functions.ease_in_out_sine)
    res = top_text(sc, f"volume = π ∫ f(x)² dx = {vol:.3f}", v, 32, C).next_to(title, DOWN, buff=0.15)
    t3 = max(0.2, min(0.5, b - t0 - t1 - t2))
    sc.play(FadeIn(res), run_time=t3)
    return t0 + t1 + t2 + t3


def mv_base(sc, name, v, b):
    old = getattr(sc, "_mv", None)
    live = old and on_screen(sc, old[1])
    if live and old[0] == name:
        return old[2], old[3], undim(sc, old[1], 0.5)
    f, _, label, w, zr = FUNCS3[name]
    s = 0.9 if v else 1.0
    ax = ThreeDAxes(x_range=[-w, w, 1], y_range=[-w, w, 1], z_range=zr, x_length=6 * s, y_length=6 * s,
                    z_length=3.5 * s, axis_config={"color": MUTED})
    ax.shift(IN * (0.4 if v else 1.3))  # keep the surface clear of the title text at the top
    surf = Surface(lambda u, q: ax.c2p(u, q, f(u, q)), u_range=[-w, w], v_range=[-w, w], resolution=(28, 28),
                   fill_opacity=0.75, stroke_color=BG, stroke_width=0.4)
    surf.set_fill_by_value(axes=ax, colorscale=[(B, zr[0]), (A, (zr[0] + zr[1]) / 2), (C, zr[1])], axis=2)
    lab = T(label, 30 if v else 32, A).to_edge(UP, buff=V_TOP if v else L_TOP)
    base = (ax, surf, lab)
    if live:  # different function: the same surface morphs into the new shape
        t = min(1.6, b * 0.4)
        o_ax, o_surf, o_lab = old[1]
        sc.remove(o_lab)
        fixed(sc, lab)
        sc.play(ReplacementTransform(o_ax, ax), ReplacementTransform(o_surf, surf), FadeIn(lab), run_time=t)
    else:
        fixed(sc, lab)
        t = min(2.0, b * 0.45)
        sc.play(FadeIn(ax), FadeIn(lab), run_time=t * 0.25)
        go_3d(sc, t * 0.35, v)
        sc.play(Create(surf, lag_ratio=0.01), run_time=t * 0.4)
        spin(sc)
    sc._mv = (name, base, ax, surf)
    return ax, surf, t


def s_multivariable(sc, p, b, v, rng):
    name = p.get("f") if p.get("f") in FUNCS3 else "paraboloid"
    f, grad, _, w, zr = FUNCS3[name]
    mode = p.get("mode", "surface")
    ax, surf, used = mv_base(sc, name, v, b)
    left = max(0.2, b - used)
    if mode == "surface":
        return used
    if mode == "partial":
        y0 = float(np.clip(p.get("b", 0.5), -w + 0.2, w - 0.2))
        sl = ParametricFunction(lambda t: ax.c2p(t, y0, f(t, y0)), t_range=[-w, w], color=C, stroke_width=7)
        x = ValueTracker(-w + 0.3)

        def tangent():
            x0 = x.get_value()
            d = grad(x0, y0)[0]
            h = 0.6
            return Line3D(ax.c2p(x0 - h, y0, f(x0, y0) - h * d), ax.c2p(x0 + h, y0, f(x0, y0) + h * d), color=FG, thickness=0.03)
        tan = always_redraw(tangent)
        lab = fixed_redraw(sc, lambda: T(f"slice y = {y0:g}:   ∂f/∂x at x = {x.get_value():.2f} is {grad(x.get_value(), y0)[0]:.2f}",
                                         28 if v else 30).to_edge(UP, buff=V_TOP + 0.6 if v else L_TOP + 0.55))
        t0 = min(0.6, left * 0.25)
        sc.play(Create(sl), run_time=t0)
        sc.add(tan)
        sc.play(x.animate.set_value(w - 0.3), run_time=left - t0, rate_func=rate_functions.ease_in_out_sine)
        return used + left
    if mode == "level_curves":
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        g = np.linspace(-w, w, 120)
        X, Y = np.meshgrid(g, g)
        levels = np.linspace(zr[0], zr[1], 9)[1:-1]
        cs = plt.contour(X, Y, f(X, Y), levels=levels)
        on_surf, floor = VGroup(), VGroup()
        for lv, segs in zip(levels, cs.allsegs):
            for seg in segs:
                if len(seg) < 3:
                    continue
                pts = [ax.c2p(px, py, lv) for px, py in seg[::2]]
                on_surf.add(VMobject(stroke_color=FG, stroke_width=3).set_points_as_corners(pts))
                floor.add(VMobject(stroke_color=C, stroke_width=3).set_points_as_corners([ax.c2p(px, py, zr[0]) for px, py in seg[::2]]))
        plt.close("all")
        t0 = left * 0.35
        sc.play(Create(on_surf), run_time=t0)
        cap = top_text(sc, "same height = one level curve: a contour map", v, 30, C).shift(DOWN * 0.6)
        sc.play(ReplacementTransform(on_surf.copy(), floor), surf.animate.set_fill(opacity=0.3), FadeIn(cap), run_time=left - t0)
        return used + left
    if mode == "gradient":
        arrows = VGroup()
        for gx in np.linspace(-w * 0.8, w * 0.8, 7):
            for gy in np.linspace(-w * 0.8, w * 0.8, 7):
                dx, dy = grad(gx, gy)
                n = math.hypot(dx, dy)
                if n < 1e-6:
                    continue
                k = 0.45 * min(1.0, n) / n
                arrows.add(Arrow(ax.c2p(gx, gy, zr[0]), ax.c2p(gx + dx * k, gy + dy * k, zr[0]), buff=0, color=C,
                                 stroke_width=4, max_tip_length_to_length_ratio=0.35))
        # a ball climbing along ∇f from a low starting point
        def climb(pt):
            path = [pt.copy()]
            for _ in range(400):
                dx, dy = grad(*pt)
                if math.hypot(dx, dy) < 1e-3:
                    break
                pt = (pt + 0.02 * np.array([dx, dy]) / max(1.0, math.hypot(dx, dy))).clip(-w, w)
                path.append(pt.copy())
            return path
        path = climb(np.array([float(p.get("a", -1.8)), float(p.get("b", -1.2))]).clip(-w + 0.2, w - 0.2))
        if len(path) < 20:  # started on a peak or flat spot: climb from a low corner instead
            path = climb(np.array([-0.6 * w, -0.35 * w]))
        trail = VMobject(stroke_color=FG, stroke_width=5).set_points_smoothly([ax.c2p(px, py, f(px, py) + 0.05) for px, py in path])
        ball = Dot3D(ax.c2p(*path[0], f(*path[0]) + 0.05), radius=0.09, color=FG)
        cap = top_text(sc, "∇f points straight uphill", v, 30, C).shift(DOWN * 0.6)
        t0 = left * 0.35
        sc.play(LaggedStart(*[GrowArrow(a) for a in arrows], lag_ratio=0.02), FadeIn(cap), run_time=t0)
        sc.add(ball)
        sc.play(Create(trail), MoveAlongPath(ball, trail), run_time=left - t0, rate_func=rate_functions.ease_in_out_sine)
        return used + left
    # double_integral over [-a, a]²
    a = float(np.clip(p.get("a", w * 0.8), 0.5, w))
    g = np.linspace(-a, a, 401)
    X, Y = np.meshgrid((g[:-1] + g[1:]) / 2, (g[:-1] + g[1:]) / 2)
    exact = float(f(X, Y).sum() * (g[1] - g[0]) ** 2)
    unit = (ax.c2p(1, 0, 0)[0] - ax.c2p(0, 0, 0)[0], ax.c2p(0, 1, 0)[1] - ax.c2p(0, 0, 0)[1], ax.c2p(0, 0, 1)[2] - ax.c2p(0, 0, 0)[2])
    ns = [3, 6, 12]
    step = left / len(ns)
    boxes = lab = None
    sc.play(surf.animate.set_fill(opacity=0.25), run_time=min(0.4, step * 0.2))
    for n in ns:
        d = 2 * a / n
        cs = (np.arange(n) + 0.5) * d - a
        new = VGroup()
        total = 0.0
        for cx in cs:
            for cy in cs:
                h = float(f(cx, cy))
                total += h * d * d
                if abs(h) < 1e-3:
                    continue
                new.add(Prism(dimensions=[d * unit[0] * 0.98, d * unit[1] * 0.98, abs(h) * unit[2]], fill_color=A if h > 0 else B,
                              fill_opacity=0.8, stroke_width=0.3, stroke_color=BG).move_to(ax.c2p(cx, cy, h / 2)))
        new_lab = top_text(sc, f"{n}×{n} boxes: {total:.3f}    exact volume: {exact:.3f}", v, 30).shift(DOWN * 0.6)
        if boxes is None:
            sc.play(FadeIn(new, lag_ratio=0.02), FadeIn(new_lab), run_time=step * 0.8)
        else:
            sc.play(FadeOut(boxes), FadeIn(new), run_time=step * 0.6)
            sc.play(FadeOut(lab), FadeIn(new_lab), run_time=step * 0.4)
        boxes, lab = new, new_lab
    return used + left


def s_vector_field(sc, p, b, v, rng):
    name = p.get("field") if p.get("field") in FIELDS else "rotation"
    F, cap = FIELDS[name]
    xr, yr = ([-4.5, 4.5], [-7, 7]) if v else ([-7.5, 7.5], [-4, 4])
    field = ArrowVectorField(lambda q: np.array([*F(q[0], q[1]), 0]), x_range=[xr[0], xr[1], 1], y_range=[yr[0], yr[1], 1],
                             colors=[A, C, B], length_func=lambda n: 0.75 * math.tanh(n / 1.5), opacity=0.8)
    dots = VGroup(*[Dot([rng.uniform(*xr), rng.uniform(*yr), 0], radius=0.06, color=FG) for _ in range(70 if v else 110)])

    def flow(m, dt):
        for d in m:
            x, y, _ = d.get_center()
            fx, fy = F(x, y)
            d.shift([fx * dt * 0.6, fy * dt * 0.6, 0])
            x, y, _ = d.get_center()
            if not (xr[0] < x < xr[1] and yr[0] < y < yr[1]) or math.hypot(x, y) < 0.15:
                d.move_to([rng.uniform(*xr), rng.uniform(*yr), 0])
    t0 = min(0.8, b * 0.25)
    lab = T(cap, 34, C).to_edge(UP, buff=V_TOP if v else L_TOP).add_background_rectangle(color=BG, opacity=0.85)
    sc.play(Create(field, lag_ratio=0.01), FadeIn(lab), run_time=t0)
    sc.play(FadeIn(dots), run_time=min(0.3, (b - t0) / 3))
    dots.add_updater(flow)
    rest = max(0.1, b - t0 - min(0.3, (b - t0) / 3))
    sc.wait(rest)
    dots.clear_updaters()
    return b


def keep_graph(sc, seg, nxt, nxt2):
    """What stays on screen into the next segment: the shared graph/surface while the next segment
    uses it again (any function: it morphs), also across a single equation in between."""
    kind = lambda x: (x or {}).get("visual", {}).get("kind")
    for attr, k in (("_calc", "calculus"), ("_mv", "multivariable")):
        old = getattr(sc, attr, None)
        if not old or not on_screen(sc, old[1]) or kind(seg) not in (k, "equation"):
            continue
        if kind(nxt) == k or (kind(nxt) == "equation" and kind(nxt2) == k):
            return set(old[1]) | veil(sc)
    la = getattr(sc, "_la", None)
    if la is not None and la in sc.mobjects and kind(seg) in ("linear_algebra", "equation") and (
            kind(nxt) == "linear_algebra" or (kind(nxt) == "equation" and kind(nxt2) == "linear_algebra")):
        return {la} | veil(sc)
    return set()


def veil(sc):
    d = getattr(sc, "_dimmed", None)
    return {d[1]} if d else set()

SCENES = {"title": s_title, "text": s_text, "equation": s_equation, "monty_hall": s_monty_hall,
          "birthday": s_birthday, "law_of_large_numbers": s_law_of_large_numbers, "clt_dice": s_clt_dice,
          "drop_chance": s_drop_chance, "bar": s_bar, "regression": s_regression,
          "calculus": s_calculus, "linear_algebra": s_linear_algebra,
          "series": s_series, "revolve": s_revolve, "multivariable": s_multivariable, "vector_field": s_vector_field, **LIFE}
# scenes that can grow out of the shapes the previous one left (see life.enter)


def render(segments, durations, out_mp4, fmt="long", fps=30, seed=7, brand="", header="", plain=False):
    """Silent video whose segment timing matches `durations` exactly, after LEAD extra seconds at the start.
    plain: the pictures only, without any text."""
    global PLAIN
    PLAIN = plain
    _text.cache_clear()  # it holds labels made with the other setting
    durations = [durations[0] + LEAD, *durations[1:]]
    vertical = fmt == "vertical"
    rng = np.random.default_rng(seed)

    class Video(ThreeDScene):
        def construct(self):
            if brand and vertical:  # long videos already show the channel; Shorts get reposted
                self.add_fixed_in_frame_mobjects(T(brand, 22, "#3e434d").to_edge(DOWN, buff=0.35))
            if header:  # the Short's question stays pinned above the animation, so it works with the sound off
                # big and bold: the top Shorts' question reads at a glance in the feed (weekly review, Dec 27)
                h = VGroup(*[T(l, 56, A, "BOLD") for l in textwrap.wrap(header, 24 if len(header) <= 24 else max(16, len(header) // 2 + 3))])
                h.arrange(DOWN, buff=0.15)  # one line if it fits, else two even ones, never a single word left over
                h.scale_to_fit_width(min(h.width, 8.4))
                if h.height > 1.55:  # two lines must clear the scene labels that start just below y = 5.9
                    h.scale_to_fit_height(1.55)
                self.add_fixed_in_frame_mobjects(h.move_to(UP * (7.5 - h.height / 2)))
            prog = VGroup()
            if not vertical and not plain:  # chapter strip: one dot per segment (Shorts skip it so the loop seam stays invisible)
                prog = VGroup(*[Dot(radius=0.07, color=MUTED, fill_opacity=0.35) for _ in segments]) \
                    .arrange(RIGHT, buff=0.32).to_edge(DOWN, buff=0.25)
                self.add_fixed_in_frame_mobjects(prog)
            fixed = set(self.mobjects)
            self._pinned = fixed
            hdr, hdr_text = None, ""
            end = 0.0  # target end time of the current segment; absorbs any frame-rounding drift
            for i, (seg, dur) in enumerate(zip(segments, durations)):
                vis = seg.get("visual") or {}
                end += dur
                anims = []
                if not vertical and not plain:
                    anims = [prog[i].animate.set_fill(A, 1).scale(1.4)] + \
                            ([prog[i - 1].animate.set_fill(FG, 0.8).scale(1 / 1.4)] if i else [])
                    # pinned formula/concept line: stays across segments, swaps when the script changes it
                    new_text = (seg.get("header") or hdr_text).strip()
                    if new_text != hdr_text:
                        new = header_line(new_text)
                        self.add_fixed_in_frame_mobjects(new)
                        anims += [FadeIn(new, shift=DOWN * 0.15)] + ([FadeOut(hdr)] if hdr is not None else [])
                        fixed.discard(hdr)
                        hdr, hdr_text = new, new_text
                        fixed.add(hdr)
                if anims:
                    self.play(*anims, run_time=0.3)
                self._next_kind = (segments[i + 1].get("visual") or {}).get("kind") if i + 1 < len(segments) else None
                budget = max(0.4, end - OUT - self.renderer.time)
                try:
                    used = SCENES[vis.get("kind")](self, vis.get("params", {}), budget, vertical, rng)
                except Exception as e:  # bad AI params -> plain text fallback, never crash a run
                    print(f"scene {vis.get('kind')} failed ({e}); text fallback")
                    try:  # a crash mid-animation leaves its video segment open; close it so rendering can go on
                        self.renderer.file_writer.end_animation(allow_write=True)
                    except Exception:
                        pass
                    if getattr(self, "_backdrop", None):
                        self._backdrop.hide(OUT)
                    self.stop_ambient_camera_rotation()
                    self.remove(*[m for m in self.mobjects if m not in fixed])
                    used = s_text(self, {"lines": []}, budget, vertical, rng)
                rest = end - OUT - self.renderer.time
                nxt = segments[i + 1: i + 3] + [None, None]
                keep = keep_graph(self, seg, nxt[0], nxt[1])
                push = [] if keep or getattr(self, "_3d", False) or getattr(getattr(self, "_backdrop", None), "pose", None) \
                    else [m for m in self.mobjects if m not in fixed and m.family_members_with_points()]
                if rest > 0.5 and push:  # finished early: a slow push-in, so the picture never stands still
                    self.play(Group(*push).animate.scale(1 + min(0.05, 0.015 * rest)), run_time=rest, rate_func=rate_functions.linear)
                elif rest > 0.01:
                    self.wait(rest)
                hero = hero_in(self)
                if hero is not None and nxt[0] and (nxt[0].get("visual") or {}).get("kind") in FLOWS:
                    keep = keep | {hero}
                live = [m for m in self.mobjects if m not in fixed and m not in keep]
                for m in live:  # always_redraw objects can change shape mid-fade and crash FadeOut
                    m.clear_updaters()
                if live:
                    self.play(*[FadeOut(m) for m in live], run_time=OUT)
                else:
                    self.wait(OUT)
                if getattr(self, "_backdrop", None):
                    self._backdrop.tidy()
                if getattr(self, "_3d", False) and not keep:  # back to the flat 2D view for the next scene
                    self.stop_ambient_camera_rotation()
                    self.set_camera_orientation(phi=0, theta=-90 * DEGREES)
                    self._3d = False

    out_dir = os.path.dirname(os.path.abspath(out_mp4))
    name = os.path.splitext(os.path.basename(out_mp4))[0]
    size = {"pixel_width": 1080, "pixel_height": 1920, "frame_height": 16.0, "frame_width": 9.0} if vertical \
        else {"pixel_width": 1920, "pixel_height": 1080, "frame_height": 8.0, "frame_width": 8.0 * 16 / 9}
    with tempconfig({**size, "frame_rate": fps, "background_color": BG, "media_dir": os.path.join(out_dir, "manim"),
                     "output_file": name, "disable_caching": True, "verbosity": "WARNING",
                     "progress_bar": "none",
                     # near-lossless intermediate: finalize() re-encodes, so don't compress twice at Manim's crf 23
                     "video_encoder_options": {"crf": "8", "preset": "veryfast", "tune": "animation"}}):
        sc = Video()
        try:
            sc.render()
        finally:
            if getattr(sc, "_backdrop", None):
                sc._backdrop.painters.close()
        return str(sc.renderer.file_writer.movie_file_path)
