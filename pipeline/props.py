"""Real-life scenes built around one object: a dial, pizzas, a calculator, a hill, a rubber sheet, a pin board, and
`custom` (an object drawn for one video, see custom.py). Like life.py, results are simulated or computed here and
stage.js only draws them. Without 3D each one plays the closest chart instead."""
import math

import numpy as np
from manim import DOWN, UP, FadeOut, VGroup

from .manim_render import A, C, FG, MUTED  # first: it imports life.py itself
from .life import LIFE, ease, film, hero_in, label, top
from .stage3d import backdrop


def real(sc, b, v, rng, hud, kind, opts, state, chart):
    """Film a scene that exists only in 3D; chart: the (kind, params) to play where there is no 3D."""
    if backdrop(sc):
        return film(sc, lambda s: VGroup(), b, hud, (kind, opts, state))
    from .manim_render import SCENES
    hero, used = hero_in(sc), 0.0
    if hero is not None:
        used, sc._hero = min(0.3, b * 0.2), None
        sc.play(FadeOut(hero), run_time=used)
    return used + SCENES[chart[0]](sc, chart[1], b - used, v, rng)


def length(b):
    return max(0.1, b - min(0.8, b * 0.25))  # film() spends the rest on the way in


def two_lines(v, main, sub="", color=FG, faint=MUTED):
    g = VGroup(top(main, v, color))
    if sub:
        t = label(sub, 28, faint)
        g.add(t.scale_to_fit_width(min(t.width, 8.2 if v else 12)).next_to(g[0], DOWN, buff=0.15))
    return g


# ---------------- dial ----------------

SLICES = ["#9c5a10", "#33506f", "#1f6b42", "#7d2f1e", "#573d75", "#7a6a1e", "#235f5f", "#4d5463"]
PAINT = {"red": "#8f1d14", "black": "#0b0c10", "green": "#1f6b42", "blue": "#1f4a80", "yellow": "#a07a10", "purple": "#573d75"}


def s_dial(sc, p, b, v, rng):
    hi = float(p.get("max") or 100)
    if not 0 < hi < 1e6:
        hi = 100.0
    dur = length(b)
    sectors = [(str(q["label"]), max(0.0, float(q["share"]))) for q in p.get("sectors") or []][:8]
    total = sum(q for _, q in sectors)
    if total <= 0:
        sectors = []
    parts = [{"label": n, "share": q / total, "color": PAINT.get(n.lower(), c)} for (n, q), c in zip(sectors, SLICES)]
    edges = np.cumsum([q["share"] for q in parts]) * hi
    part = lambda x: min(len(parts) - 1, int(np.searchsorted(edges, x, side="right")))
    target = None if sectors or p.get("target") is None else min(hi, max(0.0, float(p["target"])))
    within = max(0.0, float(p.get("within") or 0))
    zoom = p.get("mode") == "zoom" and not sectors
    last = getattr(sc, "_dial", None)  # the needle stays where the last segment left it
    if last is None or last[0] != hi:
        last = (hi, float(rng.random()) * hi)
    opts = {"max": hi, "R": 3.4 if v else 2.1, "y": 0.4 if v else -0.25, "sectors": parts, "target": target,
            "within": max(within, hi * 0.0008), "near": last[1] if zoom else None}
    chart = ("bar", {"labels": [q["label"] for q in parts], "values": [q["share"] for q in parts], "value_fmt": "{:.0%}"}) if sectors \
        else ("law_of_large_numbers", {"p": 0.5, "ylabel": "share landing in one half"})

    if zoom:  # closer and closer to the tip: there is always another decimal
        sc._dial = last
        x = last[1]
        level = lambda s: 160 ** ease((s - 0.12 * dur) / (0.75 * dur))
        first = max(0, 2 - int(math.floor(math.log10(hi))))  # decimals of the coarsest marks

        def hud(s):
            seen = first + int(math.log10(level(s)) + 0.35)
            shown = math.floor(x * 10 ** seen) / 10 ** seen  # cut, not rounded: more digits only get added
            return two_lines(v, f"it landed on {shown:.{seen}f}...", f"zoom: {level(s):,.0f}x", A)
        return real(sc, b, v, rng, hud, "dial", opts, lambda s: {"at": x, "zoom": level(s), "marks": []}, chart)

    n = max(1, min(int(p.get("spins") or 1), 12, max(1, int(dur / 0.9))))
    lands = rng.random(n) * hi
    each = dur / n
    turn = min(each * 0.75, 4.0)
    sc._dial = (hi, float(lands[-1]))
    starts = [last[1], *lands[:-1]]

    def when(s):
        i = min(n - 1, int(s / each))
        return i, min(1.0, (s - i * each) / turn)

    def state(s):
        i, u = when(s)
        a, z = starts[i], lands[i]
        whole = 2 + math.ceil(turn)
        at = a + ((z - a) % hi + whole * hi) * (1 - (1 - ease(u / 0.12) * u) ** 3)  # quick start, long slow finish
        return {"at": float(at), "zoom": 1, "marks": [float(x) for x in lands[:i + (u >= 1)]]}

    def hud(s):
        i, u = when(s)
        done = lands[:i + (u >= 1)]
        if sectors:
            tally = ", ".join(f"{q['label']} {sum(part(x) == k for x in done)}" for k, q in enumerate(parts))
            return two_lines(v, parts[part(done[-1])]["label"] if u >= 1 else "where will it stop?", tally if n > 1 else "", A if u >= 1 else FG)
        sub = ""
        if target is not None and len(done):
            hits = int((abs(done - target) <= within).sum())
            sub = f"within {within:g} of {target:g}: {hits} of {len(done)}" if within else f"exactly {target:g}: {hits} of {len(done)}"
        return two_lines(v, f"landed on {done[-1]:.6f}..." if u >= 1 else "where will it stop?", sub, A if u >= 1 else FG)
    return real(sc, b, v, rng, hud, "dial", opts, state, chart)


