"""Scenes drawn for one video. When the script needs a thing no built-in scene shows, Claude writes three.js code for
it, headless Chrome draws test frames, and Claude looks at those and fixes the code until the thing is recognizable.
An act that never gets there is dropped, and its segments use the fallback visual the script gave (run.sanitize),
or another act of the same scene unless that fallback is a bar chart."""
import base64
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DRAWN = os.path.join(os.path.dirname(HERE), "out", "drawn")
ATTEMPTS = 4
MOMENTS = (0.02, 0.35, 0.7, 0.98)
SIZES = {"tall": (540, 960), "wide": (960, 540)}


def source(*names):
    """The given functions of stage.js, as reference for the animator."""
    js = open(os.path.join(HERE, "stage", "stage.js")).read()
    return "\n".join(re.search(rf"^function {n}\(.*?^}}\n", js, re.S | re.M).group(0) for n in names)


ANIMATOR = """You are the 3D animator of a YouTube channel that explains math with real objects. Write three.js code for one
scene. Viewers must recognize the thing at a glance and understand what is happening without the sound.

Your code is the body of `function (kit) { ... }`. It builds the scene once and returns `paint`, a function called for
every frame: `return st => { ... }`. The page renders after paint() returns. In kit:
- THREE, RoundedBoxGeometry, tall (true for the vertical video, false for the wide one), W, H, scene, camera (these two exist
  after wall() or studio(); read them as kit.scene and kit.camera)
- wall(): a dark wall facing the camera, lit; at z = 0 one unit is one screen unit. The frame is 9 wide x 16 high when tall, 14.2 x 8
  when wide. Keep everything inside x -4.2..4.2, y -4..4.4 when tall and x -6.5..6.5, y -2.6..2.1 when wide: text covers the rest.
  It returns the backdrop (at z = -0.9): move it to just behind things that rest on it, or their shadows land beside them.
- studio([x,y,z], [x,y,z], fov): a dark floor at y = 0 under a warm lamp, seen from the first point towards the second. Keep
  everything important between 25% and 75% of the frame's height, and inside its width (narrow when tall: step back).
  It returns the lamp; lower its intensity if things look washed out (its default 700 suits objects about 12 units away).
- put(parent, geometry, material, x, y, z): adds a mesh with shadows and returns it. std(color, options): a standard material;
  colors look brighter once lit, so pick darker ones than you want to see, and never pure white for large areas
- textured(std(...), bump, scale, glsl): gives a material relief and stains worked out per pixel; bump is the depth, scale the fineness.
  glsl may change `vec3 col` using n (noise 0..1), p (vec3 position on the object) and steep (0 flat ground, 1 a wall: slope mapping)
- tag(text, height, color): a flat card with text. Use it for short labels on the objects only
- person(): the channel's character, a cream robot with a screen for a face; use it for anyone in the scene. {g, body, head, arms, legs}, about 1.95 tall, feet at g's origin, facing -z; walk(person, phase, amount) poses it
- rnd(): the only random numbers you may use, and only while building. clamp, ease (0..1 smoothed), lerp

st = {act, u, s, t}: the act being shown, its progress u from 0 to 1, seconds since it began, and a clock for slow idle motion.
Hard rules:
- paint must depend on st alone. Frames are drawn out of order by several browsers, so never keep anything from an earlier
  call, never use Math.random or Date, and set every position, rotation, visibility and color you animate on every call.
- It is watched on a phone. The main object spans at least a third of the frame's width when tall, any text is at least 0.5 units
  high when tall and 0.35 when wide (in studio(), as large as that looks), and there are at most four labels at a time. No timelines,
  axes, charts or legends, even if the description hints at one: show the same idea with the objects themselves.
- Compose tall and wide separately: when tall, stack things or show fewer of them, larger. Don't shrink or crop the wide picture.
- If the narration asks a question, don't show or label its answer.
- Acts last 3 to 12 seconds. Something meaningful must move all the way through each act, eased, and be finished by u = 0.9: spread
  the action out, never finish early and hold still.
- Any act can open the video: at u = 0 its main object is already in view, large and recognizable, and it starts to move at once.
  Never begin with an empty place that the subject enters later.
- Same objects, place and camera style in every act, and an act begins where the one before it in the list ends, so they flow together.
- Counts, sizes and numbers must be exactly those in the description, or computed in the code. Never invent a result.
- No network, images or fonts. Under 150,000 triangles; use InstancedMesh for more than 50 of anything. No extra lights with shadows.
- Techniques. Shadow maps, image-based lighting and physically based materials are already on. When, and only when, it makes this subject
  more convincing or easier to follow, also use: procedural modelling (build shapes from curves and noise), displaced geometry, slope
  mapping, instancing (crowds, grass, bricks), light shafts, particles (dust, sparks, steam, water, their positions a formula of st),
  procedural destruction (pieces that fly by formula) or raymarching (smoke, liquid, on one small mesh). Never add one for show: each
  has to earn its place, and it all runs on a CPU, where big transparent or raymarched areas are slow.
- Keep the picture clean: no glare, stray shadows, decoration or background objects that don't help explain the act.
- Look: dark background, rich materials, one warm orange accent (#f0a33a), green (#3fcf7f) for the answer, rounded edges, real
  proportions, enough detail to be unmistakable. Fill the frame. Do not explain with plain boxes, bars or text.

How to work: your code is drawn at four moments of every act, and you get the problems found in those pictures and up to three rounds to
fix them. So settle the layout and the idea of each act, then write the code; don't simulate every frame in your head or polish numbers
that a test picture will show. Share one set of objects between the acts and aim for under 250 lines.

How the channel's own scenes are written, for style (they use the kit's names directly, S is the scene, cam the camera, and take options):
"""

