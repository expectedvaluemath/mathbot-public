"""Parametric animated scenes. Every number shown on screen is computed here,
not taken from the AI-written script, so the visuals can't lie.

Each scene: build(ax, params, rng) -> update(t) where t goes 0..1 over the segment.
"""
import math
import numpy as np

BG = "#0f1117"
FG = "#e8e8ec"
MUTED = "#8a8fa3"
A = "#4cc9f0"   # accent 1
B = "#f72585"   # accent 2
C = "#ffd166"   # accent 3


def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def style_ax(ax, grid=True):
    ax.set_facecolor(BG)
    for s in ax.spines.values():
        s.set_color(MUTED)
    ax.tick_params(colors=MUTED, labelsize=13)
    ax.xaxis.label.set_color(FG)
    ax.yaxis.label.set_color(FG)
    ax.xaxis.label.set_fontsize(18)
    ax.yaxis.label.set_fontsize(18)
    ax.title.set_color(FG)
    if grid:
        ax.grid(color="#262a36", lw=0.8)


def blank(ax):
    ax.set_axis_off()
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)


# ---------- text scenes ----------

def title(ax, p, rng):
    blank(ax)
    t1 = ax.text(0.5, 0.58, p.get("text", ""), ha="center", va="center", color=FG,
                 fontsize=p.get("size", 40), weight="bold", wrap=True)
    t2 = ax.text(0.5, 0.40, p.get("subtitle", ""), ha="center", va="center",
                 color=A, fontsize=22)

    def update(t):
        t1.set_alpha(ease(t * 4))
        t2.set_alpha(ease(t * 4 - 0.6))
    return update


def text(ax, p, rng):
    blank(ax)
    lines = p.get("lines", [])
    n = max(1, len(lines))
    arts = []
    for i, line in enumerate(lines):
        y = 0.5 + (n - 1) * 0.09 - i * 0.18
        arts.append(ax.text(0.5, y, line, ha="center", va="center", color=FG,
                            fontsize=p.get("size", 28), wrap=True))

    def update(t):
        for i, a in enumerate(arts):
            a.set_alpha(ease((t * n * 1.3) - i))
    return update


def equation(ax, p, rng):
    blank(ax)
    eq = ax.text(0.5, 0.56, f"${p['latex'].strip().strip('$')}$", ha="center", va="center",
                 color=FG, fontsize=p.get("size", 40))
    note = ax.text(0.5, 0.32, p.get("note", ""), ha="center", va="center",
                   color=C, fontsize=20, wrap=True)

    def update(t):
        eq.set_alpha(ease(t * 3))
        note.set_alpha(ease(t * 3 - 1))
    return update


# ---------- simulations ----------

def monty_hall(ax, p, rng):
    n = int(p.get("games", 3000))
    car = rng.integers(0, 3, n)
    pick = rng.integers(0, 3, n)
    stay_win = (car == pick).astype(float)
    switch_win = 1 - stay_win
    k = np.arange(1, n + 1)
    stay = np.cumsum(stay_win) / k
    switch = np.cumsum(switch_win) / k
    style_ax(ax)
    ax.set_xlim(1, n)
    ax.set_ylim(0, 1)
    ax.set_xlabel("games played")
    ax.set_ylabel("win rate")
    ax.axhline(1 / 3, color=B, ls="--", lw=1, alpha=.5)
    ax.axhline(2 / 3, color=A, ls="--", lw=1, alpha=.5)
    ls, = ax.plot([], [], color=B, lw=3)
    lw, = ax.plot([], [], color=A, lw=3)
    lab = ax.text(0.98, 0.04, "", transform=ax.transAxes, ha="right", color=FG, fontsize=18)

    def update(t):
        m = max(2, int(ease(t * 1.15) * n))
        ls.set_data(k[:m], stay[:m])
        lw.set_data(k[:m], switch[:m])
        lab.set_text(f"{m} games   switch: {switch[m-1]:.1%}   stay: {stay[m-1]:.1%}")
    return update