# ---------------- pizzas: adding 1 + 1/2 + ... slice by slice ----------------

def slices(terms):
    """Lay the terms around as many plates as they need: [term index, plate, from, to] in turns, plus the plate count."""
    out, at = [], 0.0
    for i, t in enumerate(terms):
        end = at + t
        while end - at > 1e-9:
            plate = int(at + 1e-9)
            stop = min(end, plate + 1)
            out.append([i, plate, max(0.0, at - plate), stop - plate])
            at = stop
        at = end
    return out, out[-1][1] + 1


def s_pizza(sc, p, b, v, rng):
    harmonic = p.get("series") == "harmonic"
    first = 0.5 if not harmonic and p.get("first") == 0.5 else 1.0
    n = max(2, min(int(p.get("terms") or (11 if harmonic else 8)), 31 if harmonic else 9))
    terms = [1 / (k + 1) for k in range(n)] if harmonic else [first / 2 ** k for k in range(n)]
    name = lambda t: "1" if t == 1 else f"1/{round(1 / t)}"
    pieces, plates = slices(terms)
    dur = length(b)
    gap = dur * 0.9 / n
    air = max(0.35, min(0.8, gap))
    drop = lambda s: [ease((s - k * gap) / air) if k or s >= 0 else 0 for k in range(n)]

    def hud(s):
        k = max(1, sum(q >= 0.9 for q in drop(s)))
        shown = [name(t) for t in terms[:k]]
        text = " + ".join(shown if k <= 5 else [*shown[:3], "...", shown[-1]])
        total = sum(terms[:k])
        if harmonic:
            return two_lines(v, text, f"{total:.3f} pizzas", A)
        left = 2 * first - total
        return two_lines(v, text, f"{total:.4f} pizzas, still {name(left)} short of {2 * first:g}", A)
    return real(sc, b, v, rng, hud, "pizza", {"plates": plates, "pieces": pieces}, lambda s: {"drop": drop(s)},
                ("series", {"series": "harmonic" if harmonic else "geometric"}))


# ---------------- calculator: press the keys, or watch it add up the terms ----------------

