"""The first seconds of each Short. Most people who see one swipe away at once, so the opening gets its own round: Claude
writes several different ones, a second Claude judges them as someone scrolling past would, and the best replaces
the script's own. How earlier openings did with real viewers is fed back into both."""
import json
import os
import random
from datetime import date, datetime, timedelta, timezone

from .scenes import CATALOG

NOTES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "style_notes.md")  # from the weekly competitor review
KINDS = {
    "surprise": "the most surprising thing that happens in the video, already happening on screen",
    "mishap": "something goes wrong for someone right now: a pane shatters, a streak breaks, a sure bet loses",
    "dare": "the viewer has to pick between two concrete options before the voice finishes the line",
    "wrong_gut": "says out loud what everyone believes, while the picture is already breaking it",
    "impossible": "one flat true statement about the thing on screen that sounds false",
    "stakes": "the viewer is in the scene with something to lose: money, a life, a win",
}

WRITER = """You write the first 4 to 7 seconds of YouTube Shorts for a channel that explains math with animated real things. More than half of the
people who see a Short swipe away in the first second or two. You get a finished script. Write 5 different openings for its short, using at
least 4 of these kinds:
""" + "\n".join(f"- {k}: {v}" for k, v in KINDS.items()) + """

Each opening is 1 or 2 segments that replace the first "replaces" segments of the short. Rules:
- Open on the video's most surprising moment or claim, not on the setup. The first line is at most 8 words, a complete sentence about what is
  on screen that second. No greeting, no "imagine", no "did you know", no "what if I told you", no "watch this".
- Clear at once. A stranger who has seen nothing else must know what the thing is and what is being asked. By the end of the opening the
  whole question has been said in plain words, including any rule or number needed to understand it. Surprising but confusing is a failure.
- Never give away the answer. Show the strange event, not the explanation or the final number.
- At most one or two numbers in the first line, and none a stranger can't read at once ("odds of 1.60" means nothing yet; "bet $20, get $32" does).
- True, and the rest of the script must still make sense right after it: nothing repeated, nothing it relies on lost. If a replaced segment
  held a needed fact, say that fact in the opening.
- Picture: a real-life scene from the catalog that shows the video's subject, large, with something happening within the first second (never title,
  text, equation or a chart). With two segments, the second picture clearly changes something: another mode, a result, a closer look. Give each about
  6 to 14 spoken words so something changes every 2 to 4 seconds, and only ask a scene for as much as fits in that time (about one toss, jump or spin per
  second). One clear subject, no clutter. Reuse "custom" acts only exactly as they are in the script. Scene results are random unless a param fixes them, so
  don't claim a result the params don't guarantee.
- "hook": the question pinned on screen, 3 to 8 words, naming the thing. It must fit the first line without repeating it word for word.
- "replaces" is 0 to 3 and leaves at least two segments of the short after the opening.
- The openings must really differ: another moment, another picture or another angle, not the same line reworded. Never copy other channels' wording.

Visuals catalog (use exact kinds and params):
""" + CATALOG + """

Return ONLY JSON: {"current_kind": str (the kind closest to the script's own opening),
"openings": [{"kind": str, "hook": str, "replaces": int, "segments": [{"narration": str, "visual": {"kind": str, "params": {...}}}],
  "sees": str (one plain sentence: exactly what is on screen in the first second, nothing the scene can't show)}],
"current_sees": str (the same sentence for the script's own opening)}"""

JUDGE = """You are scrolling through YouTube Shorts on your phone, bored, thumb moving. You are not a math person and you have never heard of this
channel. You get the openings of several versions of one Short: the picture in the first second, the text pinned on screen, and what
the voice says. Take each on its own, as if it were the only one you saw.
For each: first say what you think the video is about, using only that opening. Then score, using the whole range and being hard to please:
- "clear" 0-10: after the first line and picture, do I know what I'm looking at, and by the end of the opening what is being asked? 7 = yes without effort.
- "stay" 0-10: would I stop scrolling at the first line, and stay to find out? A school exercise is 3. Something I need the answer to is 8.
Then compare the scores with each other and fix any that are out of order.
"flaw": a short reason if it must not be used: confusing, starts mid-thought, gives away the answer, clearly untrue, picture doesn't match the words,
or doesn't join up with the line that comes next. Otherwise "".
Return ONLY JSON: {"scores": [{"id": str, "about": str, "clear": num, "stay": num, "flaw": str}]}"""


def choose(options, scores, recent, floor=7):
    """The option most people would stay for, out of the clear ones. Kinds used in the last two Shorts wait their turn, both for variety
    and so that every kind gets tried. None if no option is clear enough."""
    by_id = {s["id"]: s for s in scores}
    good = [(o, by_id[o["id"]]) for o in options if o["id"] in by_id]
    good = [(o, s) for o, s in good if not s.get("flaw") and float(s["clear"]) >= floor]
    good = [(o, s) for o, s in good if o["kind"] not in recent[-2:]] or good
    return max(good, key=lambda x: float(x[1]["stay"]) + float(x[1]["clear"]) / 2)[0] if good else None


