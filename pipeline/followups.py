"""Double down on winners: when one of our Shorts takes off, queue 2-3 related but distinct topics."""
import json
import os
from datetime import datetime, timedelta, timezone
from statistics import median

from .scriptgen import _ask


def winner(videos, views, now, min_ratio=3, min_views=500):
    """(video, views, usual) for the best Short that beat our usual views and has no follow-ups yet, or None.
    `views` maps public Short ids to view counts. Usual = the median of our other recent Shorts at least 2 days old."""
    recent = [v for v in videos if v.get("yt_short_id") in views][-20:]
    settled = {v["yt_short_id"] for v in recent if now - datetime.fromisoformat(v["publish_at"]) >= timedelta(days=2)}
    best = None
    for v in recent:
        n = views[v["yt_short_id"]]
        others = [views[i] for i in settled if i != v["yt_short_id"]]
        if "follow_ups" in v or len(others) < 3 or n < max(min_views, min_ratio * median(others)):
            continue
        if not best or n > best[1]:
            best = (v, n, median(others))
    return best


def enqueue(topics, new, after=""):
    """Put follow-ups in every other place, so two never run back to back. They start right after the queued topic that
    contains `after`, or at the front once that topic has been made."""
    at = next((i + 1 for i, t in enumerate(topics) if after and after in t), 0)
    for k, t in enumerate(new):
        topics.insert(at + 2 * k, t)


def ideas(video, views, usual, past_titles, queued, model):
    import anthropic
    from .scenes import CATALOG
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    out = _ask(client, model,
               "You plan videos for a YouTube channel that explains math, statistics and probability with animated "
               "simulations. One of its Shorts took off. Work out what likely pulled viewers in (the kind of question, the "
               "situation, the surprise), then suggest 2 or 3 follow-up topics for people who enjoyed it.\n"
               "- Each is its own idea: a different question, a different real thing on screen and a different answer. Never a "
               "part 2, a retelling, or the same puzzle with new numbers, and no two alike.\n"
               "- Each is a puzzle, paradox or surprising everyday question a non-student would want answered, even if the "
               "winner was about a school subject (the math is the answer, never the topic). Games, sports and money are good "
               "places to look when they fit.\n"
               "- Each works for someone who never saw the winner, fits in a Short under 60 seconds, and gives the correct "
               "answer with its number, checked. Skip puzzles that need lots of case counting.\n"
               "- No betting tips, real bookmakers, or betting sites and apps.\n"
               "- Name the real thing to show. Strongly prefer one of these scenes; custom can try to draw another, but may "
               "fail:\n" + CATALOG + '\nReturn ONLY JSON {"why": str, "topics": [str]}, each topic 1-3 sentences.',
               f"The Short that took off: \"{video.get('short_title') or video['title']}\" ({views:,} views; our usual is "
               f"{usual:,.0f}). Its topic: {video.get('topic', '')}\n\nAlready made: {past_titles}\n\nAlready queued: {queued}")
    print("follow-ups: why it worked:", out.get("why"))
    return check(client, model, [t for t in out["topics"] if isinstance(t, str)][:3])


def check(client, model, topics):
    """Re-solve each topic from scratch: the scriptwriter takes a topic's answer as given, so a wrong one must not get in."""
    out = _ask(client, model,
               "You are a strict math editor. Each item is a video topic with a claimed answer. Solve each one yourself from "
               "scratch, step by step, before you look at its claim (for a race or a waiting time, go through what happens after "
               "each outcome). Then return the topics in order: unchanged if everything in it is right; with the numbers and "
               "reasoning corrected if the true answer is still surprising; or null if the true answer makes it a dull video. "
               'Return ONLY JSON {"notes": [str], "topics": [str or null]}', json.dumps(topics))
    print("follow-ups: math check:", out.get("notes"))
    return [t for t in out["topics"] if isinstance(t, str)]


def add(cfg, state, topics, model):
    """Queue follow-ups for at most one winner per run. Never breaks a run."""
    try:
        from . import youtube
        ids = [v["yt_short_id"] for v in state["videos"] if v.get("yt_short_id")][-20:]
        won = winner(state["videos"], youtube.views(ids), datetime.now(timezone.utc), cfg.get("min_ratio", 3), cfg.get("min_views", 500))
        if not won:
            print("follow-ups: no new winner")
            return
        video, n, usual = won
        print(f"follow-ups: \"{video['title']}\" took off ({n} views, usual {usual:.0f})")
        new = ideas(video, n, usual, [v["title"] for v in state["videos"]], topics, model)
        enqueue(topics, new, cfg.get("after", ""))
        video["follow_ups"] = new
        print("follow-ups queued:\n" + "\n".join(f"- {t}" for t in new))
    except Exception as e:
        print("follow-ups skipped:", e)


if __name__ == "__main__":
    now = datetime(2026, 12, 28, tzinfo=timezone.utc)
    def v(i, day, **kw):
        return {"yt_short_id": i, "publish_at": f"2026-12-{day}T19:00:00+00:00", **kw}
    vids = [v("a", 19), v("b", 20), v("c", 21), v("d", 23), v("new", 27), {"title": "no short"}]
    n = {"a": 287, "b": 1019, "c": 314, "d": 27, "new": 9}
    assert winner(vids, n, now)[0]["yt_short_id"] == "b" and winner(vids, n, now)[2] == 287  # "new" isn't in the usual
    assert winner(vids, n, now, min_views=2000) is None and winner(vids, n, now, min_ratio=4) is None
    assert winner([{**x, "follow_ups": []} if x.get("yt_short_id") == "b" else x for x in vids], n, now) is None  # once each
    assert winner(vids, {**n, "new": 1500}, now)[0]["yt_short_id"] == "new"  # a fast start counts straight away
    assert winner(vids[:2], n, now) is None  # too few videos to know what's usual
    q = ["p1", "p2 best-of-7", "x", "y"]
    enqueue(q, ["f1", "f2", "f3"], "best-of-7")
    assert q == ["p1", "p2 best-of-7", "f1", "x", "f2", "y", "f3"]
    q = ["x", "y"]
    enqueue(q, ["f1", "f2", "f3"], "best-of-7")
    assert q == ["f1", "x", "f2", "y", "f3"]
    print("ok")