def terms_of(fn, x, tol=5e-9):
    """The Taylor terms a calculation of fn(x) can add up, until they stop mattering: (power, value)."""
    k0, step = {"sin": (1, 2), "cos": (0, 2), "exp": (0, 1)}[fn]
    out = []
    for j in range(40):
        k = k0 + step * j
        term = (1 if fn == "exp" else (-1) ** j) * x ** k / math.factorial(k)
        if out and abs(term) < tol and k > abs(x):
            break
        out.append((k, term))
    return out


def s_calculator(sc, p, b, v, rng):
    fn = p.get("fn") if p.get("fn") in ("sin", "cos", "exp") else "sin"
    x = float(p.get("x", 37))
    x = round(max(0.0, min(5.0, x)), 3) if fn == "exp" else round(x % 360, 3)
    rad = x if fn == "exp" else math.radians(((x + 180) % 360) - 180)  # same angle, small enough for the terms to shrink
    answer = {"sin": math.sin, "cos": math.cos, "exp": math.exp}[fn](rad)
    deg = "" if fn == "exp" else "\u00b0"
    dur = length(b)
    ask = f"{fn}({x:g}{deg})"

    if p.get("mode") == "inside":
        ts = terms_of(fn, rad)
        show = min(len(ts), max(2, int(dur / 0.9)))
        each = dur * 0.9 / show
        name = lambda k: "1" if k == 0 else "x" if k == 1 else f"x^{k} / {math.factorial(k):,}"

        def at(s):
            i = min(show - 1, int(s / each))
            return i, min(1.0, (s - i * each) / each)

        def state(s):
            i, u = at(s)
            press = math.sin(math.pi * min(1, u / 0.35))
            sign = "\u2212" if ts[i][1] < 0 else "+"
            last = i == show - 1 and show == len(ts)
            small = f"x = {rad:.4f}" if i == 0 else f"{sign} {abs(ts[i][1]):.8f}"
            return {"keys": {} if u >= 0.7 else {"\u00d7": max(0, press)} if u < 0.35 else {sign: math.sin(math.pi * (u - 0.35) / 0.35)},
                    "small": small, "big": f"{answer if last else sum(q for _, q in ts[:i + 1]):.8f}"}

        def hud(s):
            i, _ = at(s)
            sign = "" if i == 0 else "\u2212 " if ts[i][1] < 0 else "+ "
            return two_lines(v, f"step {i + 1}: {sign}{name(ts[i][0])}", f"off by {abs(answer - sum(q for _, q in ts[:i + 1])):.8f}", A)
    else:
        keys = [fn, *f"{x:g}", "="]
        each = min(0.6, dur * 0.7 / len(keys))

        def state(s):
            i = int(s / each)
            u = s / each - i
            typed = "".join(keys[1:min(i + (u > 0.3), len(keys) - 1)])
            done = i >= len(keys) or (i == len(keys) - 1 and u > 0.3)
            return {"keys": {keys[i]: math.sin(math.pi * u)} if i < len(keys) else {}, "small": ask if done else f"{fn}({typed}" if i or u > 0.3 else "",
                    "big": f"{answer:.8f}" if done else "0"}

        def hud(s):
            return top(ask if s >= each * (len(keys) - 0.7) else "how does it know?", v, A)
    taylor = ("calculus", {"f": "exp" if fn == "exp" else "sin", "mode": "taylor"})
    return real(sc, b, v, rng, hud, "calculator", {}, state, taylor)


# ---------------- hill: a person on real ground ----------------

HALF = 11.0  # the ground is a square, this far each way


def ground(x, z):
    return 2.3 * np.exp(-((x + 1.9) ** 2 + (z + 1.3) ** 2) / 4.5) - 1.5 * np.exp(-((x - 1.7) ** 2 + (z - 1.3) ** 2) / 4.0) + 0.03 * x


def slope(x, z, e=1e-4):
    return np.array([ground(x + e, z) - ground(x - e, z), ground(x, z + e) - ground(x, z - e)]) / (2 * e)