def valid(o, segments, custom=True):
    segs = o.get("segments")
    return (isinstance(segs, list) and 1 <= len(segs) <= 2 and o.get("kind") in KINDS and o.get("hook")
            and isinstance(o.get("replaces"), int) and 0 <= o["replaces"] <= min(3, len(segments) - 2)
            and all(s.get("narration") and (s.get("visual") or {}).get("kind") for s in segs)
            and all(s["visual"]["kind"] != "custom" or (custom and s["visual"].get("fallback")) for s in segs)
            and segs[0]["visual"]["kind"] not in ("title", "text", "equation"))


def judge(client, model, options, short, results):
    """Scores for the options, in random order so that the judge can't tell which one is the script's own."""
    from .scriptgen import _ask
    options = random.sample(options, len(options))
    shown = [{"id": o["id"], "picture": o["sees"], "pinned text": o["hook"], "voice": [s["narration"] for s in o["segments"]],
              "next line": short["segments"][o["replaces"]]["narration"]} for o in options]
    scores = _ask(client, model, JUDGE, json.dumps(shown, ensure_ascii=False)
                  + (f"\n\nHow real viewers reacted to our earlier openings:\n{results}" if results else ""))["scores"]
    scores = [s for s in scores if s["id"] in {o["id"] for o in options}]
    for s in scores:
        o = next(o for o in options if o["id"] == s["id"])
        print(f"opening {s['id']}: stay {s['stay']}, clear {s['clear']}, {o['kind']}: {o['segments'][0]['narration']!r} {s.get('flaw') or ''}")
    return scores


def improve(client, script, model, results="", recent=(), custom=True):
    """Give script["short"] its best opening, in place. A failure keeps the script's own. custom=False: no more scenes can be drawn."""
    from .scriptgen import _ask, _lean
    short, recent = script["short"], list(recent)
    try:
        notes = open(NOTES).read() if os.path.exists(NOTES) else ""
        ask = _lean({"title": script["title"], "short": short}) \
            + ("" if custom else "\n\nNo new scenes can be drawn for this video any more: don't use \"custom\" in an opening, and only talk about "
               "what the picture you choose really shows.") \
            + (f"\n\nHow our earlier openings did with real viewers:\n{results}" if results else "") \
            + (f"\n\nHouse style notes, from what works on other channels:\n{notes}" if notes else "")
        options, scores, best = [], [], None
        for second in (False, True):  # a second go, with the judge's remarks, if nothing won the judge over
            tried = [{"pinned text": o["hook"], "voice": [g["narration"] for g in o["segments"]],
                      **{k: s.get(k) for k in ("about", "clear", "stay", "flaw")}} for s in scores for o in options if o["id"] == s["id"]]
            out = _ask(client, model, WRITER, ask + (
                "\n\nA test viewer was not won over by these (\"about\" is what they thought the video was about):\n"
                + json.dumps(tried, ensure_ascii=False) + "\nWrite 4 better ones that fix what lost them. If they were confused, use a simpler "
                "moment with fewer numbers and no terms a stranger wouldn't know." if second else ""))
            new = [o for o in out["openings"] if valid(o, short["segments"], custom)]
            print(f"openings: {len(new)} of {len(out['openings'])} usable")
            if not second:
                own = out.get("current_kind") if out.get("current_kind") in KINDS else "stakes"
                new.append({"kind": own, "hook": short.get("hook", ""), "replaces": min(2, len(short["segments"]) - 1),
                            "segments": short["segments"][:2], "sees": out.get("current_sees", ""), "own": True})
            for o in new:
                o["id"] = f"v{len(options) + 1}"
                options.append(o)
            scores += judge(client, model, new, short, results) if new else []
            best = choose(options, scores, recent)
            if best and float(next(s for s in scores if s["id"] == best["id"])["stay"]) >= 6:
                break
        best = best or choose(options, scores, recent, floor=0)  # none is really clear: the best of what there is
        if best and not best.get("own"):
            short["segments"] = best["segments"] + short["segments"][best["replaces"]:]
            short["hook"] = best["hook"]
        short["opening"] = best["kind"] if best else own
        print("opening used:", short["opening"], repr(short["segments"][0]["narration"]))
    except Exception as e:
        print("openings skipped, keeping the script's own:", e)


# ---------------- how earlier openings did ----------------

def report(rows):
    """Text for the prompts. rows: dicts with title, line, kind, views, and stay (0..1) or None."""
    if not rows:
        return ""
    rows = sorted(rows, key=lambda r: (-(r["stay"] or 0), -r["views"]))
    out = []
    for r in rows:
        stay = f"{r['stay']:.0%} still watching after 3 seconds, " if r["stay"] is not None else ""
        out.append(f"- {stay}{r['views']} views: \"{r['line'] or r['title']}\"" + (f" ({r['kind']})" if r["kind"] else ""))
    by = {}
    for r in rows:
        if r["kind"] and r["stay"] is not None:
            by.setdefault(r["kind"], []).append(r["stay"])
    means = {k: sum(v) / len(v) for k, v in by.items() if len(v) >= 3}
    if means:
        out.append("Average by kind: " + ", ".join(f"{k} {m:.0%} ({len(by[k])} Shorts)" for k, m in sorted(means.items(), key=lambda x: -x[1])))
    return "\n".join(out) + "\nOne Short proves little (topic and luck matter too): lean on what several of them share."


