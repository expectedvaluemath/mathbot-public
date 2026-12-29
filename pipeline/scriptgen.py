"""Write and fact-check scripts with Claude."""
import json
import os
import re

import anthropic

from . import openings
from .scenes import CATALOG
from .thumb import OBJECTS, SCENES

SYSTEM = """You write scripts for a faceless YouTube channel that explains statistics and
probability with animated simulations. Audience: curious students and gamers.

Rules:
- Teach one idea properly.
- Every video is a puzzle, paradox or surprising question a non-student would want answered, even when
  the math underneath is calculus or linear algebra (the math is the answer, never the topic).
- THE HOOK DECIDES EVERYTHING. Before writing, draft 3 different hooks silently and use the strongest.
  The first line puts the viewer inside a concrete everyday situation with a specific number and ends on
  a question they feel they can answer, e.g. "A game item drops 1 time in 100. Do 100 tries
  guarantee it?" or "A test is 90% accurate and you test positive. Are you sick?". No math
  vocabulary (derivative, matrix, theorem...) in the first sentence. Never open with a greeting, the
  channel name, a definition, or "In this video".
- THE FIRST FRAME EXPLAINS ITSELF, in the long video and the short. Most viewers decide within a second, often with the
  sound off, so someone who sees only the opening frame must be able to say what the thing is and what is being asked.
  The first visual shows the exact thing the question is about, large, with something happening right away (a coin
  lands, a pane shatters, a needle spins): a real-life scene if one fits, else a simulation or graph, never a "title"
  card. A crowd that opens a video has at most about 60 figures, so they read as people. The question on screen (the short's "hook", and the long video's first "header") names that
  thing and what's at stake, so it makes sense on its own: "18 glass steps. Cross by luck?", not "Could you do it?".
  The first sentence is short (about 12 words at most) and describes what is on screen; the question is asked by the
  second or third sentence. Never spend the opening on background.
- SHOW THE REAL THING. Explain with the real-life scenes in the catalog whenever one can act out what the line
  says: if the video is about crossing glass panes, the viewer watches someone jump and a pane shatter. The scene must be
  the video's actual subject, not a stand-in: a video about a dial shows a dial, one about a coastline shows a coast. When
  the catalog has no scene of the subject, use "custom" and describe it. Never represent the subject with generic boxes
  or bars; use crowd only for people, emails or parcels, and loot_boxes only when the topic is boxes, drops or a lottery. If the topic text names a chart, keep it for after
  the real thing. At least half the segments of the long video and of the short use real-life scenes, including the first one. A chart
  comes only after the viewer has seen the thing it measures, and the line says what connects them ("Each of those
  jumps is a coin flip, so..."). An abstract topic needs a real
  example that carries the whole video: pick the thing first, then write the lines around what it does.
- Real-life scenes, bar, drop_chance, law_of_large_numbers, clt_dice and birthday flow into each other: the
  shapes on screen turn into the next visual. Put them back to back, and keep text and equation for the few
  moments that need them, because those break the flow.
- Open a loop early ("by the end you'll see why your gut is wrong") and pay it off at the end.
- Change something every few seconds: keep segments short (1-2 sentences).
- Build the video as a few continuous visual threads, not a slideshow: when consecutive segments use the
  same graph-type visual (calculus, multivariable, linear_algebra), it stays on screen and only the overlay
  changes, and a new function morphs the existing graph/surface. Prefer ONE function or surface per thread
  and step through modes on it. An equation placed between two segments of the same thread is laid over the
  dimmed graph instead of cutting away, so put equations there rather than between unrelated visuals.
- SHORTS: the short's first visual is a real-life scene, or else a moving simulation or graph, never text or title. Its "hook" field
  (3-8 words, the question itself) stays pinned above the animation for the whole short, so it works with
  the sound off. For a puzzle, hold back the answer until about 70% of the way through, and just before the
  reveal one line dares viewers to lock in a guess (comments are for the closing question). Length: the shorter the better, because the
  breakout math Shorts run 23-55 s: 4-7 segments (25-45 s spoken) for one visual fact, and at most 60 s spoken
  for a puzzle. Cut steps, not clarity: if a puzzle can't be set up and solved clearly in 60 s, make the short
  about its single most surprising step and leave the full working to the long video.
- SERIES "We ran it 10,000 times": when a simulation visual shows the answer emerging, say so in the short
  ("We ran it 10,000 times."), not in the title.
- TITLES EARN THE CLICK, for the long video and the short. Silently draft 5 for each and use the one a bored
  person scrolling past would most want to tap. A good title opens one curiosity gap (a surprising claim, a gut
  feeling that's wrong, or a question about the viewer), reads instantly, and sounds like something a person
  would say. Don't give away the answer, don't stack a second fact or question on top, and cut words that add no
  pull. It must be true, and the video must pay it off.
  Weak (wordy, gives away the answer): "Positive on a 90% Accurate Test? 11 in 12 Are Healthy".
  Strong: "Tested Positive. Are You Sick?"
  Short and bare usually wins: about six words, often a plain question with one number ("How Many Suns to End
  Night?"). This is a target, not a cap: a longer title is fine when every word adds pull.
- CLARITY BEATS EVERYTHING ELSE, in the long video and the short. A new viewer must always know what
  question we're answering and why the current step helps. So: (1) the first 1-2 lines state the whole puzzle
  in plain words, as complete sentences; (2) the next line says what we're about to do ("Let's test
  1,000 people and see."); (3) one small step per segment, each one saying why it's next ("To see why, start
  with the people who are actually sick."); (4) never introduce the twist until the simple version is clearly settled; (5) the
  reveal restates the question and the answer together. Every visual has a label saying what it shows.
- END ON A REAL QUESTION, in the long video and the short (a different one in each). The last sentence is one short question
  (about 12 words at most) people will want to answer in the comments: what they would do, choose or bet, what they
  first guessed, or where they've seen this happen. Anyone can answer it without doing math, people would honestly
  disagree or have their own story, and it only makes sense for THIS video: "Would you still pay for try 101?", not "What
  do you think?". Settle the answer first; the question never reopens it, repeats the opening question, or teases
  something unexplained. Vary the kind of question from video to video, and don't reuse a recent one listed with the topic. Don't add
  "comment below", "like" or "subscribe", and never nudge anyone to really gamble.
- The short should loop smoothly (Shorts replay automatically): its last visual returns to the first one's kind and
  params, and the closing question is asked over it, so the replay picks up the same scene. If the question and the loop pull apart, keep the question clear. But its FIRST line is always a
  complete sentence that makes sense to someone who just arrived; never start mid-sentence. No outro, no
  "follow for more".
- Vary structure from video to video (puzzle-first, myth-busting, game example, real-world story).
- Plain spoken English, short sentences, no filler, no hype words.
- Every number you state must be mathematically correct. Prefer letting the simulation
  scenes show the numbers.
- Long-video segments may set "header" (the Short's hook already fills that spot): a short line pinned to the top of the screen until a later segment changes it.
  Use the key formula in mathtext between dollar signs (e.g. "$P(A|B) = \\frac{P(B|A)P(A)}{P(B)}$") or a
  2-4 word concept name ("birthday paradox"). On the first segment it is instead the video's question in 3-8 plain words,
  ending in "?" (see THE FIRST FRAME). Replace it once the answer gets going, then only when the idea changes.
- Each segment = one narration line (1-3 sentences) + one visual from this catalog
  (use the exact kind names and params):
""" + CATALOG + """

Return ONLY JSON:
{"title": str (per the TITLES rule; no course names like "Calculus 2"),
 "thumb_text": str (the thumbnail's words, at most 4 short ones, best 2 or 3: a question or claim that makes the viewer want the answer.
   Never the title repeated, never the answer, and it must be true. The last line is highlighted, so end on the surprising word: "BEST TEAM LOST?", "ALL SIXES?".
   The words and the picture make one point together: they name what is odd about what you see),
 "thumb_object": str or null (the thumbnail's picture. It must show the thing the TITLE is about, never something the video only uses to explain
   it: a video about walking to a wall gets the footprints, not the pizza it is explained with. Best is a scene where the puzzle is happening:
   """ + "; ".join(f"{k} = {d}" for k, d in SCENES.items()) + """. Otherwise one object:
   """ + "; ".join(f"{k} = {d}" for k, d in OBJECTS.items() if k not in SCENES) + """. Use null if none fits: the segment marked "thumb" is shown instead),
 "description": str (3-5 sentences + 3 hashtags),
 "tags": [str],
 "segments": [{"narration": str, "header": str (the question on the first segment, optional after), "visual": {"kind": str, "params": {...}, "fallback": {...} (custom only)},
               "thumb": true (on exactly ONE segment: the one whose visual shows the thing the title is about, for the thumbnail; never a chart)}],   // 12-20 segments, ~4-7 min
 "short": {"title": str (per the TITLES rule, worded differently from the long title),
           "hook": str (3-8 words, the question pinned on screen),
           "segments": [...]}   // standalone vertical cut, length per the SHORTS rule
}"""