def birthday(ax, p, rng):
    maxn = int(p.get("max_people", 70))
    hl = int(p.get("highlight", 23))
    ns = np.arange(1, maxn + 1)
    probs = 1 - np.cumprod((365 - ns + 1) / 365)
    style_ax(ax)
    ax.set_xlim(1, maxn)
    ax.set_ylim(0, 1)
    ax.set_xlabel("people in the room")
    ax.set_ylabel("P(at least one shared birthday)")
    ax.axhline(0.5, color=MUTED, ls="--", lw=1)
    line, = ax.plot([], [], color=A, lw=3)
    dot, = ax.plot([], [], "o", color=C, ms=12)
    lab = ax.text(0, 0, "", color=C, fontsize=18)

    def update(t):
        m = max(1, int(ease(t * 1.2) * maxn))
        line.set_data(ns[:m], probs[:m])
        if m >= hl:
            dot.set_data([hl], [probs[hl - 1]])
            lab.set_position((hl + 1.5, probs[hl - 1] - 0.08))
            lab.set_text(f"{hl} people → {probs[hl-1]:.1%}")
    return update


def law_of_large_numbers(ax, p, rng):
    prob = float(p.get("p", 0.5))
    n = int(p.get("flips", 3000))
    x = (rng.random(n) < prob).astype(float)
    k = np.arange(1, n + 1)
    run = np.cumsum(x) / k
    style_ax(ax)
    ax.set_xscale("log")
    ax.set_xlim(1, n)
    ax.set_ylim(0, 1)
    ax.set_xlabel(p.get("xlabel", "number of trials (log scale)"))
    ax.set_ylabel(p.get("ylabel", "running proportion"))
    ax.axhline(prob, color=C, ls="--", lw=1.5)
    line, = ax.plot([], [], color=A, lw=2.5)
    lab = ax.text(0.98, 0.04, "", transform=ax.transAxes, ha="right", color=FG, fontsize=18)

    def update(t):
        m = max(2, int(n ** ease(t * 1.15)))
        line.set_data(k[:m], run[:m])
        lab.set_text(f"after {m}: {run[m-1]:.3f}  (true value {prob})")
    return update


def clt_dice(ax, p, rng):
    d = int(p.get("dice", 3))
    n = int(p.get("rolls", 6000))
    sums = rng.integers(1, 7, (n, d)).sum(axis=1)
    edges = np.arange(d - 0.5, 6 * d + 1.5)
    style_ax(ax)
    ax.set_xlabel(f"sum of {d} dice")
    ax.set_ylabel("share of rolls")
    mu, sd = 3.5 * d, math.sqrt(d * 35 / 12)
    xs = np.linspace(d, 6 * d, 300)
    normal = np.exp(-(xs - mu) ** 2 / (2 * sd ** 2)) / (sd * math.sqrt(2 * math.pi))
    ax.set_xlim(d - 1, 6 * d + 1)
    ax.set_ylim(0, normal.max() * 1.35)
    bars = ax.bar(edges[:-1] + 0.5, np.zeros(len(edges) - 1), width=0.85, color=A)
    curve, = ax.plot([], [], color=C, lw=3)
    lab = ax.text(0.02, 0.92, "", transform=ax.transAxes, color=FG, fontsize=18)

    def update(t):
        m = max(1, int(ease(t * 1.1) * n))
        h, _ = np.histogram(sums[:m], edges)
        for b, v in zip(bars, h / m):
            b.set_height(v)
        lab.set_text(f"{m} rolls")
        if t > 0.75:
            curve.set_data(xs, normal)
    return update


def drop_chance(ax, p, rng):
    prob = float(p.get("p", 0.001))
    nmax = int(math.ceil(math.log(0.01) / math.log(1 - prob)))
    ns = np.linspace(0, nmax, 400)
    pr = 1 - (1 - prob) ** ns
    style_ax(ax)
    ax.set_xlim(0, nmax * 1.05)
    ax.set_ylim(0, 1.02)
    ax.set_xlabel(p.get("xlabel", "attempts"))
    ax.set_ylabel("chance you've got it")
    ax.set_title(p.get("label", f"p = {prob:g} per attempt"), fontsize=20)
    line, = ax.plot([], [], color=A, lw=3)
    marks = []
    for q, col in [(0.5, C), (0.9, B), (0.99, FG)]:
        n_q = math.log(1 - q) / math.log(1 - prob)
        marks.append((q, n_q, ax.axvline(n_q, color=col, ls="--", alpha=0),
                      ax.text(n_q, q - 0.07, f"{q:.0%}: {math.ceil(n_q):,} ", color=col,
                              fontsize=16, alpha=0, ha="right")))

    def update(t):
        m = max(2, int(ease(t * 1.2) * len(ns)))
        line.set_data(ns[:m], pr[:m])
        for q, n_q, vl, tx in marks:
            if ns[m - 1] >= n_q:
                vl.set_alpha(.8)
                tx.set_alpha(1)
    return update


