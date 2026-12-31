"""Real-life scenes: the actual thing the video talks about (a glass bridge, a crowd, coins, dice, loot
boxes), animated instead of charted. Results are simulated or computed here, never taken from the script.

Each scene is a function of time, draw(s) -> VGroup, played by film(). When it ends its shapes stay on screen
(leave) and the next scene or chart grows out of them (enter), so there is no cut in between."""
import functools
import math

import numpy as np
from manim import (DOWN, LEFT, RIGHT, UP, Circle, Dot, Ellipse, FadeIn, FadeOut, Line, Polygon, ReplacementTransform,
                   RoundedRectangle, Square, Star, ValueTracker, VGroup, VMobject, always_redraw,
                   interpolate_color, ManimColor, rate_functions)

from .manim_render import A, B, BG, C, FG, FLOWS, L_TOP, MUTED, OUT, T, V_TOP
from .stage3d import backdrop

GLASS, SUIT, SKIN = "#8fd3ff", "#2fa58c", "#e9c9a8"


@functools.lru_cache(512)
def _text(s, size, color):
    return T(s, size, color)


def label(s, size=34, color=FG):
    return _text(str(s), size, color).copy()  # cached: these are redrawn every frame


def top(s, v, color=FG, size=36):
    m = label(s, size, color)
    m.scale_to_fit_width(min(m.width, 8.2 if v else 12))
    return m.move_to(UP * ((7.9 - V_TOP) if v else (3.9 - L_TOP)))