CHECK = """You are a strict math editor. Check this video script for:
1) any mathematical or statistical error or misleading claim,
2) visuals whose params don't match the narration, or invalid kinds/params vs this catalog:
""" + CATALOG + """
Also flag and fix anything a first-time viewer would find confusing: a step that isn't explained, the
puzzle not stated in full at the start, or a line that starts mid-sentence.
The last sentence of the long video and of the short must be a question about this video's own subject that viewers can answer from
their own choice or experience, asked after the answer is settled. Fix it if it's missing, generic ("What do you think?"), or
the opening question again.
Look at the opening of the long video and of the short as someone who sees one frame without sound: the first visual and the
question on screen (first "header", or "hook") must together say what the thing is and what is being asked. Fix them if not.
The short's opening was picked for its pull and may start on a surprising moment before the setup: fix it only if it is false, unclear, gives away the
answer, repeats or contradicts the next line, or its visual can't show what it says, and keep its first line at most 8 words and just as gripping.
If the subject of the video is a real thing but the visuals show something generic (boxes, bars, a crowd) in its place, replace them
with its scene from the catalog, or with "custom".
Leave on purpose: real-life scenes used where a chart could also work; the short's first visual is a moving scene
(never text or title). If that first visual gives the answer away, swap in another non-text visual
(e.g. a bar of the naive options), never a text card.
Change a title only if it is false or misleading, and keep the replacement just as short and clickable.
Fix every problem, but do NOT rewrite the script: return only the changed values, each with its JSON path
(keys and list indexes), e.g. ["segments", 3, "narration"] or ["short", "segments", 0, "visual", "params"].
To add or remove segments, replace the whole list (["segments"]). Exactly one long-video segment has "thumb": true, the one whose
visual shows the thing the title is about (it becomes the thumbnail); fix that too if it marks a chart or a stand-in.
Fix thumb_text if it is false, gives away the answer or has over 4 words, and set thumb_object to null if it isn't what the title is about.
Return ONLY JSON: {"issues": [str], "fixes": [{"path": [str|int], "value": <new value>}]}  // [] if nothing to fix"""