def descent(start, rate=0.55, n=40):
    """Steps straight down the steepest slope, as gradient descent takes them."""
    out = [np.array(start, dtype=float)]
    for _ in range(n):
        g = slope(*out[-1])
        if np.linalg.norm(g) < 0.12:
            break
        out.append(out[-1] - rate * g)
    return np.array(out)


def s_hill(sc, p, b, v, rng):
    mode = p.get("mode") if p.get("mode") in ("slopes", "downhill") else "stand"
    grid = np.linspace(-HALF, HALF, 101)
    opts = {"n": 101, "half": HALF, "blindfold": bool(p.get("blindfold", mode == "downhill")),
            "heights": [round(float(ground(x, z)), 4) for z in grid for x in grid]}
    dur = length(b)
    start = (-1.0, -0.6)
    face = lambda d: math.atan2(-d[0], -d[1])
    down = -slope(*start)
    close = getattr(sc, "_hill", None)  # the camera carries on from the last hill segment
    if close is None:
        close = 0.45
    goal = {"stand": 0.45, "slopes": 1.0, "downhill": 0.15}[mode]
    sc._hill = goal
    lens = lambda s: close + (goal - close) * ease(s / min(2.0, dur * 0.5))
    still = lambda s, arrows=(): {"at": [*_on(start), face(down)], "phase": 0, "walking": 0, "arrows": list(arrows), "trail": [], "close": lens(s)}

    if mode == "slopes":
        n = 24
        dirs = [np.array([math.cos(a), math.sin(a)]) for a in np.linspace(0, 2 * math.pi, n, endpoint=False) + math.atan2(*slope(*start)[::-1])]
        rise = [float(slope(*start) @ d) for d in dirs]
        steep = max(rise)
        color = lambda r: "#3fcf7f" if r > 0.12 * steep else "#f0a33a" if r < -0.12 * steep else "#e8e6e3"
        each = dur * 0.8 / n
        seen = lambda s: min(n, int(s / each) + 1)

        def state(s):
            return still(s, [[float(d[0]), float(d[1]), r, ease((s - i * each) / 0.3), color(r)] for i, (d, r) in enumerate(zip(dirs, rise))])

        def hud(s):
            k = seen(s)
            if k == n and s > dur * 0.85:
                return two_lines(v, "one spot, a slope in every direction", f"steepest: {steep:.2f}", C, FG)
            r = rise[k - 1]
            return two_lines(v, f"slope this way: {r:+.2f}", "uphill" if color(r) == C else "level" if color(r) == "#e8e6e3" else "downhill", color(r), FG)
    elif mode == "downhill":
        path = descent(start)
        m = len(path) - 1
        hold = dur * 0.12
        each = (dur - hold * 2) / m

        def at(s):
            i = min(m - 1, max(0, int((s - hold) / each)))
            return i, ease((s - hold - i * each) / each)

        def state(s):
            i, u = at(s)
            q = path[i] + (path[i + 1] - path[i]) * u
            moving = 0 < s - hold < m * each
            # turn from one step's direction to the next over the first part of the step, the short way round
            a, z = (face(path[j + 1] - path[j]) for j in (max(0, i - 1), i))
            turn = a + ((z - a + math.pi) % (2 * math.pi) - math.pi) * ease(u / 0.3)
            return {"at": [*_on(q), turn], "phase": math.pi * (i + u), "walking": float(moving) * math.sin(math.pi * u) ** 0.5 if moving else 0.0,
                    "arrows": [], "trail": [_on(x) for x in path[:i + 1]] + ([_on(path[m])] if s - hold >= m * each else []), "close": lens(s)}

        def hud(s):
            i, u = at(s)
            k = i + (u >= 1)
            low = ground(*path[k])
            return two_lines(v, "bottom reached" if k == m else f"step {k}", f"height {low - ground(*path[m]):.2f} above the bottom" if k < m else f"{m} steps, feeling only the slope", C if k == m else FG, FG)
    else:
        state = still

        def hud(s):
            return top("how steep is it here?", v)
    return real(sc, b, v, rng, hud, "hill", opts, state, ("multivariable", {"f": "bump", "mode": "gradient" if mode == "downhill" else "partial"}))


