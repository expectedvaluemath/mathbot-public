"""Quiet sound effects for the cuts between lines. Made in code, so they are free to use on a monetized channel."""
import numpy as np

SR = 44100
NOTES = [69, 72, 74, 76, 79, 81]  # A minor pentatonic: in tune with render.ambient_music


def _t(sec, sr):
    return np.arange(int(sec * sr)) / sr


def _hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def _air(rng, sr, sec, f0, f1, q):
    """Noise through a band that slides from f0 to f1 Hz."""
    n = int(sec * sr)
    noise, f = rng.standard_normal(n), 2 * np.sin(np.pi * np.geomspace(f0, f1, n) / sr)
    out, low, band = np.zeros(n), 0.0, 0.0
    for i in range(n):
        low += f[i] * band
        band += f[i] * (noise[i] - low - q * band)
        out[i] = band
    return out * np.hanning(n)


def _ring(sr, sec, hz, partials):
    """A struck object: (frequency ratio, level, decay per second) for each partial."""
    t = _t(sec, sr)
    return sum(a * np.sin(2 * np.pi * hz * r * t) * np.exp(-d * t) for r, a, d in partials)


def _glide(sr, sec, f0, f1, decay):
    t = _t(sec, sr)
    return np.sin(2 * np.pi * np.cumsum(np.geomspace(f0, f1, len(t))) / sr) * np.exp(-decay * t)


def _seq(sr, hits, gap):
    """Play sounds one after another, `gap` seconds apart, letting them ring over each other."""
    step = int(gap * sr)
    out = np.zeros(max(i * step + len(h) for i, h in enumerate(hits)))
    for i, h in enumerate(hits):
        out[i * step:i * step + len(h)] += h
    return out


def _pluck(rng, sr, hz, sec=0.5):
    n, p = int(sec * sr), int(sr / hz)
    out = np.zeros(n)
    out[:p] = rng.uniform(-1, 1, p)
    for i in range(p + 1, n):
        out[i] += 0.496 * (out[i - p] + out[i - p - 1])
    return out


BELL = [(1, 1, 7), (2.76, 0.4, 12), (5.4, 0.15, 20)]
WOOD = [(1, 1, 16), (3.93, 0.3, 45), (9.2, 0.1, 80)]


def _two(rng):
    """Two different notes of the scale, either way round."""
    return [_hz(n) for n in rng.choice(NOTES, 2, replace=False)]


# name: (loudness trim so all sit at one level by ear, maker)
SOUNDS = {
    "whoosh_up": (1.2, lambda r, sr: _air(r, sr, r.uniform(.28, .4), r.uniform(300, 500), r.uniform(2500, 4000), .5)),
    "whoosh_down": (1.25, lambda r, sr: _air(r, sr, r.uniform(.28, .4), r.uniform(2500, 4000), r.uniform(250, 400), .5)),
    "page": (1.2, lambda r, sr: _seq(sr, [_air(r, sr, .09, 1800, 4500, .9), _air(r, sr, .16, 4500, 1500, .9)], r.uniform(.06, .1))),
    "pop": (1.7, lambda r, sr: _glide(sr, .14, r.uniform(700, 1000), r.uniform(220, 320), 28)),
    "drop": (1.5, lambda r, sr: _glide(sr, .2, r.uniform(380, 520), r.uniform(1300, 1800), 20)),
    "thump": (1.3, lambda r, sr: _glide(sr, .3, r.uniform(300, 380), r.uniform(110, 140), 14)),
    "tap": (1.25, lambda r, sr: _seq(sr, [_ring(sr, .15, r.uniform(500, 800), WOOD)] * 2, r.uniform(.08, .12))),
    "click": (2.2, lambda r, sr: _ring(sr, .06, r.uniform(1500, 2300), [(1, 1, 90), (1.7, .6, 130)])),
    "bell": (1.0, lambda r, sr: _ring(sr, .7, _hz(r.choice(NOTES)) * 2, BELL)),
    "marimba": (1.3, lambda r, sr: _seq(sr, [_ring(sr, .35, h, WOOD) for h in _two(r)], .09)),
    "pluck": (1.6, lambda r, sr: _pluck(r, sr, _hz(r.choice(NOTES)) / 2)),
    "shimmer": (0.85, lambda r, sr: _seq(sr, [_ring(sr, .4, _hz(n) * 4, BELL) for n in r.permutation(NOTES)[:4]], .045)),
}


def make(name, rng, sr=SR):
    """One effect as floats, quiet enough to sit under the voice."""
    trim, maker = SOUNDS[name]
    x = maker(rng, sr)
    fade = min(len(x), int(.01 * sr))
    x[-fade:] *= np.linspace(1, 0, fade)  # no click where it is cut off
    return x / np.abs(x).max() * 0.10 * trim


def deal(n, rng):
    """n effect names in random order: none comes back until all have played, and never twice in a row."""
    out = []
    while len(out) < n:
        deck = [str(s) for s in rng.permutation(list(SOUNDS))]
        if out and deck[0] == out[-1]:
            deck.append(deck.pop(0))
        out += deck
    return out[:n]


if __name__ == "__main__":
    rng = np.random.default_rng(1)
    for name in SOUNDS:
        a, b = make(name, rng), make(name, rng)
        assert np.isfinite(a).all() and 0.01 < np.abs(a).max() <= 0.3 and len(a) < SR, name
        assert len(a) != len(b) or not np.allclose(a, b), name  # the same effect never sounds identical twice
    for _ in range(200):
        d = deal(40, rng)
        assert len(set(d[:len(SOUNDS)])) == len(SOUNDS) and all(x != y for x, y in zip(d, d[1:]))
    print("ok")
