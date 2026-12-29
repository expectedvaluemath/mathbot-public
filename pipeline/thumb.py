"""The long video's thumbnail, designed on its own instead of cut from the video: stage/thumb.js draws a scene or one big
object, and up to four words. Without a fitting one it uses a picture from the video. fits() looks at the result like a viewer."""
import base64
import functools
import http.server
import io
import os
import threading

SCENES = {  # a puzzle in the middle of happening: what works best
    "dice": "ten dice thrown at the viewer", "stacks": "two players with a few coins each, next to a giant tower of coins",
    "underdog": "a tiny winner with the trophy next to a giant in second place", "doors": "a long row of closed doors, one open and glowing",
    "crowd": "a sea of people with three picked out", "shrinking": "stacks of coins that get smaller and smaller",
    "arrows": "two small arrows up and one huge arrow down", "friends": "one popular person linked to everyone else",
    "slices": "a whole pizza, then half, a quarter, an eighth", "hill": "someone blindfolded on a steep hill",
    "loops": "colorful strings tied into linked loops", "steps": "footprints that shrink on the way to a brick wall",
    "heads": "five coins that show heads, and the next one still spinning", "goat": "a goat, one open door and two closed ones",
    "birthday": "23 people, two with party hats and a cake", "zoom": "a curve that looks straight under a magnifying glass",
    "positive": "a worried person next to a giant positive test", "bridge": "someone on a glass bridge, the panel beside them just broke",
    "paint": "a horn that never ends, filled with paint", "needle": "a giant dial that stops on one exact point",
    "empty": "someone in front of dozens of open, empty boxes"}
OBJECTS = {**SCENES, "die": "one die", "coin": "one gold coin", "trophy": "a trophy", "box": "a gift or loot box", "pizza": "a pizza",
           "calculator": "a calculator", "envelope": "a letter or email", "person": "one figure", "pill": "a pill", "pin": "a push pin",
           "dial": "a dial with a needle", "horn": "Gabriel's horn"}
VIEWER = """You are scrolling YouTube on your phone and see this thumbnail above this title. Look at the picture as a person would, not at what
it could stand for. "sees": what the picture shows, in a few words. "fits": false only if the picture shows a different thing than the title is
about (a pizza over a title about a wall), or if nobody could tell what it shows (a plain box, a bar from a chart, an almost empty frame).
Return ONLY JSON: {"sees": str, "fits": bool}"""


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


def fits(png, title, model):
    """Would someone scrolling past see what the title is about? True if the check itself fails: it must never cost a video its thumbnail."""
    import anthropic
    from PIL import Image
    from .scriptgen import _json
    try:
        f = io.BytesIO()
        Image.open(png).resize((320, 180), Image.LANCZOS).save(f, format="PNG")  # about its size on a phone
        msg = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"]).messages.create(model=model, max_tokens=4000, system=VIEWER, messages=[
            {"role": "user", "content": [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": base64.b64encode(f.getvalue()).decode()}},
                                         {"type": "text", "text": "Title: " + title}]}])
        out = _json("".join(b.text for b in msg.content if b.type == "text"))
        print(f"thumbnail check: {out}")
        return out["fits"] is not False
    except Exception as e:
        print("thumbnail check skipped:", e)
        return True


if __name__ == "__main__":  # python -m pipeline.thumb folder: every object, to look at
    import sys
    for o in OBJECTS:
        design("Is this it?", os.path.join(sys.argv[1], o + ".png"), o)