REVIEW = """You check test frames of a 3D animation for a math video before it is used. Each picture is a sheet: one row per act, in the
order listed, from the start to the end of the act. The first sheet is the vertical video, the second the wide one. The text line
above the animation, captions and voice are added later; don't ask for them.
Judge only what you can see. Report a problem if: the thing isn't recognizable at a glance; an act doesn't show what its description
or its narration says, or a count or number is wrong; something important is cut off, hidden, floating, passing through something
else, tiny, too dark or washed out; the main object is missing from the first picture of an act; the motion isn't visible; it is made of plain boxes where a real object was asked for;
it is really a chart or a timeline; text or the main objects would be hard to make out on a phone; it gives away the answer to
a question its narration is still asking;
an effect (particles, light shafts, smoke, debris) is there for show or hides the subject.
Return ONLY JSON: {"problems": [str] (concrete and fixable, worst first, [] if it looks good),
"usable": [str] (the names of the acts that could go in the video as they are, each judged on its own: recognizable, correct, not
misleading, and readable on a phone, even if they could be prettier)}"""


def _code(text):
    m = re.search(r"```(?:js|javascript)?\s*\n(.*?)```", text, re.S)
    if not m:
        raise ValueError("no code block")
    whole = re.fullmatch(r"\s*(?:return\s+)?\(?(?:function\s*\w*\s*\(kit\)|\(?kit\)?\s*=>)\s*\{\n?(.*)\}\)?;?\s*", m.group(1), re.S)
    return whole.group(1) if whole else m.group(1)  # it often sends the function itself instead of its body


def wanted(script):
    """{scene: {act: {"show", "narration": [...]}}} over the long video and the short, acts in order of appearance."""
    out = {}
    for seg in script["segments"] + script["short"]["segments"]:
        v = seg.get("visual") or {}
        if v.get("kind") == "custom":
            p = v.setdefault("params", {})
            p["scene"], p["act"] = str(p.get("scene") or "scene"), str(p.get("act") or "main")
            act = out.setdefault(p["scene"], {}).setdefault(p["act"], {"show": "", "narration": []})
            act["show"] = act["show"] or str(p.get("show") or "")
            act["narration"].append(seg.get("narration", ""))
    return out


