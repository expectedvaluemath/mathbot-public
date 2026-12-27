"""The long video's thumbnail, designed on its own instead of cut from the video: stage/thumb.js draws one big object and
up to four words. Without a fitting object it uses a picture from the video in the same layout."""
import base64
import functools
import http.server
import io
import os
import threading

OBJECTS = ("die", "coin", "trophy", "box", "pizza", "calculator", "envelope", "person", "pill", "pin", "dial", "horn")


def design(text, out_png, thing=None, picture=None):
    """1280x720. thing: one of OBJECTS; otherwise picture, an RGB array (0..1), is shown."""
    import matplotlib.pyplot as plt
    from PIL import Image
    from playwright.sync_api import sync_playwright
    from . import manim_render  # noqa: F401  first: stage3d is imported by it
    from .stage3d import ARGS, HERE, Quiet
    job = {"text": text, "object": thing}
    if thing not in OBJECTS:
        f = io.BytesIO()
        plt.imsave(f, picture, format="png")
        job.update(object=None, picture="data:image/png;base64," + base64.b64encode(f.getvalue()).decode())
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=HERE))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    exe = os.environ.get("CHROME_PATH")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=ARGS, **({"executable_path": exe} if exe else {"channel": "chrome"}))
            page = browser.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=2)
            page.goto(f"http://127.0.0.1:{srv.server_address[1]}/thumb.html")
            page.wait_for_function("window.ready", timeout=60000)
            assert set(page.evaluate("objects")) == set(OBJECTS)
            page.evaluate("job => draw(job)", job)
            shot = page.screenshot()
            browser.close()
    finally:
        srv.shutdown()
    Image.open(io.BytesIO(shot)).convert("RGB").resize((1280, 720), Image.LANCZOS).save(out_png)  # YouTube's limit is 2 MB


if __name__ == "__main__":  # python -m pipeline.thumb folder: every object, to look at
    import sys
    for o in OBJECTS:
        design("Is this it?", os.path.join(sys.argv[1], o + ".png"), o)
