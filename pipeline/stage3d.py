"""3D backdrop for the real-life scenes: a headless Chrome draws stage/ (three.js), Manim draws text on top.
Without Chrome or three.js, backdrop() returns None and life.py plays its flat version instead."""
import base64
import functools
import http.server
import io
import json
import os
import threading

import numpy as np
from manim import Mobject, config
from PIL import Image

from .manim_render import BG

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stage")
_open = []  # the running Playwright, if any
ARGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


@functools.lru_cache(None)
def _page():
    """One browser page per video, or None if it can't start."""
    try:
        from playwright.sync_api import sync_playwright
        if not os.path.isdir(os.path.join(HERE, "node_modules", "three")):
            raise RuntimeError("three.js is not installed: npm ci --prefix pipeline/stage")
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=HERE))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        exe = os.environ.get("CHROME_PATH")
        play = sync_playwright().start()
        _open.append(play)
        browser = play.chromium.launch(args=ARGS, **({"executable_path": exe} if exe else {"channel": "chrome"}))
        page = browser.new_page()
        page.on("pageerror", lambda e: print(f"3D stage: {e}"))
        return page, f"http://127.0.0.1:{srv.server_address[1]}/index.html"
    except Exception as e:
        print(f"3D stage unavailable ({e}); flat scenes instead")
        return None


def glide(a, b, k):
    """The bridge partway from state a to state b: the camera flies over instead of dissolving."""
    mix = lambda p, q: {n: p[n] + (q[n] - p[n]) * k for n in q}
    near = abs(a["p"]["z"] - b["p"]["z"]) < 1.5 and a["p"]["y"] >= 0  # further than a step: the next player is already there
    glow = {}
    for n in {*a["glow"], *b["glow"]}:
        (ca, ga), (cb, gb) = (x["glow"].get(n, (None, 0)) for x in (a, b))
        glow[n] = (cb or ca, ga + (gb - ga) * k)
    return {**b, "cam": mix(a["cam"], b["cam"]), "p": mix(a["p"], b["p"]) if near else b["p"], "glow": glow,
            "marks": a["marks"] + (b["marks"] - a["marks"]) * k}


def close():
    """Playwright keeps an event loop running in this thread, and the voice step needs to start its own."""
    while _open:
        _open.pop().stop()
    _page.cache_clear()


class Backdrop:
    """Shows show()'s picture behind everything else and dissolves from one picture to the next."""

    def __init__(self, sc, page, url):
        self.sc, self.page = sc, page
        self.w, self.h = config.pixel_width, config.pixel_height
        page.set_viewport_size({"width": self.w, "height": self.h})
        page.goto(f"{url}?w={self.w}&h={self.h}")
        page.wait_for_function("window.ready", timeout=60000)
        rgb = [int(BG[i:i + 2], 16) for i in (1, 3, 5)]
        self.blank = np.full((self.h, self.w, 4), [*rgb, 255], dtype=np.uint8)
        self.now = self.old = self.blank
        self.clock, self.pose, self.built, self.cue = 0.0, None, None, (0.0, 1.0)
        self.origin, self.last = None, {}
        self.mob = Mobject()
        self.mob.add_updater(self.tick)

    def show(self, kind, opts, pose, fade, delay=0.0):
        """pose(seconds since now) -> the state stage.js draws. pose None: back to the plain background."""
        self.old, self.cue, self.start = self.now, (self.clock + delay, max(fade, 1e-3)), self.clock
        self.origin = None
        if pose and self.pose and json.dumps([kind, opts]) == self.built and "cam" in self.last:
            self.origin, self.last_cue = self.last, self.cue
            self.cue = (self.clock - 1, 1e-3)  # no dissolve
        self.pose = pose
        if pose and (key := json.dumps([kind, opts])) != self.built:
            self.page.evaluate("([k, o]) => setup(k, o)", [kind, opts])
            self.built = key
        if self.mob not in self.sc.mobjects:  # first in line, so Manim redraws the whole frame each time
            self.sc.mobjects.insert(0, self.mob)
            self.sc._pinned.add(self.mob)

    def hide(self, fade):
        self.show(None, None, None, fade)

    def shot(self, state):
        data = base64.b64decode(self.page.evaluate("s => draw(s)", state))
        return np.asarray(Image.open(io.BytesIO(data)).convert("RGBA"))

    def tick(self, _, dt):
        self.clock += dt
        a = min(1.0, max(0.0, (self.clock - self.cue[0]) / self.cue[1]))
        a = a * a * (3 - 2 * a)
        new = self.blank
        if self.pose and a > 0:
            state = self.pose(self.clock - self.start)
            if self.origin:
                k = min(1.0, max(0.0, (self.clock - self.last_cue[0]) / self.last_cue[1]))
                state = glide(self.origin, state, k * k * (3 - 2 * k))
            self.last = state
            new = self.shot({**state, "t": self.clock})
        if 0 < a < 1:
            new = (self.old + (new.astype(np.float32) - self.old) * a).astype(np.uint8)
        self.now = new if a > 0 else self.old
        self.sc.renderer.camera.background = self.now

    def tidy(self):
        """Once it is blank again, let Manim go back to caching still parts of the frame."""
        if self.pose is None and self.mob in self.sc.mobjects:
            self.sc.renderer.camera.background = self.now = self.blank
            self.sc.remove(self.mob)


def backdrop(sc):
    if not hasattr(sc, "_backdrop"):
        sc._backdrop = None
        if _page():
            try:
                sc._backdrop = Backdrop(sc, *_page())
            except Exception as e:
                print(f"3D stage failed to load ({e}); flat scenes instead")
    return sc._backdrop