def _on(q):
    return [float(q[0]), float(ground(*q)), float(q[1])]


# ---------------- rubber sheet: a matrix stretches a printed sheet ----------------

def kept(m):
    """Directions the matrix leaves on their own line: unit vectors, None if it leaves every direction."""
    if abs(m[0, 1]) + abs(m[1, 0]) + abs(m[0, 0] - m[1, 1]) < 1e-9:
        return None
    w, q = np.linalg.eig(m)
    if np.abs(np.imag(w)).max() > 1e-9:
        return []
    q = np.real(q).T
    return [q[0]] if abs(q[0, 0] * q[1, 1] - q[0, 1] * q[1, 0]) < 1e-6 else list(q)


def s_rubber_sheet(sc, p, b, v, rng):
    m = np.clip(np.array(p.get("matrix") or [[2, 1], [1, 2]], dtype=float), -3, 3)
    if m.shape != (2, 2):
        raise ValueError("matrix must be 2x2")
    grid, reach = 2, 1.7
    own = kept(m)
    away = lambda d: own is None or all(abs(d[0] * e[1] - d[1] * e[0]) > 0.2 for e in own)
    spread = [np.array([math.cos(a), math.sin(a)]) for a in np.arange(8) * math.pi / 4 + 0.13]
    arrows = [[*(reach * d), 0 if own is not None else 1] for d in spread if away(d)] + [[*(s * reach * e), 1] for e in own or [] for s in (1, -1)]
    corners = np.array([[x, z] for x in (-grid, grid) for z in (-grid, grid)], dtype=float)
    far = np.abs(np.vstack([corners, corners @ m.T])).max(axis=0)
    room = (4.0, 3.9) if v else (6.3, 2.05)
    size = float(min(room[0] / far[0], room[1] / far[1], 1.7 if v else 1.0))
    wide = min(1.7 * size, min(room) / grid, 1.7)  # starts closer up, so the sheet is big before it stretches
    dur = length(b)
    t0, t1 = 0.2 * dur, 0.65 * dur
    n = len(own) if own is not None else 0

    def state(s):
        k = ease((s - t0) / (t1 - t0))
        return {"m": [float(x) for x in ((1 - k) * np.eye(2) + k * m).ravel()], "glow": ease((s - t1) / 0.5),
                "size": wide + (size - wide) * k}

    def hud(s):
        nums = f"the four numbers: {m[0, 0]:g}, {m[0, 1]:g}, {m[1, 0]:g}, {m[1, 1]:g}"
        if s < t1:
            return two_lines(v, "which arrows won't turn?", nums)
        text = "no arrow turned" if own is None else ["every arrow turned", "1 direction didn't turn", "2 directions didn't turn"][n]
        return two_lines(v, text, nums, C if own is None or n else A)
    return real(sc, b, v, rng, hud, "rubber_sheet", {"y": 0.4 if v else -0.3, "arrows": [[float(x) for x in a] for a in arrows], "grid": grid},
                state, ("linear_algebra", {"mode": "eigen", "matrix": m.tolist()}))


# ---------------- pin board: a string pulled through real pins, again and again ----------------