def results(state, n=20):
    """What real viewers did with our last Shorts that have been public for 2 days. Never breaks a run. Nothing is printed or saved: the
    repository and its logs are public."""
    try:
        from . import youtube
        due = datetime.now(timezone.utc) - timedelta(days=2)
        vids = [v for v in state["videos"] if v.get("yt_short_id") and datetime.fromisoformat(v["publish_at"]) <= due][-n:]
        info = youtube.shorts_info([v["yt_short_id"] for v in vids]) if vids else {}
        rows = []
        for v in vids:
            i = info.get(v["yt_short_id"])
            if i:
                o = v.get("opening") or {}
                rows.append({"title": v.get("short_title") or v["title"], "line": o.get("line"), "kind": o.get("kind"), "views": i["views"],
                             "stay": youtube.still_watching(v["yt_short_id"], i["secs"], v["publish_at"][:10], date.today().isoformat())})
        print(f"openings: learning from {len(rows)} Shorts, {sum(r['stay'] is not None for r in rows)} with viewer retention")
        return report(rows)
    except Exception as e:
        print("opening results skipped:", type(e).__name__)
        return ""


if __name__ == "__main__":
    opt = [{"id": "A", "kind": "dare"}, {"id": "B", "kind": "stakes"}, {"id": "C", "kind": "mishap"}]
    sc = [{"id": "A", "clear": 9, "stay": 6}, {"id": "B", "clear": 8, "stay": 8, "flaw": ""}, {"id": "C", "clear": 5, "stay": 10}]
    assert choose(opt, sc, [])["id"] == "B"  # C pulls hardest but is unclear
    assert choose(opt, sc, [], floor=0)["id"] == "C" and choose(opt, sc, ["stakes"])["id"] == "A" and choose(opt[1:], sc, ["stakes"])["id"] == "B"  # variety, unless it's the only good one
    assert choose(opt, [{**s, "flaw": "x"} for s in sc], []) is None
    seg = {"narration": "x", "visual": {"kind": "coins", "params": {}}}
    ok = {"kind": "dare", "hook": "h", "replaces": 1, "segments": [seg]}
    assert valid(ok, [seg] * 4) and not valid({**ok, "replaces": 3}, [seg] * 4) and not valid({**ok, "segments": []}, [seg] * 4)
    assert not valid({**ok, "segments": [{"narration": "x", "visual": {"kind": "text"}}]}, [seg] * 4)
    drawn = {"narration": "x", "visual": {"kind": "custom", "params": {}, "fallback": {"kind": "coins"}}}
    assert valid({**ok, "segments": [drawn]}, [seg] * 4) and not valid({**ok, "segments": [drawn]}, [seg] * 4, custom=False)
    rows = [{"title": "t", "line": "l", "kind": "dare", "views": 9, "stay": s} for s in (.2, .4, .6)] + [{"title": "old", "line": None, "kind": None, "views": 5, "stay": None}]
    assert "Average by kind: dare 40% (3 Shorts)" in report(rows) and report(rows).startswith("- 60% still") and report([]) == ""

    from unittest.mock import patch
    script = {"title": "T", "short": {"hook": "old?", "segments": [{**seg, "narration": n} for n in "abcd"]}}
    def fake(client, model, system, user):
        if system is WRITER:
            return {"current_kind": "dare", "openings": [{**ok, "kind": "mishap", "hook": "new?", "replaces": 2, "segments": [{**seg, "narration": "boom"}], "sees": "s"}]}
        return {"scores": [{"id": o["id"], "clear": 9, "stay": 9 if o["voice"][0] == "boom" else 3} for o in json.loads(user)]}
    with patch("pipeline.scriptgen._ask", fake):
        improve(None, script, "m")
    assert [s["narration"] for s in script["short"]["segments"]] == ["boom", "c", "d"] and script["short"]["hook"] == "new?" and script["short"]["opening"] == "mishap"

    weak = {"title": "T", "short": {"hook": "old?", "segments": [{**seg, "narration": n} for n in "abcd"]}}
    asked = []
    def slow(client, model, system, user):  # nothing wins at first: the writer gets the remarks and a second go
        if system is WRITER:
            asked.append(user)
            return {"openings": [{**ok, "segments": [{**seg, "narration": f"try{len(asked)}"}], "sees": "s"}]}
        return {"scores": [{"id": o["id"], "clear": 9, "stay": 9} if o["voice"][0] == "try2" else
                           {"id": o["id"], "clear": 9, "stay": 3, "flaw": "dull"} for o in json.loads(user)]}
    with patch("pipeline.scriptgen._ask", slow):
        improve(None, weak, "m")
    assert len(asked) == 2 and '"flaw": "dull"' in asked[1] and weak["short"]["segments"][0]["narration"] == "try2"
    before = json.dumps(script)
    with patch("pipeline.scriptgen._ask", side_effect=ValueError("bad reply")):
        improve(None, script, "m")
    assert json.dumps(script) == before
    print("ok")
