"""3D backdrop for the real-life scenes: a headless Chrome draws stage/ (three.js), Manim draws text on top.
Without Chrome or three.js, backdrop() returns None and life.py plays its flat version instead."""
import base64
import functools
import http.server
import io
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from manim import Mobject, config
from PIL import Image

from .manim_render import BG

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stage")
ARGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


class Painters:
    """One browser per core, each in its own thread: a browser draws on about one core, so this is several times faster."""

    def __init__(self, w, h, n=None):
        from playwright.sync_api import sync_playwright
        if not os.path.isdir(os.path.join(HERE, "node_modules", "three")):
            raise RuntimeError("three.js is not installed: npm ci --prefix pipeline/stage")
        self.size, self.playwright, self.me = (w, h), sync_playwright, threading.local()
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=HERE))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.n = n or os.cpu_count() or 1
        self.pool = ThreadPoolExecutor(self.n)
        try:
            self.everyone(self.start)
        except Exception:
            self.close()
            raise

    def everyone(self, job):
        """Run job once in every thread."""
        meet = threading.Barrier(self.n)
        def one():
            meet.wait()  # nobody finishes, and takes a second one, before all have started
            job()
        for f in [self.pool.submit(one) for _ in range(self.n)]:
            f.result()

    def start(self):
        exe = os.environ.get("CHROME_PATH")
        w, h = self.size
        self.me.play = self.playwright().start()
        browser = self.me.play.chromium.launch(args=ARGS, **({"executable_path": exe} if exe else {"channel": "chrome"}))
        page = self.me.page = browser.new_page(viewport={"width": w, "height": h})
        page.on("pageerror", lambda e: print(f"3D stage: {e}"))
        here = f"http://127.0.0.1:{self.srv.server_address[1]}/"
        page.route(lambda url: not url.startswith(here), lambda route: route.abort())  # custom scenes stay offline
        page.goto(f"http://127.0.0.1:{self.srv.server_address[1]}/index.html?w={w}&h={h}")
        page.wait_for_function("window.ready", timeout=60000)
        self.me.built = None

    def stop(self):
        if getattr(self.me, "play", None):
            self.me.play.stop()

    def paint(self, kind, opts, state):
        """Returns a future of the picture. A picture depends on nothing but these three."""
        return self.pool.submit(self._paint, kind, opts, state)

    def _paint(self, kind, opts, state):
        key = json.dumps([kind, opts])
        if key != self.me.built:
            self.me.page.evaluate("([k, o]) => setup(k, o)", [kind, opts])
            self.me.built = key
        data = base64.b64decode(self.me.page.evaluate("s => draw(s)", state))
        return np.asarray(Image.open(io.BytesIO(data)).convert("RGBA"))

    def close(self):
        self.everyone(self.stop)
        self.pool.shutdown()
        self.srv.shutdown()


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


class Backdrop:
    """Shows show()'s picture behind everything else and dissolves from one picture to the next."""

    def __init__(self, sc):
        self.sc = sc
        self.painters = Painters(config.pixel_width, config.pixel_height)
        rgb = [int(BG[i:i + 2], 16) for i in (1, 3, 5)]
        self.blank = np.full((config.pixel_height, config.pixel_width, 4), [*rgb, 255], dtype=np.uint8)
        self.now = self.old = self.blank
        self.clock, self.pose, self.what, self.cue = 0.0, None, None, (0.0, 1.0)
        self.origin, self.last, self.ahead = None, {}, {}
        self.mob = Mobject()
        self.mob.add_updater(self.tick)

    def show(self, kind, opts, pose, fade, delay=0.0):
        """pose(seconds since now) -> the state stage.js draws. pose None: back to the plain background."""
        self.drop(self.ahead)
        self.old, self.cue, self.start = self.now, (self.clock + delay, max(fade, 1e-3)), self.clock
        self.origin = None
        if pose and self.pose and [kind, opts] == self.what and "cam" in self.last:
            self.origin, self.last_cue = self.last, self.cue
            self.cue = (self.clock - 1, 1e-3)  # no dissolve
        self.pose = pose
        if pose:
            self.what = [kind, opts]
        if self.mob not in self.sc.mobjects:  # first in line, so Manim redraws the whole frame each time
            self.sc.mobjects.insert(0, self.mob)
            self.sc._pinned.add(self.mob)

    def hide(self, fade):
        self.show(None, None, None, fade)

    def drop(self, times):
        for t in list(times):
            self.ahead.pop(t)[1].cancel()

    def state(self, clock):
        """What to draw at that moment, or None while the picture hasn't started to appear."""
        if not self.pose or clock <= self.cue[0]:
            return None
        state = self.pose(clock - self.start)
        if self.origin:
            k = min(1.0, max(0.0, (clock - self.last_cue[0]) / self.last_cue[1]))
            state = glide(self.origin, state, k * k * (3 - 2 * k))
        return {**state, "t": clock, "sway": 1}

    def shot(self):
        """The picture for now. The next frames are started early, so every core has one to draw."""
        for i in range(self.painters.n + 1):
            clock = self.clock + i / config.frame_rate
            if round(clock * 1000) not in self.ahead and (state := self.state(clock)):
                self.ahead[round(clock * 1000)] = state, self.painters.paint(*self.what, state)
        now = round(self.clock * 1000)
        self.drop([t for t in self.ahead if t < now])
        self.last, picture = self.ahead[now]
        return picture.result()

    def tick(self, _, dt):
        self.clock += dt
        a = min(1.0, max(0.0, (self.clock - self.cue[0]) / self.cue[1]))
        a = a * a * (3 - 2 * a)
        new = self.shot() if self.pose and self.clock > self.cue[0] else self.blank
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
        try:
            sc._backdrop = Backdrop(sc)
        except Exception as e:
            print(f"3D stage unavailable ({e}); flat scenes instead")
            sc._backdrop = None
    return sc._backdrop