def s_pin_board(sc, p, b, v, rng):
    n = max(3, min(int(p.get("n") or 30), 80))
    a, k, noise = float(p.get("intercept", 2)), float(p.get("slope", 1.5)), abs(float(p.get("noise", 2)))
    dur = length(b)
    m = max(1, min(int(p.get("samples") or 1), 12, max(1, int(dur / 1.1))))
    own = np.random.default_rng(11)  # the same board in every segment of a video
    xs = own.uniform(0, 10, (12, n))
    ys = a + k * xs + own.normal(0, 1, (12, n)) * noise
    fits = [np.polyfit(x, y, 1) for x, y in zip(xs, ys)]
    lo, hi = float(ys.min()), float(ys.max())
    w, h = (6.6, 6.2) if v else (8.6, 3.5)
    X = lambda x: (x / 10 - 0.5) * w * 0.94
    Y = lambda y: ((y - lo) / (hi - lo or 1) - 0.5) * h * 0.92
    each = dur / m
    drop, pull = 0.45, 0.8  # shares of a round: pins in place, then the string is tight

    def when(s):
        i = min(m - 1, int(s / each))
        return i, (s - i * each) / each

    def cord(i, k=1.0):
        s_, c = fits[i]
        mid, half = 5, 5 * k
        return [float(q) for x in (mid - half, mid + half) for q in (X(x), Y(c + s_ * x))]

    def state(s):
        i, u = when(s)
        pins = []
        for j in range(n):
            t = ease((u / drop - 0.5 * j / n) / 0.5)
            x0, y0 = (X(xs[i - 1][j]), Y(ys[i - 1][j])) if i else (X(xs[0][j]), Y(ys[0][j]))
            pins.append([float(x0 + (X(xs[i][j]) - x0) * t), float(y0 + (Y(ys[i][j]) - y0) * t), 1.0 if i else float(t)])
        strings = [[*cord(q), 0] for q in range(i)]
        tight = ease((u - drop) / (pull - drop))
        return {"pins": pins, "strings": strings + ([[*cord(i, tight), 1]] if tight > 0 else [])}

    def hud(s):
        i, u = when(s)
        done = [fits[q][0] for q in range(i + (u >= pull))]
        new = "" if m == 1 else f"sample {i + 1}: "
        sub = f"slopes so far: {min(done):.2f} to {max(done):.2f}" if len(done) > 1 else ""
        return two_lines(v, f"{new}slope {done[-1]:.2f}" if u >= pull else f"{new}{n} new points" if i else f"{new}{n} points", sub, C if u >= pull else FG)
    opts = {"w": w, "h": h, "y": 0.5 if v else -0.3, "n": n, "strings": m,
            "xlabel": str(p.get("xlabel") or "x"), "ylabel": str(p.get("ylabel") or "y")}
    return real(sc, b, v, rng, hud, "pin_board", opts, state,
                ("regression", {q: p[q] for q in ("n", "slope", "intercept", "noise", "xlabel", "ylabel") if q in p}))


# ---------------- custom: drawn for this video ----------------

def s_custom(sc, p, b, v, rng):
    dur = length(b)
    act = str(p["act"])
    title = str(p.get("title") or "")
    state = lambda s: {"act": act, "u": min(1.0, max(0.0, s / dur)), "s": float(s)}
    return real(sc, b, v, rng, lambda s: top(title, v) if title else VGroup(), "custom", {"code": p["code"]}, state,
                ("text", {"lines": [title or act]}))


PROPS = {"dial": s_dial, "pizza": s_pizza, "calculator": s_calculator, "hill": s_hill, "rubber_sheet": s_rubber_sheet,
         "pin_board": s_pin_board, "custom": s_custom}
LIFE.update(PROPS)


if __name__ == "__main__":  # python -m pipeline.props
    from .scenes import CATALOG, SCENES
    assert all(k in SCENES and k in CATALOG for k in PROPS)
    pieces, plates = slices([1, 1 / 2, 1 / 3, 1 / 4])
    assert plates == 3 and abs(sum(z - a for _, _, a, z in pieces) - 25 / 12) < 1e-9 and all(0 <= a < z <= 1 + 1e-9 for _, _, a, z in pieces)
    assert slices([1 / 2 ** k for k in range(9)])[1] == 2
    for fn, f, x in (("sin", math.sin, math.pi), ("cos", math.cos, -3.0), ("exp", math.exp, 5.0)):
        assert abs(sum(t for _, t in terms_of(fn, x)) - f(x)) < 1e-7
    walk = [ground(*q) for q in descent((-1.0, -0.6))]
    assert all(z < a for a, z in zip(walk, walk[1:])) and np.linalg.norm(slope(*descent((-1.0, -0.6))[-1])) < 0.12
    assert len(kept(np.array([[2.0, 1], [1, 2]]))) == 2 and kept(np.array([[0.0, -1], [1, 0]])) == [] and len(kept(np.array([[1.0, 1], [0, 1]]))) == 1
    assert kept(2 * np.eye(2)) is None
    print("ok")