def test(code, acts, folder, timeout=600):
    """Draw it in a separate process, since code with an endless loop can only be killed. Returns the problems found."""
    json.dump({"code": code, "acts": acts}, open(os.path.join(folder, "job.json"), "w"))
    env = {k: v for k, v in os.environ.items() if not re.search("KEY|TOKEN|SECRET", k)}
    p = subprocess.Popen([sys.executable, "-W", "ignore", "-m", "pipeline.custom", folder], cwd=os.path.dirname(HERE), env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        out, _ = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        return ["it never finished drawing: there is an endless loop, or it is far too slow"]
    try:
        return json.load(open(os.path.join(folder, "problems.json")))
    except (OSError, ValueError):
        raise RuntimeError("could not test the scene: " + out[-500:])


def draw_tests(folder):
    """Runs in its own process: sheets of frames, and whatever is wrong that needs no eyes."""
    import time

    import numpy as np
    from PIL import Image

    from . import manim_render  # noqa: F401  has to come before stage3d: they import each other
    from .stage3d import Painters
    job = json.load(open(os.path.join(folder, "job.json")))
    problems = []
    for name, (w, h) in SIZES.items():
        painters = Painters(w, h, 1)
        shot = lambda act, u: painters.paint("custom", {"code": job["code"]}, {"act": act, "u": u, "s": 6 * u, "t": 6 * u}).result()[..., :3].astype(int)
        sheet, took = Image.new("RGB", (len(MOMENTS) * w // 2, len(job["acts"]) * h // 2)), []
        try:
            for j, act in enumerate(job["acts"]):
                frames = []
                for i, u in enumerate(MOMENTS):
                    t = time.time()
                    frames.append(shot(act, u))
                    took.append(time.time() - t)
                    sheet.paste(Image.fromarray(frames[-1].astype("uint8")).resize((w // 2, h // 2)), (i * w // 2, j * h // 2))
                where = f"{name} video, act {act!r}"
                if max(f.std() for f in frames) < 4:
                    problems.append(f"{where}: the picture is empty")
                elif max(abs(a - b).mean() for a, b in zip(frames, frames[1:])) < 0.15:
                    problems.append(f"{where}: nothing visibly moves")
                if abs(shot(act, MOMENTS[1]) - frames[1]).mean() > 0.05:
                    problems.append(f"{where}: drawing the same moment twice gives different pictures, so paint keeps something from earlier calls")
        except Exception as e:
            problems.append(f"{name} video: the code failed: {str(e)[:600]}")
        if took and np.median(took) > 1.5:
            problems.append(f"{name} video: {np.median(took):.1f} s per small frame is too slow; use fewer triangles and transparent layers")
        sheet.save(os.path.join(folder, name + ".jpg"), quality=88)
        painters.close()
    json.dump(problems, open(os.path.join(folder, "problems.json"), "w"))


def draw(name, acts, topic, model, client):
    """(code, acts it shows well enough) of the version with the most good acts; (None, []) if there is none."""
    from .scriptgen import _ask
    brief = f"Video topic: {topic}\nScene: {name}\nActs, in order:\n" + "\n".join(
        f"- {a}: {d['show']}\n  narration heard with it: {' / '.join(d['narration'])}" for a, d in acts.items())
    system = ANIMATOR + source("wall", "studio", "textured", "walk", "pizza", "hill")
    code, notes, best, pictures = None, [], (None, []), []
    for attempt in range(ATTEMPTS):
        ask = brief + "\n\nReply with the code in one ```js block."
        if code:
            ask += f"\n\nYour last version:\n```js\n{code}```\nProblems found in its test frames (the pictures above, if any: one row per act, tall video first, then wide):\n" + "\n".join(f"- {x}" for x in notes) + \
                   "\nFix them all and return the whole code again."
        code = _ask(client, model, system, [*pictures, {"type": "text", "text": ask}], _code)
        with tempfile.TemporaryDirectory() as folder:
            notes = test(code, list(acts), folder)
            pictures, good = [], []
            for s in SIZES:  # kept so that a test run shows what was rejected
                if os.path.exists(os.path.join(folder, s + ".jpg")):
                    os.makedirs(DRAWN, exist_ok=True)
                    shutil.copy(os.path.join(folder, s + ".jpg"), os.path.join(DRAWN, f"{re.sub('[^A-Za-z0-9]+', '-', name)}-{attempt + 1}-{s}.jpg"))
            if not notes:
                pictures = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                             "data": base64.b64encode(open(os.path.join(folder, s + ".jpg"), "rb").read()).decode()}} for s in SIZES]
                seen = _ask(client, model, REVIEW, [*pictures, {"type": "text", "text": brief}])
                notes = seen.get("problems") or []
                good = [a for a in acts if a in (seen.get("usable") or [])]
                if len(good) >= max(1, len(best[1])):  # on a tie the later version has more fixed
                    best = code, good
        print(f"custom scene {name!r}, version {attempt + 1}: good acts {good} of {list(acts)}; problems {notes}")
        if len(good) == len(acts) and not notes:
            break
    return best


def build(script, topic, model):
    """Put the drawing code into the script's custom visuals. Returns the "scene: act" that could not be drawn."""
    scenes = wanted(script)
    if not scenes:
        return []
    import anthropic
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    done = {}
    for name in sorted(scenes, key=lambda n: -sum(len(a["narration"]) for a in scenes[n].values()))[:2]:
        try:
            done[name] = draw(name, scenes[name], topic, model, client)
        except Exception as e:  # never lose a video over its extra scene
            print(f"custom scene {name!r} failed: {e}")
    for seg in script["segments"] + script["short"]["segments"]:
        v = seg.get("visual") or {}
        if v.get("kind") == "custom":
            code, good = done.get(v["params"]["scene"]) or (None, [])
            act = v["params"]["act"]
            if act in good:
                v["params"]["code"] = code
            elif good and (v.get("fallback") or {}).get("kind") != "bar":  # a bar chart can show the topic's own numbers
                # the real thing again beats words or an unrelated graph (a coastline once became a sine curve); scriptgen.refit then fits the narration to it
                order = list(scenes[v["params"]["scene"]])
                near = min(good, key=lambda a: abs(order.index(a) - order.index(act)))
                v["fallback"] = {"kind": "custom", "params": {"scene": v["params"]["scene"], "act": near, "code": code,
                                                              "show": scenes[v["params"]["scene"]][near]["show"]}}
    return [f"{n}: {a}" for n in scenes for a in scenes[n] if a not in (done.get(n) or (None, []))[1]]


if __name__ == "__main__":  # python -m pipeline.custom: self-check; with a folder: draw that folder's job
    if len(sys.argv) > 1:
        draw_tests(sys.argv[1])
        sys.exit()
    assert "PlaneGeometry" in source("wall") and source("walk").endswith("}\n")
    assert _code("Here:\n```js\nreturn 1;\n```") == "return 1;\n"
    assert _code("```js\nfunction (kit) {\n  return 1;\n}\n```").strip() == "return 1;"
    assert _code("```js\nkit.wall();\nreturn st => { f(st); };\n```") == "kit.wall();\nreturn st => { f(st); };\n"
    seg = lambda act, **k: {"narration": "n", "visual": {"kind": "custom", "params": {"scene": "x", "act": act, **k}}}
    w = wanted({"segments": [seg("a", show="s"), {"visual": {"kind": "bar"}}], "short": {"segments": [seg("b"), seg("a")]}})
    assert list(w["x"]) == ["a", "b"] and w["x"]["a"] == {"show": "s", "narration": ["n", "n"]}
    from unittest import mock
    replies = iter(["one", {"problems": ["b is tiny"], "usable": ["a"]}, "two", {"problems": ["x"], "usable": []}, "three", {"problems": [], "usable": ["a", "b"]}])
    def fake(code, acts, folder):
        for s_ in SIZES:
            open(os.path.join(folder, s_ + ".jpg"), "wb").write(b"x")
        return []
    script = {"segments": [seg("a"), seg("b")], "short": {"segments": []}}
    with tempfile.TemporaryDirectory() as DRAWN, mock.patch("pipeline.scriptgen._ask", lambda *a: next(replies)), mock.patch.dict(globals(), test=fake):
        assert draw("x", wanted(script)["x"], "t", "m", None) == ("three", ["a", "b"])
    with mock.patch.dict(globals(), draw=lambda *a: ("js", ["a"])), mock.patch("anthropic.Anthropic"), mock.patch.dict(os.environ, ANTHROPIC_API_KEY="k"):
        assert build(script, "t", "m") == ["x: b"] and [s_["visual"]["params"].get("code") for s_ in script["segments"]] == ["js", None]
    fall = lambda act, **f: {**seg(act), "visual": {**seg(act)["visual"], "fallback": f}}
    script = {"segments": [seg("a"), fall("b", kind="text"), fall("b", kind="bar"), fall("b", kind="calculus")], "short": {"segments": []}}
    with mock.patch.dict(globals(), draw=lambda *a: ("js", ["a"])), mock.patch("anthropic.Anthropic"), mock.patch.dict(os.environ, ANTHROPIC_API_KEY="k"):
        build(script, "t", "m")
    assert [s_["visual"].get("fallback", {}).get("params", {}).get("act") for s_ in script["segments"]] == [None, "a", None, "a"]
    good = """kit.wall(); const b = kit.put(kit.scene, new kit.THREE.SphereGeometry(1.5), kit.std('#a05010'));
        return st => { b.position.x = kit.lerp(-2, 2, kit.ease(st.u)); };"""
    for code, says in ((good, None), (good.replace("b.position.x =", "b.position.x +="), "twice"), ("nope(", "failed"), ("kit.wall(); return st => {};", "empty")):
        with tempfile.TemporaryDirectory() as d:
            found = test(code, ["a"], d)
            assert (not found) if says is None else any(says in x for x in found), (code, found)
    with tempfile.TemporaryDirectory() as d:
        assert "endless" in test("while (true) {}", ["a"], d, timeout=25)[0]
    print("ok")