def ease(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


# ---------------- playing a scene, and flowing from one into the next ----------------

def hero_in(sc):
    h = getattr(sc, "_hero", None)
    return h if h is not None and h in sc.mobjects else None


def enter(sc, target, default=None):
    """The animation that brings `target` in: grown out of the shapes the last scene left, else `default`."""
    h, sc._hero = hero_in(sc), None
    return ReplacementTransform(h, target) if h is not None else default


def leave(sc, *mobs):
    """Offer these shapes to the next scene to grow out of (render() fades them if it can't use them)."""
    parts = [p for m in mobs for p in m.family_members_with_points()]
    for m in mobs:
        m.clear_updaters()
        sc.remove(m)
    sc._hero = VGroup(*parts)
    sc.add(sc._hero)


def film(sc, draw, b, hud=None, stage=None):
    """Play draw(s) for s in 0..duration after flowing in from the previous scene. hud(s): text, never morphed.
    stage: (kind, opts, state) draws the scene in 3D instead, state(s) being what stage.js needs to know; draw then
    only supplies the flat shapes that a chart before or after it morphs from or into."""
    t = min(0.8, b * 0.25)
    dur = max(0.1, b - t)
    raw = draw

    def draw(s):  # exactly flat: the 3D camera sorts by depth, and rounding from rotations would shuffle layers
        g = raw(s)
        for m in g.family_members_with_points():
            m.points[:, 2] = 0
        return g
    core = lambda g: getattr(g, "core", g)  # without debris, so the same scene lines up shape by shape
    words = hud(0.0) if hud else VGroup()
    clock = ValueTracker(0)
    over = always_redraw(lambda: hud(clock.get_value()) if hud else VGroup())
    run = lambda to, *more: sc.play(clock.animate(run_time=to - clock.get_value(), rate_func=rate_functions.linear).set_value(to), *more)
    back = backdrop(sc) if stage else None
    if back:
        kind, opts, state = stage
        swap = min(0.4, dur * 0.25)  # flat shapes and 3D trade places over this long
        morphs = kind in ("crowd", "coins", "dice", "loot_boxes")  # flat and 3D line up; the others just dissolve
        hero = hero_in(sc)
        # bars turn into figures cleanly; a curve would only tangle
        from_chart = morphs and hero is not None and any(m.get_fill_opacity() > 0 for m in hero.family_members_with_points())
        gone = [FadeOut(hero)] if hero is not None and not from_chart else []
        back.show(kind, opts, lambda s: state(min(dur, max(0.0, s - t))), *((swap, t) if from_chart else (t, 0)))
        flat = core(draw(0.0)) if from_chart else VGroup()
        sc.play(*([enter(sc, flat)] if from_chart else gone), FadeIn(words), run_time=t)
        sc.remove(words)
        sc.add(over)
        if from_chart:
            run(swap, FadeOut(flat, run_time=swap))
        nxt = getattr(sc, "_next_kind", None)
        if nxt in LIFE:  # stays up; the next scene dissolves from it
            run(dur)
        elif nxt in FLOWS and morphs:
            run(dur - swap)
            flat = core(draw(dur))
            back.hide(swap)
            run(dur, FadeIn(flat, run_time=swap))
            leave(sc, flat)
            sc.add(over)
        else:
            run(dur)
            back.hide(OUT)
        return b
    first = core(draw(0.0))
    sc.play(enter(sc, first, FadeIn(first)), FadeIn(words), run_time=t)
    sc.remove(first, words)
    world = always_redraw(lambda: draw(clock.get_value()))
    sc.add(world, over)
    run(dur)
    world.clear_updaters()
    sc.remove(world)
    leave(sc, core(draw(dur)))
    sc.add(over)  # keep the text above the shapes
    return b


# ---------------- glass bridge ----------------

def person_shapes(x, y, h, color=SUIT, jump=0.0, op=1.0, turn=0.0):
    """A player seen from behind: feet at (x, y), h tall. jump 0..1 lifts the arms and tucks the legs."""
    if h < 1e-3 or op <= 0:
        op, h = 0, max(h, 1e-3)
    q = lambda a, c: np.array([x + a * h, y + c * h, 0])
    w = max(0.5, 11 * h)
    kw = dict(color=color, stroke_width=w, stroke_opacity=op)
    leg = 0.03 + 0.05 * jump
    arm = 0.40 + 0.28 * jump
    g = VGroup(Line(q(-0.06, 0.42), q(-0.07 - leg, 0.05 * jump + 0.03), **kw),
               Line(q(0.06, 0.42), q(0.07 + leg, 0.12 * jump + 0.03), **kw),
               Line(q(-0.12, 0.70), q(-0.24, arm), **kw), Line(q(0.12, 0.70), q(0.24, arm), **kw),
               RoundedRectangle(width=0.30 * h, height=0.38 * h, corner_radius=0.08 * h, fill_color=color,
                                fill_opacity=op, stroke_width=0).move_to(q(0, 0.57)),
               Circle(radius=0.105 * h, fill_color=SKIN, fill_opacity=op, stroke_width=0).move_to(q(0, 0.88)))
    return g.rotate(turn, about_point=q(0, 0.5)) if turn else g


class Bridge:
    """Pairs of panes seen in perspective. A camera is (z, height, horizon on screen, focal length)."""

    def __init__(self, steps, v):
        self.n, self.v, self.facts = steps, v, False
        self.safe = np.random.default_rng(18).choice([-1, 1], steps)  # same bridge in every segment of a video
        self.shard = np.random.default_rng(3).uniform(-1, 1, (9, 3))

    def stage(self, draw, marks=False):
        """What film() needs to play draw() in 3D."""
        def state(s):
            self.facts = True
            try:
                return {**draw(s), "marks": int(marks)}
            finally:
                self.facts = False
        return "glass_bridge", {"steps": self.n}, state

    def follow(self, z):  # just behind a player standing on step z
        return (z - 4.0, 3.3, 4.3, 9.0) if self.v else (z - 4.0, 2.3, 2.1, 7.0)

    def overview(self):
        k = self.n / 18
        return (-4.6 * k, 8.0 * k, 6.7, 9.0) if self.v else (-5.0 * k, 4.05 * k, 3.13, 7.2)

    def at(self, cam, x, y, z):
        d = max(0.35, z - cam[0])
        return np.array([cam[3] * x / d, cam[2] + cam[3] * (y - cam[1]) / d, 0])

    def draw(self, cam, glow=None, broken=None, player=None):
        """Returns what to draw; its .core holds only the permanent shapes, always the same number in the same
        order, so any two views can morph. glow: {(step, side): (color, 0..1)}; broken: {(step, side): seconds since it broke};
        player: dict(x, y, z, jump, op, turn)."""
        glow, broken, p = glow or {}, broken or {}, player or {}
        if self.facts:  # the 3D stage draws it: only say what is where
            name = lambda key: f"{key[0]},{key[1]}"
            return {"cam": {"z": cam[0] + 4, "over": int(cam == self.overview())},
                    "glow": {name(k): c for k, c in glow.items()}, "broken": {name(k): float(c) for k, c in broken.items()},
                    "p": {k: float(c) for k, c in {**dict(x=0, y=0, z=0, u=0, dir=0, jump=0, turn=0, look=0, op=1), **p}.items()}}
        far = self.n + 0.6
        g, shown = VGroup(), []
        z = p.get("z", 0.0)
        feet = self.at(cam, p.get("x", 0), p.get("y", 0), z)
        man = person_shapes(feet[0], feet[1], 1.25 * cam[3] / max(0.35, z - cam[0]), jump=p.get("jump", 0),
                            op=p.get("op", 1), turn=p.get("turn", 0))
        below = p.get("y", 0) < 0  # someone falling is hidden by the panes in front of them
        near = max(cam[0] + 0.6, 0.45)
        for x in (-1.42, -0.12, 0.12, 1.42):  # steel beams
            g.add(Line(self.at(cam, x, 0, near), self.at(cam, x, 0, far), color=MUTED, stroke_width=2.5, stroke_opacity=0.7))
        for z0, z1 in ((max(cam[0] + 0.5, -1.6), 0.45), (far, far + 1.6)):  # start and finish platforms
            z0 = min(z0, z1 - 1e-3)
            g.add(Polygon(*[self.at(cam, x, 0, z) for x, z in ((-1.7, z0), (1.7, z0), (1.7, z1), (-1.7, z1))],
                          color=A, fill_color="#1f1810", fill_opacity=0.9, stroke_width=1.5))
        shown += list(g)
        for i in range(self.n, 0, -1):  # far to near
            k0 = len(g)
            for side in (-1, 1):
                d = i - 0.4 - cam[0]
                vis = ease((d - 0.8) / 0.8)
                col, k = glow.get((i, side), (GLASS, 0.0))
                since = broken.get((i, side))
                a, c = (0.24 + 0.55 * k, 0.9) if since is None else (0.0, 0.22)
                x0, x1 = side * 0.77 - 0.52, side * 0.77 + 0.52
                corners = [(x0, i - 0.38), (x1, i - 0.38), (x1, i + 0.38), (x0, i + 0.38)]
                g.add(Polygon(*[self.at(cam, x, 0, z) for x, z in corners], fill_color=col, fill_opacity=a * vis,
                              color=interpolate_color(ManimColor(GLASS), ManimColor(col), k), stroke_opacity=c * vis,
                              stroke_width=min(3.0, 12 / max(d, 1))))
                if since is not None and since < 1.1:
                    for r in self.shard:
                        cx, cz = side * 0.77 + 0.4 * r[0] * (1 + since), i + 0.3 * r[1]
                        cy, s, th = 0.25 * since - 3.2 * since ** 2, 0.13 + 0.07 * r[2], 5 * r[0] * since
                        tri = [(cx + s * math.cos(th + q), cy + s * math.sin(th + q)) for q in (0, 2.2, 4.0)]
                        shown.append(Polygon(*[self.at(cam, tx, ty, cz) for tx, ty in tri], color=FG, stroke_width=1,
                                           fill_color=GLASS, fill_opacity=0.7 * (1 - since / 1.1), stroke_opacity=1 - since / 1.1))
                bulb = self.at(cam, side * 1.42, 0.05, i)
                g.add(Dot(bulb, radius=min(0.07, 0.25 / max(d, 1)), color=A, fill_opacity=0.9 * vis))
            shown += list(g[k0:])
            if below and i == round(z):
                shown += list(man)
        g.add(*man)
        out = VGroup(*shown, *([] if below else man))
        out.core = g
        return out


def hop(a, b, t):
    """Player between two (x, z) spots, t in 0..1."""
    k = ease(t)
    up = 4 * t * (1 - t) if 0 < t < 1 else 0
    return dict(x=a[0] + (b[0] - a[0]) * k, z=a[1] + (b[1] - a[1]) * k, y=0.45 * up, jump=up, u=t, dir=np.sign(b[0] - a[0]))


def falling(spot, s):
    return dict(x=spot[0], z=spot[1], y=-3.4 * s * s, jump=1, op=max(0, 1 - s / 0.9), turn=1.6 * s)


def s_glass_bridge(sc, p, b, v, rng):
    n = max(2, min(int(p.get("steps", 18)), 24))
    br = Bridge(n, v)
    mode = p.get("mode", "choose")
    spot = lambda i, side: (0.77 * side, float(i)) if i else (0.0, 0.0)
    path = [spot(0, 0)] + [spot(i + 1, br.safe[i]) for i in range(n)] + [(0.0, n + 1.2)]
    dur = b - min(0.8, b * 0.25)

    if mode == "paths":
        grow, r = dur * 0.5, np.random.default_rng(5)
        flick = [r.choice([-1, 1], n) for _ in range(200)]

        def draw(s):
            if s < grow:
                k = s / grow * n
                return br.draw(br.overview(), {(i, q): (A, ease(k - i + 1)) for i in range(1, n + 1) for q in (-1, 1)})
            t = (s - grow) / max(1e-6, dur - grow)
            done = t > 0.6
            route = br.safe if done else flick[int((s - grow) / 0.12) % 200]
            return br.draw(br.overview(), {(i + 1, q): (C if done else A, 1.0) for i, q in enumerate(route)})

        def hud(s):
            if s < grow:
                k = max(1, min(n, int(s / grow * n) + 1))
                return top(f"{k} step{'s' * (k > 1)}: {2 ** k:,} routes", v)
            if (s - grow) / max(1e-6, dur - grow) > 0.6:
                return top(f"only 1 of {2 ** n:,} is safe", v, C)
            return top(f"{n} steps: {2 ** n:,} routes", v)
        return film(sc, draw, b, hud, br.stage(draw))

    if mode == "team":
        m = max(2, min(int(p.get("players", 16)), 30))
        first_try = rng.random(n) < 0.5  # does the first player to face each step guess right?
        # moves: (seconds, kind, step). Each new player runs the known panes, then guesses at the frontier.
        moves, who, step = [], 0, 0
        while who < m and step < n:
            if step:
                moves.append((0.25 + 0.035 * step, "run", step, who))
            while step < n and who < m:
                step += 1
                if first_try[step - 1]:
                    moves.append((0.45, "ok", step, who))
                else:
                    moves.append((0.95, "fall", step, who))
                    who += 1
                    break
        crossed = step == n and who < m  # the last step may cost a player, but it is solved for the next one
        if crossed:
            moves.append((0.9, "run", n + 1, who))
        scale = dur * 0.9 / sum(x[0] for x in moves)
        times = np.cumsum([0] + [x[0] * scale for x in moves])

        def state(s):
            i = min(len(moves) - 1, int(np.searchsorted(times, s, side="right")) - 1)
            return i, min(1.0, (s - times[i]) / (times[i + 1] - times[i]))

        def draw(s):
            i, t = state(s)
            known = {}
            broken = {}
            for j, (_, kind, st, _w) in enumerate(moves[:i + 1]):
                if kind == "fall" and (j < i or t > 0.35):
                    broken[(st, -br.safe[st - 1])] = (s - times[j] - 0.35 * moves[j][0] * scale)
                if kind != "run" and (j < i or t > 0.35):
                    known[(st, br.safe[st - 1])] = (C, 0.75)
            _, kind, st, _w = moves[i]
            if kind == "run":
                k = t * (st if st <= n else n + 1)
                a = min(int(k), len(path) - 2)
                pl = hop(path[a], path[a + 1], k - a)
                pl["y"] *= 0.4
            elif kind == "ok":
                pl = hop(path[st - 1], path[st], t / 0.7 if t < 0.7 else 1)
            else:
                bad = spot(st, -br.safe[st - 1])
                pl = hop(path[st - 1], bad, t / 0.35) if t < 0.35 else falling(bad, (t - 0.35) / 0.65 * 0.95)
            return br.draw(br.overview(), known, broken, pl)

        def hud(s):
            i, t = state(s)
            lost = sum(k == "fall" for _, k, _, _ in moves[:i]) + (moves[i][1] == "fall" and t > 0.35)
            row = VGroup(*[person_shapes(0, 0, 0.5, color=SUIT if q >= lost else "#3b3f49") for q in range(m)])
            row.arrange(RIGHT, buff=0.12 if v else 0.16)
            msg = f"{m - lost} of {m} players left"
            if crossed and i == len(moves) - 1:
                msg = f"{m - lost} of {m} players make it"
            t_ = top(msg, v, C if crossed and i == len(moves) - 1 else FG)
            row.scale_to_fit_width(min(row.width, 8.0 if v else 9)).next_to(t_, DOWN, buff=0.2)
            return VGroup(t_, row)
        return film(sc, draw, b, hud, br.stage(draw))

    if mode == "cross":
        k = n if p.get("safe_steps") is None else max(0, min(int(p["safe_steps"]), n))
        falls = k < n
        hold = 0.25 * dur if falls else 0.15 * dur
        each = min(0.95, (dur - hold) / (k + 1))
        slack = dur - hold - each * (k + 1)  # stand and hesitate before the first jump

        def draw(s):
            t = max(0, s - slack * 0.6) / each
            i = int(t)
            lit = {(q, br.safe[q - 1]): (C, 0.7) for q in range(1, min(i, k) + 1)}
            if i < k:
                pl = hop(path[i], path[i + 1], min(1, (t - i) / 0.75))
                return br.draw(br.follow(pl["z"]), lit, None, pl)
            if not falls:
                pl = hop(path[k], path[k + 1], min(1, t - k))
                return br.draw(br.follow(pl["z"]), lit, None, pl)
            bad = spot(k + 1, -br.safe[k])
            u = (t - k) / 0.75
            cam = br.follow(path[k][1] + (bad[1] - path[k][1]) * ease(u))
            if u < 1:
                return br.draw(cam, lit, None, hop(path[k], bad, u))
            since = (u - 1) * 0.75 * each
            return br.draw(cam, lit, {(k + 1, -br.safe[k]): since}, falling(bad, since))

        def hud(s):
            t = max(0, s - slack * 0.6) / each
            i = min(int(t + 0.25), k)
            if falls and t > k + 0.75:
                return top(f"step {k + 1}: wrong pane", v, A)
            if i == 0:
                return top(f"{n} steps to go", v)
            return top(f"{i} right in a row: 1 in {2 ** i:,}", v, C if i == n else FG)
        return film(sc, draw, b, hud, br.stage(draw))

    # choose: standing in front of the first pair, which one holds?
    def draw(s):
        k = 0.5 - 0.5 * math.cos(s * 3.2)
        cam = br.follow(0.35 * ease(s / dur))
        pl = dict(x=0.10 * math.sin(s * 1.6), z=0.0)
        return br.draw(cam, {(1, -1): (A, 0.8 * k), (1, 1): (A, 0.8 * (1 - k))}, None, pl)

    def hud(s):
        if backdrop(sc):  # they stand on the panes in 3D
            return top("one pane holds, one breaks", v)
        cam = br.follow(0.35 * ease(s / dur))
        marks = VGroup(*[label("?", 60 if v else 54, FG).move_to(br.at(cam, q * 0.77, 0.12, 1)) for q in (-1, 1)])
        return VGroup(top("one pane holds, one breaks", v), marks)
    return film(sc, draw, b, hud, br.stage(draw, marks=True))


# ---------------- crowd: people, emails or boxes that sort themselves into groups ----------------

def icon_shape(kind, size, color):
    """One single-path icon, so hundreds stay fast and morph cleanly into bars."""
    m = VMobject(fill_color=color, fill_opacity=1, stroke_width=0)
    if kind == "email":
        parts = [Polygon([-.5, .34, 0], [.5, .34, 0], [0, -.02, 0]),
                 Polygon([-.5, .24, 0], [0, -.12, 0], [.5, .24, 0], [.5, -.34, 0], [-.5, -.34, 0])]
    elif kind == "box":
        parts = [Polygon([-.4, .12, 0], [.4, .12, 0], [.4, -.4, 0], [-.4, -.4, 0]),
                 Polygon([-.46, .36, 0], [.46, .36, 0], [.46, .18, 0], [-.46, .18, 0])]
    else:
        parts = [Circle(radius=0.17).shift(UP * 0.33),
                 RoundedRectangle(width=0.52, height=0.6, corner_radius=0.2).shift(DOWN * 0.2)]
    for q in parts:
        m.append_points(q.points)
    return m.scale(size, about_point=np.zeros(3))


def blocks(counts, w, h):
    """Side-by-side grids, one per group, sharing one cell size. Returns cell size and per-group (centre x, points)."""
    gap = 0.8
    for cell in np.arange(1.2, 0.08, -0.02):
        rows = max(1, int(h / cell))
        cols = [math.ceil(c / rows) for c in counts]
        if sum(cols) * cell + gap * (len(counts) - 1) <= w:
            break
    x, out = -(sum(cols) * cell + gap * (len(counts) - 1)) / 2, []
    for c, k in zip(counts, cols):
        pts = [np.array([x + (i // rows + 0.5) * cell, -h / 2 + (i % rows + 0.5) * cell, 0]) for i in range(c)]
        out.append((x + k * cell / 2, pts))
        x += k * cell + gap
    return cell, out


def s_crowd(sc, p, b, v, rng):
    groups = [(str(g.get("label", "")), max(0, int(round(float(g["count"]))))) for g in p["groups"]][:4]
    total = sum(c for _, c in groups)
    each = max(1, math.ceil(total / 300))  # one figure per person up to 300, then one per 2, 5, 10...
    each = next(k * 10 ** e for e in range(12) for k in (1, 2, 5) if k * 10 ** e >= each)
    # largest-remainder rounding would hide it if a group is too small to show, so every non-empty group keeps one
    counts = [max(1, round(c / each)) if c else 0 for _, c in groups]
    kind = p.get("icon", "person")
    cols = [A, B, C, "#6f8fb3"] if len(groups) > 1 else [A]
    N = sum(counts)
    w, h = (7.6, 6.0) if v else (12.0, 3.9)
    mid = UP * (0.2 if v else -0.25)
    cell, sorted_ = blocks(counts, w, h - 0.7)
    aspect = w / h
    ncol = max(1, math.ceil(math.sqrt(N * aspect)))
    c0 = min(w / ncol, h / math.ceil(N / ncol), 1.2)
    nrow = math.ceil(N / ncol)
    mixed = [np.array([(i % ncol - (ncol - 1) / 2) * c0, ((nrow - 1) / 2 - i // ncol) * c0, 0]) for i in range(N)]
    if len(groups) == 1:  # nothing to sort: they just stand there
        mixed, c0 = [q for _, pts in sorted_ for q in pts], cell
    order = np.arange(N) if len(groups) == 1 else rng.permutation(N)  # groups start scattered through the crowd
    who = [g for g, c in enumerate(counts) for _ in range(c)]
    goal = [q for _, pts in sorted_ for q in pts]
    base = icon_shape(kind, 1.0, FG)
    dur = b - min(0.8, b * 0.25)
    delay = rng.uniform(0, 0.35, N)
    t1, t2 = 0.22 * dur, 0.45 * dur  # colours show, then everyone walks to their group
    walk = max(0.3, 0.35 * dur)

    def figures(s):  # position, size, colour, is it walking
        tint = ease((s - t1) / max(0.2, t2 - t1))
        shade = [interpolate_color(ManimColor(MUTED), ManimColor(c), tint) for c in cols]
        for i in range(N):
            k = ease((s - t2) / walk * 1.35 - delay[i])
            a, z = mixed[order[i]], goal[i]
            pos = a + (z - a) * k + UP * 0.06 * abs(math.sin(9 * k)) * (0 < k < 1)
            yield pos + mid, 0.82 * (c0 + (cell - c0) * k), shade[who[i]], 0 < k < 1

    def draw(s):
        return VGroup(*[base.copy().scale(size, about_point=np.zeros(3)).shift(pos).set_fill(col, 1)
                        for pos, size, col, _ in figures(s)])

    def state(s):
        return {"items": [[float(q[0]), float(q[1]), float(size), col.to_hex(), int(go)] for q, size, col, go in figures(s)]}

    note = f"   (1 figure = {each:,})" if each > 1 else ""

    def hud(s):
        g = VGroup(top(p.get("title") or f"{total:,} in total", v), VGroup())
        if note:
            g[1].add(label(note.strip(), 22, MUTED).next_to(g[0], DOWN, buff=0.12))
        k = ease((s - t2 - walk * 0.7) / 0.4)
        if k > 0:
            room = w / max(1, len(groups)) * 0.98
            for (name, c), (x, pts), col in zip(groups, sorted_, cols):
                t_ = VGroup(label(f"{c:,}", 36, col), label(name, 26, FG)).arrange(DOWN, buff=0.1)
                t_.scale_to_fit_width(min(t_.width, room))
                g[1].add(t_.move_to([x, mid[1] - h / 2 - 0.15, 0]).fade(1 - k))
        # neighbours of a tiny group: push labels apart so they never overlap
        labs = g[1][1:] if note else g[1]
        for a, z in zip(labs, labs[1:]):
            over = a.get_right()[0] + 0.25 - z.get_left()[0]
            if over > 0:
                a.shift(LEFT * over / 2)
                z.shift(RIGHT * over / 2)
        edge = 4.3 if v else 6.9  # that push can move the outer ones off the frame
        for a in reversed(labs):
            a.shift(LEFT * max(0, a.get_right()[0] - edge))
            edge = a.get_left()[0] - 0.25
        return g
    return film(sc, draw, b, hud, ("crowd", {"icon": kind, "n": N}, state))


# ---------------- coins, dice, loot boxes ----------------

def s_coins(sc, p, b, v, rng):
    prob = min(1.0, max(0.0, float(p.get("p", 0.5))))
    start = [c for c in str(p.get("first", "")).upper() if c in "HT"]  # a given streak ("after five heads...")
    n = max(len(start) + 1, min(int(p.get("flips", 10)), 30))
    res = start + ["H" if x else "T" for x in rng.random(n - len(start)) < prob]
    ncol = min(n, 5 if v else 10)
    rows = math.ceil(n / ncol)
    cell = min((8.0 if v else 12.5) / ncol, (6.0 if v else 3.8) / rows, 1.7)
    R = cell * 0.41
    spots = [np.array([(i % ncol - (ncol - 1) / 2) * cell, ((rows - 1) / 2 - i // ncol) * cell - (0 if v else 0.3), 0]) for i in range(n)]
    dur = b - min(0.8, b * 0.25)
    gap = dur * 0.8 / n
    air = min(1.0, max(0.45, gap * 1.6))

    def fly(i, t):  # how high above its spot
        return 4 * t * (1 - t) * (min(1.6, cell * 1.3) if i < ncol else cell * 0.3)

    def state(s):
        items = []
        for i, (q, r) in enumerate(zip(spots, res)):
            t = min(1, max(0, (s - i * gap) / air))
            items.append([q[0], q[1], R, math.pi * 6 * (1 - ease(t)) + math.pi * (r == "T"), fly(i, t), int(t > 0)])
        return {"items": items}

    def draw(s):
        g = VGroup()
        for i, (q, r) in enumerate(zip(spots, res)):
            t = (s - i * gap) / air
            heads = r == "H"
            if t <= 0:  # waiting: a faint outline
                g.add(Ellipse(width=2 * R, height=2 * R, color=MUTED, stroke_width=1.5, stroke_opacity=0.5, fill_opacity=0))
                g[-1].move_to(q)
                continue
            t = min(1, t)
            c = math.cos(math.pi * 2 * 3 * (1 - ease(t)))  # spins to a stop face up
            face = heads if c >= 0 else not heads
            m = Ellipse(width=2 * R, height=max(0.06, 2 * R * abs(c)), color=FG, stroke_width=2,
                        fill_color=A if face else B, fill_opacity=1)
            g.add(m.move_to(q + UP * fly(i, t)))
        return g

    def hud(s):
        done = [i for i in range(n) if (s - i * gap) / air >= 1]
        h = sum(res[i] == "H" for i in done)
        g = VGroup(top(f"{h} heads, {len(done) - h} tails", v))
        for i in done if not backdrop(sc) else ():  # 3D coins carry their own letters
            g.add(label(res[i], 40, BG).scale_to_fit_height(R * 0.8).move_to(spots[i]))
        return g
    return film(sc, draw, b, hud, ("coins", {"n": n}, state))


PIPS = {1: [(0, 0)], 2: [(-1, 1), (1, -1)], 3: [(-1, 1), (0, 0), (1, -1)], 4: [(-1, 1), (1, 1), (-1, -1), (1, -1)],
        5: [(-1, 1), (1, 1), (0, 0), (-1, -1), (1, -1)], 6: [(-1, 1), (1, 1), (-1, 0), (1, 0), (-1, -1), (1, -1)]}


def s_dice(sc, p, b, v, rng):
    d = max(1, min(int(p.get("dice", 2)), 12))
    dur = b - min(0.8, b * 0.25)
    rolls = max(1, min(int(p.get("rolls", 3)), 8, max(1, int(dur / 0.9))))
    vals = rng.integers(1, 7, (rolls, d))
    spin = rng.integers(1, 7, (rolls, d, 12))
    ncol = min(d, 4 if v else 6)
    rows = math.ceil(d / ncol)
    cell = min((7.6 if v else 11) / ncol, (5.4 if v else 3.6) / rows, 2.2)
    S = cell * 0.68
    spots = [np.array([(i % ncol - (min(ncol, d - i // ncol * ncol) - 1) / 2) * cell, ((rows - 1) / 2 - i // ncol) * cell + (0.3 if v else -0.1), 0])
             for i in range(d)]
    each = dur / rolls
    roll = min(each * 0.65, 1.2)  # how long one die tumbles
    settle = max(roll, each * 0.75) if d > 1 else roll  # they go one after another, so a long line doesn't end on a still picture

    def turn(s, i):  # 0..1: how far die i is through this roll
        t = s - int(min(rolls - 1, s // each)) * each
        return min(1.0, max(0.0, (t - (settle - roll * 0.85) * i / d) / (roll * 0.85)))

    def lift(u):
        return abs(math.cos(u * math.pi * 1.5)) * (1 - u) * cell * 0.9

    def state(s):
        r = min(rolls - 1, int(s / each))
        items = []
        for i, q in enumerate(spots):
            u = turn(s, i)
            up = lift(u) * min(1, u / 0.12)  # leaves the table instead of starting in the air
            items.append([q[0], q[1], S, int(vals[r, i]), int(vals[r - 1, i] if r else spin[0, i, 0]), ease(u), up])
        return {"items": [[float(x) for x in it] for it in items]}

    def draw(s):
        r = min(rolls - 1, int(s / each))
        g = VGroup()
        for i, q in enumerate(spots):
            u = turn(s, i)
            val = vals[r, i] if u > 0.8 or (r == 0 and s == 0) else spin[r, i, int(u * 14) % 12]
            die = VGroup(RoundedRectangle(width=S, height=S, corner_radius=S * 0.16, color=FG, stroke_width=2,
                                          fill_color=FG, fill_opacity=1),
                         *[Dot([a * S * 0.27, c * S * 0.27, 0], radius=S * 0.09, color=BG) for a, c in PIPS[int(val)]])
            g.add(die.rotate((1 - ease(u)) * 5 * (1 if i % 2 else -1) if s > 0 else 0).move_to(q + UP * (lift(u) if s > 0 else 0)))
        return g

    def hud(s):
        r = min(rolls - 1, int(s / each))
        landed = s - r * each > settle
        done = [int(x.sum()) for x in vals[:r + landed]]
        g = VGroup(top(f"total: {done[-1]}" if landed else f"rolling {d} dice" if d > 1 else "rolling a die", v, A if landed else FG))
        if done and rolls > 1:
            g.add(label("so far: " + ",  ".join(map(str, done)), 28, MUTED).move_to(DOWN * (3.6 if v else 2.35)))
        return g
    return film(sc, draw, b, hud, ("dice", {"n": d}, state))


def s_loot_boxes(sc, p, b, v, rng):
    prob = min(1.0, max(1e-6, float(p.get("p", 0.01))))
    n = max(1, min(int(p.get("tries", 100)), 200))
    win = rng.random(n) < prob
    w, h = (7.8, 6.2) if v else (12.4, 4.4)
    ncol = max(1, math.ceil(math.sqrt(n * w / h)))
    rows = math.ceil(n / ncol)
    cell = min(w / ncol, h / rows, 1.6)
    spots = [np.array([(i % ncol - (ncol - 1) / 2) * cell, ((rows - 1) / 2 - i // ncol) * cell - (0 if v else 0.45), 0]) for i in range(n)]
    dur = b - min(0.8, b * 0.25)
    run = dur * 0.85
    when = run * np.arange(1, n + 1) / n
    S = cell * 0.7
    opened = lambda i, s: ease((s - when[i] + 0.25) / 0.25)

    def state(s):
        return {"items": [[float(q[0]), float(q[1]), float(S), float(opened(i, s)), int(win[i])] for i, q in enumerate(spots)]}

    def draw(s):
        g = VGroup()
        for i, q in enumerate(spots):
            t = opened(i, s)
            col = interpolate_color(ManimColor(A), ManimColor("#2a2e38"), t if not win[i] else 0)
            base = Square(S, color=col, fill_color=col, fill_opacity=0.9, stroke_width=0).stretch(0.55, 1).move_to(q + DOWN * S * 0.18)
            lid = Square(S * 1.08, color=col, fill_color=col, fill_opacity=0.9, stroke_width=0).stretch(0.26, 1)
            lid.move_to(q + UP * S * 0.27).rotate(1.1 * t, about_point=q + np.array([-S * 0.5, S * 0.15, 0]))
            g.add(base, lid)
            star = Star(5, outer_radius=S * 0.55 * (t if win[i] else 0) + 1e-3, color=C, fill_opacity=t if win[i] else 0, stroke_width=0)
            g.add(star.move_to(q + UP * S * 0.45 * t))
        return g

    def hud(s):
        k = min(n, int(np.searchsorted(when, s, side="right")))
        got = int(win[:k].sum())
        return VGroup(top(f"{k} opened, {got if got else 'no'} win{'s' * (got != 1)}", v, C if got else FG))
    return film(sc, draw, b, hud, ("loot_boxes", {"n": n}, state))


LIFE = {"glass_bridge": s_glass_bridge, "crowd": s_crowd, "coins": s_coins, "dice": s_dice, "loot_boxes": s_loot_boxes}


if __name__ == "__main__":  # python -m pipeline.life
    from .scenes import CATALOG, SCENES
    assert all(k in SCENES and k in CATALOG for k in LIFE)  # the script writer and the fallback know every scene
    br = Bridge(18, True)
    views = [br.draw(br.overview()), br.draw(br.follow(17), {(3, 1): (C, 1)}, {(4, -1): 0.3}, falling((0.77, 4), 0.3))]
    assert len({len(x.core) for x in views}) == 1  # same shapes in every view, so views morph pane to pane
    for counts in ([1, 999], [16], [300, 1, 1, 1]):
        assert [len(pts) for _, pts in blocks(counts, 7.6, 5.3)[1]] == counts
    print("ok")