def _apply(script, fixes):
    """Apply the fact-checker's path/value fixes in place; a bad path is skipped, never fatal."""
    for f in fixes:
        try:
            *parent, last = f["path"]
            obj = script
            for k in parent:
                obj = obj[k]
            obj[last] = f["value"]
        except (KeyError, IndexError, TypeError, ValueError):
            print("fact-check fix skipped (bad path):", f.get("path"))
    return script


def _json(text):
    """The JSON object in a reply, ignoring any prose around it. If the model corrects itself with a second
    object of the same shape, the last one wins. Raises ValueError if the first object is missing or broken."""
    out, end = json.JSONDecoder().raw_decode(text, text.index("{"))
    for m in re.finditer(r"\{", text):
        if m.start() >= end:
            try:
                obj, end = json.JSONDecoder().raw_decode(text, m.start())
            except ValueError:
                continue  # a brace in prose or LaTeX
            if out.keys() <= obj.keys():
                out = obj
    return out


def _ask(client, model, system, user, parse=_json):
    for retry in (True, False):
        # Thinking counts toward max_tokens: at 16000 it could use it all and leave no script, and at 64000 no drawing
        # code. It's only a cap (unused tokens are free), and one this high needs streaming.
        with client.messages.stream(model=model, max_tokens=128000, system=system,
                                    messages=[{"role": "user", "content": user}]) as stream:
            msg = stream.get_final_message()
        text = "".join(b.text for b in msg.content if b.type == "text")
        print(f"claude: stop={msg.stop_reason}, {msg.usage.output_tokens} output tokens")
        try:
            if msg.stop_reason != "end_turn":
                raise ValueError(f"reply stopped early: {msg.stop_reason}")
            return parse(text)
        except ValueError as e:
            print(f"claude: unusable reply ({e}); ends with: {text[-300:]!r}")
            if not retry:
                raise