def bar(ax, p, rng):
    labels = p["labels"]
    vals = np.array(p["values"], float)
    fmt = p.get("value_fmt", "{:.2f}")
    style_ax(ax)
    ax.set_title(p.get("title", ""), fontsize=20)
    ax.set_ylim(0, vals.max() * 1.25)
    cols = [A, B, C, "#80ed99", "#b388eb", "#ff9f1c"]
    bars = ax.bar(labels, np.zeros(len(vals)), color=[cols[i % 6] for i in range(len(vals))])
    txt = [ax.text(i, 0, "", ha="center", va="bottom", color=FG, fontsize=18) for i in range(len(vals))]

    def update(t):
        e = ease(t * 2)
        for b, v, tx, i in zip(bars, vals, txt, range(len(vals))):
            b.set_height(v * e)
            tx.set_position((i, v * e))
            tx.set_text(fmt.format(v) if e > 0.95 else "")
    return update


def regression(ax, p, rng):
    n = int(p.get("n", 60))
    x = rng.uniform(0, 10, n)
    y = p.get("intercept", 2) + p.get("slope", 1.5) * x + rng.normal(0, p.get("noise", 2), n)
    b1, b0 = np.polyfit(x, y, 1)
    r = np.corrcoef(x, y)[0, 1]
    style_ax(ax)
    ax.set_xlabel(p.get("xlabel", "x"))
    ax.set_ylabel(p.get("ylabel", "y"))
    ax.set_xlim(-0.5, 10.5)
    ax.set_ylim(y.min() - 2, y.max() + 2)
    sc = ax.scatter([], [], color=A, s=50)
    line, = ax.plot([], [], color=C, lw=3)
    lab = ax.text(0.02, 0.92, "", transform=ax.transAxes, color=FG, fontsize=18)

    def update(t):
        m = int(ease(t * 2) * n)
        sc.set_offsets(np.c_[x[:m], y[:m]] if m else np.empty((0, 2)))
        if t > 0.55:
            xs = np.array([0, 10 * ease((t - 0.55) * 3)])
            line.set_data(xs, b0 + b1 * xs)
            lab.set_text(f"ŷ = {b0:.2f} + {b1:.2f}x     r = {r:.2f}")
    return update


FUNCS = {  # name: f, f', antiderivative, x_range, y_range
    "x^2": (lambda x: x ** 2, lambda x: 2 * x, lambda x: x ** 3 / 3, [0, 3, 1], [0, 9, 3]),
    "sin": (np.sin, np.cos, lambda x: -np.cos(x), [0, 6, 1], [-1.5, 1.5, 0.5]),
    "x^3-3x": (lambda x: x ** 3 - 3 * x, lambda x: 3 * x ** 2 - 3, lambda x: x ** 4 / 4 - 1.5 * x ** 2, [-2, 2, 1], [-3, 3, 1]),
    "sqrt": (np.sqrt, lambda x: 0.5 / np.sqrt(x), lambda x: 2 / 3 * x ** 1.5, [0, 8, 2], [0, 3, 1]),
    "exp": (np.exp, np.exp, np.exp, [-2, 2, 1], [0, 8, 2]),
}
SOLIDS = {**FUNCS,  # revolve only: 1/x runs off the screen near 0, so it starts at 1
          "1/x": (lambda x: 1 / x, lambda x: -1 / x ** 2, np.log, [1, 10, 3], [0, 1, 0.5])}
TAYLOR0 = {  # k-th derivative at 0, for Taylor polynomials
    "sin": lambda k: [0, 1, 0, -1][k % 4], "exp": lambda k: 1,
    "x^2": lambda k: 2 if k == 2 else 0, "x^3-3x": lambda k: {1: -3, 3: 6}.get(k, 0),
}
SERIES = {  # name: (term n>=1, limit or None, label)
    "geometric": (lambda n: 0.5 ** n, 1.0, "1/2 + 1/4 + 1/8 + ..."),
    "basel": (lambda n: 1 / n ** 2, math.pi ** 2 / 6, "1 + 1/4 + 1/9 + 1/16 + ..."),
    "alternating": (lambda n: (-1) ** (n + 1) / n, math.log(2), "1 - 1/2 + 1/3 - 1/4 + ..."),
    "harmonic": (lambda n: 1 / n, None, "1 + 1/2 + 1/3 + 1/4 + ..."),
}
FUNCS3 = {  # name: f(x, y), (fx, fy), label, xy half-width, z_range
    "paraboloid": (lambda x, y: (x * x + y * y) / 3, lambda x, y: (2 * x / 3, 2 * y / 3), "z = (x² + y²) / 3", 2.5, [0, 4, 1]),
    "saddle": (lambda x, y: (x * x - y * y) / 3, lambda x, y: (2 * x / 3, -2 * y / 3), "z = (x² − y²) / 3", 2.5, [-2, 2, 1]),
    "wave": (lambda x, y: 1.5 * np.sin(x) * np.cos(y), lambda x, y: (1.5 * np.cos(x) * np.cos(y), -1.5 * np.sin(x) * np.sin(y)),
             "z = 1.5 sin x cos y", 3, [-2, 2, 1]),
    "bump": (lambda x, y: 3 * np.exp(-(x * x + y * y) / 2), lambda x, y: (-x * 3 * np.exp(-(x * x + y * y) / 2), -y * 3 * np.exp(-(x * x + y * y) / 2)),
             "z = 3e^(−(x² + y²)/2)", 3, [0, 3, 1]),
}
FIELDS = {  # name: F(x, y), caption
    "rotation": (lambda x, y: (-y, x), "curl ≠ 0: the flow spins"),
    "source": (lambda x, y: (0.5 * x, 0.5 * y), "divergence > 0: the flow spreads out"),
    "sink": (lambda x, y: (-0.5 * x, -0.5 * y), "divergence < 0: the flow drains in"),
    "saddle": (lambda x, y: (0.6 * x, -0.6 * y), "in along one axis, out along the other"),
    "shear": (lambda x, y: (0.6 * y, 0), "shear: layers slide past each other"),
}

def calculus(ax, p, rng):
    """Simple fallback; the Manim renderer animates the real thing."""
    f, df, F, xr, yr = FUNCS.get(p.get("f"), FUNCS["x^2"])
    style_ax(ax)
    ax.set_xlim(xr[0], xr[1])
    ax.set_ylim(yr[0], yr[1])
    xs = np.linspace(xr[0] + 1e-3, xr[1], 300)
    line, = ax.plot([], [], color=A, lw=3)

    def update(t):
        m = max(2, int(ease(t * 2) * len(xs)))
        line.set_data(xs[:m], f(xs[:m]))
    return update


def linear_algebra(ax, p, rng):
    """Simple fallback; the Manim renderer animates the real thing."""
    style_ax(ax)
    ax.set_xlim(-5, 5)
    ax.set_ylim(-4, 4)
    ax.set_aspect("equal")
    for key, col in (("v", A), ("w", B)):
        try:
            x, y = (float(c) for c in p.get(key, [2, 1] if key == "v" else [-1, 2]))
            ax.annotate("", (x, y), (0, 0), arrowprops=dict(color=col, width=3))
        except Exception:
            pass
    return lambda t: None


SCENES = {
    "title": title, "text": text, "equation": equation,
    "monty_hall": monty_hall, "birthday": birthday,
    "law_of_large_numbers": law_of_large_numbers, "clt_dice": clt_dice,
    "drop_chance": drop_chance, "bar": bar, "regression": regression,
    "calculus": calculus, "linear_algebra": linear_algebra,
    # real-life scenes, 3D and flow only exist in the Manim renderer; the fallback shows their caption
    "series": lambda ax, p, rng: text(ax, {"lines": [SERIES.get(p.get("series"), SERIES["geometric"])[2]]}, rng),
    "revolve": lambda ax, p, rng: text(ax, {"lines": ["solid of revolution"]}, rng),
    "multivariable": lambda ax, p, rng: text(ax, {"lines": [FUNCS3.get(p.get("f"), FUNCS3["paraboloid"])[2]]}, rng),
    "glass_bridge": lambda ax, p, rng: text(ax, {"lines": ["left or right?", "one pane holds, one breaks"]}, rng),
    "crowd": lambda ax, p, rng: text(ax, {"lines": [f"{g['label']}: {g['count']:,}" for g in p["groups"][:4]]}, rng),
    "coins": lambda ax, p, rng: text(ax, {"lines": ["flipping coins"]}, rng),
    "dice": lambda ax, p, rng: text(ax, {"lines": [f"rolling {p.get('dice', 2)} dice"]}, rng),
    "loot_boxes": lambda ax, p, rng: text(ax, {"lines": [f"opening {p.get('tries', 100)} boxes"]}, rng),
    "dial": lambda ax, p, rng: text(ax, {"lines": ["spinning a dial"]}, rng),
    "pizza": lambda ax, p, rng: text(ax, {"lines": ["1 + 1/2 + ..."]}, rng),
    "calculator": lambda ax, p, rng: text(ax, {"lines": [f"{p.get('fn', 'sin')}({p.get('x', 37)})"]}, rng),
    "hill": lambda ax, p, rng: text(ax, {"lines": ["standing on a hill"]}, rng),
    "rubber_sheet": lambda ax, p, rng: text(ax, {"lines": ["stretching a rubber sheet"]}, rng),
    "pin_board": lambda ax, p, rng: regression(ax, p, rng),
    "custom": lambda ax, p, rng: text(ax, {"lines": [p.get("title", "")]}, rng),
    "vector_field": lambda ax, p, rng: text(ax, {"lines": [FIELDS.get(p.get("field"), FIELDS["rotation"])[1]]}, rng),
}