TRENDS = """

What's working on YouTube right now. First, the videos doing best in this niche (views, views per day, length, title).
Then, from the breakout videos (the ones that beat their own channel's average), the hooks and video styles driving them:
{}
Before writing, decide which current hook formula and which current video style fit this topic best, and build
the video around them: the opening line and first visual, the short's on-screen hook, the title, thumb_text, the
structure and pacing. Express the style with our own visuals catalog and look; never copy their titles, topics or
wording. A trend never overrides the clarity or TITLES rules above."""


NOTES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "style_notes.md")


def write_script(topic, past_titles, model, trends="", closers=(), results="", recent=(), thumbs=()):
    """results, recent: how our earlier openings did and which kinds they were (see openings.py). thumbs: the last thumb_objects."""
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    # what the weekly competitor review found working; follow it unless it breaks the clarity or TITLES rules
    notes = open(NOTES).read() if os.path.exists(NOTES) else ""
    script = _ask(client, model, SYSTEM,
                  f"Topic: {topic}\nPrevious video titles (don't repeat their angle): {past_titles[-30:]}"
                  + (f"\nRecent closing questions (ask a different kind): {list(closers)[-10:]}" if closers else "")
                  + (f"\nThe last thumbnails (use a different thumb_object): {list(thumbs)}" if thumbs else "")
                  + (TRENDS.format(trends) if trends else "")
                  + (f"\n\nApply these house style notes (newest first matters most):\n{notes}" if notes else ""))
    openings.improve(client, script, model, results=results, recent=recent)
    # The checker sends back only its fixes, not a full copy of the script: far fewer output tokens.
    checked = _ask(client, model, CHECK, json.dumps(script, separators=(",", ":")))
    return _apply(script, checked.get("fixes", [])), checked.get("issues", [])


def _lean(obj):
    """JSON for a prompt, without the drawing code of custom scenes."""
    def strip(x):
        if isinstance(x, dict):
            return {k: strip(v) for k, v in x.items() if k != "code"}
        return [strip(v) for v in x] if isinstance(x, list) else x
    return json.dumps(strip(obj), separators=(",", ":"))