# visuals that show numbers or words, not a thing: only a thumbnail picture when nothing else is there
CHARTS = {"title", "text", "equation", "monty_hall", "birthday", "law_of_large_numbers", "clt_dice", "drop_chance", "bar",
          "regression", "calculus", "series"}

CATALOG = """
REAL-LIFE SCENES (the thing itself, animated; results are simulated, so don't state exact simulated outcomes):
glass_bridge {mode, steps: int, players: int, safe_steps: int} - a player on a bridge of glass pane pairs, one safe
  and one that breaks (Squid Game). Consecutive segments stay on the same bridge.
  modes: choose (stands at the first pair, left or right?) | cross (jumps pane to pane with a live "1 in 2, 4, 8..."
  readout; safe_steps = right guesses before a pane shatters and they fall, leave out to cross everything) |
  paths (all 2^steps routes light up and are counted, then the single safe one) |
  team (players go one after another, each fall reveals a pane for the rest; shows how many are left)
crowd {icon: "person"|"email"|"box", groups: [{label, count}] (1-4, whole numbers), title} - a mixed crowd gets coloured
  by group, then everyone walks into their group. For populations, polls, test results, spam, survivors
coins {flips: up to 30, p, first: e.g. "HHHHH"} - real coin tosses that land one by one with a heads/tails tally;
  first fixes the opening results, the rest are random
dice {dice: up to 12, rolls: up to 8} - dice tumble, land and are totalled
loot_boxes {p: float, tries: up to 200} - a wall of boxes opened one by one, wins glow; for rare drops and lotteries
dial {mode, max, spins: up to 12, target, within, sectors: [{label, share}]} - a big dial with a spinning needle that slows
  down and stops at a random spot; for anything continuous (0 to max), or with sectors for wheels, spinners and roulette.
  The needle stays where it stopped for the next dial segment. modes: spin (target/within lights up a zone and counts
  the hits, within 0 = exactly target) | zoom (closes in on the tip where it stopped: another decimal every time)
pizza {series: "geometric"|"harmonic", first: 1|0.5, terms} - slices of 1, 1/2, 1/4... (or 1, 1/2, 1/3...) drop onto plates
  with a running total. geometric: up to 9 terms, never fills the last plate; harmonic: up to 31 terms, 4 terms pass 2,
  11 pass 3, 31 pass 4
calculator {mode, fn: "sin"|"cos"|"exp", x: number (degrees for sin and cos, 0-5 for exp)} - a pocket calculator.
  modes: press (the keys are pressed, the answer appears) | inside (it adds up x, x^3/6, x^5/120... term by term until every digit is right)
hill {mode, blindfold: bool} - a person on a hillside with a valley below. modes: stand | slopes (arrows fan out from their
  feet, one slope per direction) | downhill (blindfolded, steps down the steepest slope to the bottom: gradient descent)
rubber_sheet {matrix: [[a, b], [c, d]] (entries within 3)} - a rubber sheet with a face and arrows printed on it is stretched by
  the matrix; arrows that keep their direction (eigenvectors) light up. Good ones: [[2, 1], [1, 2]], [[2, 0], [0, 0.5]]
pin_board {n: up to 80, slope, intercept, noise, xlabel, ylabel, samples: up to 12} - pins on a cork board and a string pulled
  tight along the best line; with samples, new points are drawn each time and every string stays, showing how far the line can move
custom {scene, act, show, title} - ANY OTHER THING, drawn in 3D for this video by an animator who reads your description. Use it
  whenever the topic is about a thing not listed above. scene: a short name; every segment with the same name shares one
  place and one set of objects, so use ONE scene (two at most) for the whole script, long video and short together. act: a short name for
  what happens in this segment; reuse an act to show it again, at most 5 different acts. show: 1-3 sentences on what is seen from start to end
  (the objects, what moves, exact counts and numbers to draw). title: the short text above it (optional).
  Describe the real thing doing something, close up: one simple action per act, with a handful of large objects. Never ask it for
  timelines, axes, charts, tallies or rows of tiny dots or labels: the chart visuals below do those, in a segment of their own.
  An act that plays while a question is asked must not show or label the answer; give the answer its own act or visual
  Next to "params" also give "fallback": {"kind", "params"}, another visual from this catalog, used only if the drawing fails;
  a bar of this topic's own numbers if it has any. Never a graph of something else
CHARTS AND TEXT:
title {text, subtitle}
text {lines: [up to 4 short lines]}
equation {latex (matplotlib mathtext, no \\begin), note}
monty_hall {games: int} - simulates the game, plots stay vs switch win rates
birthday {max_people: int, highlight: int} - exact shared-birthday probability curve
law_of_large_numbers {p: float, flips: int, xlabel, ylabel} - running proportion converging
clt_dice {dice: int, rolls: int} - histogram of dice sums becoming a bell curve
drop_chance {p: float, label, xlabel} - P(at least one success) vs attempts, marks 50/90/99%
bar {labels: [str], values: [num], title, value_fmt (python format, e.g. "{:.1%}")}
regression {n, slope, intercept, noise, xlabel, ylabel} - scatter + fitted line, shows r
calculus {f: "x^2"|"sin"|"x^3-3x"|"sqrt", mode, a, b} - animated graph of f. Consecutive calculus segments
  with the same f keep the graph on screen and only the overlay changes, so concepts flow into each other.
  modes: curve (just the graph) | limit (points slide toward x=a, live f(x) readout) |
  derivative (secant at a shrinks into the tangent, shows slope -> f'(a)) |
  slope_function (tangent slides along the curve while the graph of f' is traced) |
  optimize (slope_function, then marks max/min where f'=0) |
  riemann (rectangles from a to b double 4->64, sum approaches the exact area) |
  area (area from a to x sweeps to b, live value: fundamental theorem of calculus)
  taylor (Taylor polynomials around 0 of degree 1, 3, 5, ... hug the curve; f must be sin, exp, x^2 or x^3-3x)
  extra calculus f: "exp"
series {series: "geometric"|"basel"|"alternating"|"harmonic"} - partial sums plotted as terms are added;
  converges to its limit (dashed) or, for harmonic, keeps growing
revolve {f: a calculus f or "1/x", a, b} - 3D: the graph of f on [a, b] spins around the x-axis into a solid, shows volume π∫f² dx.
  "1/x" from 1 to 10 is Gabriel's horn. No other f exists, so never use it for a shape these can't make
multivariable {f: "paraboloid"|"saddle"|"wave"|"bump", mode, a, b} - 3D surface z = f(x, y) with a slowly
  turning camera. Consecutive multivariable segments with the same f keep the surface on screen.
  modes: surface | partial (slice at y = b, tangent slides along it, shows ∂f/∂x) |
  level_curves (contour lines on the surface drop to the floor as a map) |
  gradient (gradient arrows on the floor, a ball climbs uphill along ∇f) |
  double_integral (3D boxes under the surface over [-a, a]², 3x3 -> 6x6 -> 12x12, sum approaches the volume)
vector_field {field: "rotation"|"source"|"sink"|"saddle"|"shear"} - arrows of the field with particles flowing along it
linear_algebra {mode, v: [x, y], w: [x, y], c: num, matrix: [[a, b], [c, d]]} - 2D grid with arrows.
  Numbers are small (vectors within ±3, matrix entries within ±3). Consecutive linear_algebra segments keep the
  grid on screen, so concepts flow into each other.
  modes: vectors (draw v and w) | add (tip-to-tail v + w) | scale (v stretches to c·v) |
  span (all combinations a·v + b·w fill the plane, or a line if v, w line up) | dot (projection of w on v, v·w) |
  transform (the whole grid and î, ĵ move by the matrix) | determinant (unit square's area scales by det) |
  eigen (grid moves by the matrix; eigenvectors stay on their dashed lines, shows λ)
""".strip()