def refit(script, model, results="", recent=()):
    """Some custom scenes couldn't be drawn, so other visuals take their place: make the words fit what is really shown, and
    pick a new opening if the Short's lost its picture. Never breaks a run."""
    lost = []
    for part in (script, script["short"]):
        for i, seg in enumerate(part["segments"]):
            v = seg.get("visual") or {}
            if v.get("kind") == "custom" and not (v.get("params") or {}).get("code"):
                seg["visual"] = v.get("fallback") or {"kind": "text", "params": {"lines": []}}
                lost.append((part is not script, i))
    if not lost:
        return []
    try:
        client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        if any(short and i < 2 for short, i in lost):
            openings.improve(client, script, model, results=results, recent=recent, custom=False)
        checked = _ask(client, model, CHECK, _lean(script) + "\n\nSome scenes could not be drawn, so other visuals replaced them. The visuals above are "
                       "what viewers will see. Don't add \"custom\" visuals and leave the existing ones as they are; everywhere else, change any "
                       "narration, title, hook or header that talks about something not on screen (\"he\", \"this wall\"), or pick a better fitting visual.")
        _apply(script, checked.get("fixes", []))
        return checked.get("issues", [])
    except Exception as e:
        print("could not refit the script to its visuals:", e)
        return []


def next_topic(past_titles, model, trends=""):
    """Used when the topic queue is empty."""
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    out = _ask(client, model,
               "Suggest one new statistics/probability video topic, framed as a puzzle, paradox or surprising "
               "everyday question (not a course chapter), about a real thing viewers can watch happen on screen. It must be explainable with "
               "these visuals. Strongly prefer a topic whose real thing is one of the listed scenes; custom can try to draw another, but may fail:\n" + CATALOG + '\nReturn ONLY JSON {"topic": str}',
               f"Already covered: {past_titles}"
               + (f"\nPick something with the pull of what's trending:\n{trends}" if trends else ""))
    return out["topic"]


if __name__ == "__main__":
    s = {"title": "a", "segments": [{"narration": "x"}], "short": {"segments": [{"visual": {"params": {}}}]}}
    _apply(s, [{"path": ["segments", 0, "narration"], "value": "y"},
               {"path": ["short", "segments", 0, "visual", "params"], "value": {"n": 1}},
               {"path": ["segments", 9, "narration"], "value": "bad"}])
    assert s["segments"][0]["narration"] == "y" and s["short"]["segments"][0]["visual"]["params"] == {"n": 1}

    assert _json('Here: {"issues": [], "fixes": []}\n\nNote \\frac{1}{2} is right.') == {"issues": [], "fixes": []}
    assert _json('{"fixes": [1]}\n\nCorrected:\n{"fixes": [2]}\n{"path": []}') == {"fixes": [2]}
    for bad in ("no json", '{"segments": [{"a": 1}, {"b"'):  # never return a piece of a broken script
        try:
            _json(bad)
        except ValueError:
            continue
        raise AssertionError(bad)

    from types import SimpleNamespace as NS
    from unittest.mock import MagicMock, patch
    cus = lambda act, **p: {"narration": act, "visual": {"kind": "custom", "params": {"act": act, **p}, "fallback": {"kind": "coins", "params": {}}}}
    s = {"title": "t", "segments": [cus("a", code="js")], "short": {"segments": [cus("b"), cus("a", code="js"), cus("a", code="js")]}}
    with patch.object(openings, "improve") as best, patch(__name__ + "._ask", return_value={"issues": ["i"], "fixes": [{"path": ["title"], "value": "u"}]}) as ask, \
            patch("anthropic.Anthropic"), patch.dict(os.environ, ANTHROPIC_API_KEY="k"):
        assert refit(s, "m") == ["i"] and s["title"] == "u" and best.call_args.kwargs["custom"] is False
        assert s["short"]["segments"][0]["visual"]["kind"] == "coins" and s["short"]["segments"][1]["visual"]["params"]["code"] == "js"
        assert '"js"' not in ask.call_args.args[3] and refit(s, "m") == [] and ask.call_count == 1  # nothing lost: no calls
    def reply(stop, text):
        return NS(stop_reason=stop, usage=NS(output_tokens=1), content=[NS(type="text", text=text)])
    c = MagicMock()
    final = c.messages.stream.return_value.__enter__.return_value.get_final_message
    final.side_effect = [reply("max_tokens", ""), reply("end_turn", '{"topic": "x"}')]
    assert _ask(c, "m", "s", "u") == {"topic": "x"} and final.call_count == 2
    print("ok")
