"""MathBot: fully automated stats/math channel.

  python run.py --demo          render the sample video locally (no API keys needed)
  python run.py                 daily job: publish due Reels, produce a new video if it's time
  python run.py --force         produce a new video now
  python run.py --no-upload     produce but don't upload (inspect files in out/)
"""
import argparse
import json
import os
import re
import shutil
from datetime import datetime, timedelta, timezone

import yaml

from pipeline import render, thumb, tts
from pipeline.scenes import SCENES

ROOT = os.path.dirname(os.path.abspath(__file__))
CFG = yaml.safe_load(open(os.path.join(ROOT, "config.yaml")))
STATE_PATH = os.path.join(ROOT, "state.json")
TOPICS_PATH = os.path.join(ROOT, "topics.yaml")
OUT = os.path.join(ROOT, "out")
OUTBOX = os.path.join(ROOT, "outbox")


def now():
    return datetime.now(timezone.utc)


def publish_slot(earliest):
    """First peak-viewer slot (US Eastern, from config) at or after `earliest`."""
    from zoneinfo import ZoneInfo
    et = ZoneInfo("America/New_York")  # DST-aware, so the slot stays at the same local hour
    hours = CFG.get("publish_hour_et", {"weekday": 14, "weekend": 11})
    t = earliest.astimezone(et)
    for d in range(8):
        day = t + timedelta(days=d)
        slot = day.replace(hour=hours["weekend" if day.weekday() >= 5 else "weekday"],
                           minute=0, second=0, microsecond=0)
        if slot >= t:
            return slot.astimezone(timezone.utc)


def load_state():
    return json.load(open(STATE_PATH)) if os.path.exists(STATE_PATH) else {"videos": []}


def save_state(s):
    json.dump(s, open(STATE_PATH, "w"), indent=2)


def slugify(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:60]


def sanitize(segments):
    for s in segments:
        v = s.get("visual") or {}
        if v.get("kind") == "custom" and not (v.get("params") or {}).get("code"):  # it couldn't be drawn
            v = s["visual"] = v.get("fallback") or {}
        if v.get("kind") not in SCENES or (v["kind"] == "custom" and not (v.get("params") or {}).get("code")):
            s["visual"] = {"kind": "text", "params": {"lines": []}}
        p = s["visual"].setdefault("params", {})
        for k in ("games", "flips", "rolls"):
            if k in p and s["visual"]["kind"] not in ("coins", "dice"):  # those show each toss, so small counts are right
                p[k] = max(50, min(int(p[k]), 20000))
    return segments


def pick_music(workdir):
    """A random track from music/ (add YouTube Audio Library files there); else a generated one."""
    import random
    mdir = os.path.join(ROOT, "music")
    tracks = [os.path.join(mdir, f) for f in os.listdir(mdir) if f.lower().endswith((".mp3", ".wav", ".m4a"))] \
        if os.path.isdir(mdir) else []
    if tracks:
        return random.choice(tracks)
    path = os.path.join(workdir, "music.wav")
    render.ambient_music(90, path, seed=random.randrange(1000))  # looped by ffmpeg
    return path


def make_videos(script, workdir, silent=False):
    os.makedirs(workdir, exist_ok=True)
    results = {}
    brand = CFG.get("channel_name", "")
    for fmt, segs in (("long", script["segments"]), ("vertical", script["short"]["segments"])):
        segs = sanitize(segs)
        d = os.path.join(workdir, fmt)
        os.makedirs(d, exist_ok=True)
        short = fmt == "vertical"  # Shorts talk faster with tighter gaps, like the top math Shorts (~3.3 words/s)
        rate = CFG["tts"].get("rate_short" if short else "rate", 1.29 if short else 1.18)
        pad = CFG["tts"].get("pad_short", 0.15) if short else render.PAD
        try:
            clips, durs = tts.speak_all(segs, d, CFG["tts"]["provider"], CFG["tts"]["voice"], silent, rate, pad)
        except Exception as e:
            if not silent and not CFG["tts"].get("allow_silent_fallback"):
                raise
            print("TTS unavailable, rendering silent timing track:", e)
            clips, durs = tts.speak_all(segs, d, silent=True, pad=pad)
        wav = os.path.join(d, "narration.wav")
        render.build_audio(clips, durs, wav)
        mp4 = os.path.join(workdir, f"{fmt}.mp4")
        try:
            from pipeline import manim_render
            silent_mp4 = manim_render.render(segs, durs, os.path.join(d, "silent.mp4"), fmt, CFG.get("fps", 30), brand=brand,
                                             header=script["short"].get("hook", "") if short else "")
            results[fmt + "_clean"] = silent_mp4  # no burned captions: better thumbnail frames
            results[fmt + "_stills"] = render.stills(silent_mp4)
            print(f"{fmt}: picture stands still at [start, seconds]:", results[fmt + "_stills"] or "never")
            render.finalize(silent_mp4, wav, pick_music(d), segs, durs, fmt, mp4, CFG.get("music_volume", 0.22), pad)
        except Exception:
            import traceback
            traceback.print_exc()
            print("Manim render failed; falling back to the simple renderer")
            render.render(segs, durs, wav, mp4, fmt, CFG.get("fps", 30), brand=brand)
        results[fmt] = mp4
        print(f"rendered {mp4} ({sum(durs):.0f}s)")
    results["thumb"] = os.path.join(workdir, "thumb.png")
    try:
        words, thing = script.get("thumb_text") or script["title"], script.get("thumb_object")
        fits = lambda: silent or thumb.fits(results["thumb"], script["title"], CFG["model"])  # silent: a render test without API calls
        if thing in thumb.OBJECTS:
            thumb.design(words, results["thumb"], thing)
            if fits():
                return results
        clip, seg = results.get("long_clean", results["long"]), render.thumb_segment(script["segments"])
        if seg and "long_clean" in results:  # the subject alone: no labels, and few frames so it's quick
            from pipeline import manim_render
            clip = manim_render.render([seg], [8], os.path.join(workdir, "subject.mp4"), "long", 5, plain=True)
        thumb.design(words, results["thumb"], picture=render.best_frame(clip, results["thumb"]))
        if not fits():
            raise ValueError("no picture shows what the title is about")
    except Exception as e:  # never lose a video over its thumbnail
        print("thumbnail design failed, text only:", e)
        render.thumbnail(script.get("thumb_text") or script["title"], results["thumb"])
    return results


def listen_to(files, script):
    """What Gemini hears going wrong in each video. Advice only: it never stops a video."""
    if not os.environ.get("GEMINI_API_KEY"):
        return {}
    from pipeline import listen
    heard = {}
    for fmt, segs in (("long", script["segments"]), ("vertical", script["short"]["segments"])):
        try:
            heard[fmt] = listen.check(files[fmt], "\n".join(s["narration"] for s in segs))
            for p in heard[fmt]:
                print(f"::warning::{fmt} video sounds wrong at {p['second']} s ({p['severity']}): {p['what']}")
        except Exception as e:
            print(f"Gemini could not listen to the {fmt} video:", e)
    return heard


def publish_due(state):
    from pipeline import instagram, youtube
    for v in state["videos"]:
        if v.get("ig_status") != "pending" or datetime.fromisoformat(v["ig_due"]) > now():
            continue
        if not youtube.is_public(v["yt_short_id"]):
            v["ig_status"] = "skipped (YouTube video not public — you vetoed it)"
        else:
            caption = f"{v['short_title']}\n\nFull video on YouTube: {CFG.get('channel_name','')}\n" \
                      + " ".join(CFG.get("hashtags", []))
            v["ig_media_id"] = instagram.publish_reel(v["ig_file"], caption)
            v["ig_status"] = "published"
            os.remove(v["ig_file"])
        print(v["slug"], "->", v["ig_status"])


def produce(state, upload=True):
    from pipeline import scriptgen, trends
    model = CFG["model"]
    saved = os.environ.get("SCRIPT")  # a reviewed script file: skip research and writing, just make the video
    trend = trends.get(CFG["trend_queries"], CFG.get("style_queries", []), model) if CFG.get("trend_queries") and not saved else ""
    print("trending in niche (topics, hooks, styles):\n" + (trend or "(none)"))
    past = [v["title"] for v in state["videos"]]
    topics = yaml.safe_load(open(TOPICS_PATH)) or []
    if not saved and not os.environ.get("TOPIC") and CFG.get("follow_ups", {}).get("enabled"):
        from pipeline import followups
        followups.add(CFG["follow_ups"], state, topics, model)
    hot = None
    if not saved and not os.environ.get("TOPIC") and CFG.get("early_trends", {}).get("enabled"):
        from pipeline import early
        flagged = early.scan(CFG["early_trends"], state)
        print("rising now:\n" + ("\n".join(f"- [{f['source']}] {f['title']} ({f['note']})" for f in flagged) or "(none)"))
        hot = early.pick(flagged, past, model)  # jumps the queue; the queue itself is untouched
    if saved:
        script, issues = json.load(open(os.path.join(ROOT, saved))), []
        topic = script["title"]
    else:
        topic = os.environ.get("TOPIC") or hot or (topics.pop(0) if topics else scriptgen.next_topic(past, model, trend))
        print("topic:", topic, "(early trend)" if hot else "")
        from pipeline import openings
        results, recent = openings.results(state), [v["opening"]["kind"] for v in state["videos"] if v.get("opening")]
        script, issues = scriptgen.write_script(topic, past, model, trend, [v["closing"] for v in state["videos"] if v.get("closing")],
                                                results=results,
                                                recent=recent, thumbs=[v["thumb"] for v in state["videos"][-4:] if v.get("thumb")])
    print("fact-check fixed:", issues)
    missing = []
    if not saved:  # a saved script already carries its drawing code
        from pipeline import custom
        missing = custom.build(script, topic, model)
        refits = scriptgen.refit(script, model, results, recent)
        print("fitted to its visuals:", refits)
        issues += refits
    slug = slugify(script["title"])
    work = os.path.join(OUT, slug)
    os.makedirs(work, exist_ok=True)
    json.dump(script, open(os.path.join(work, "script.json"), "w"), indent=2)
    open(os.path.join(work, "trends.txt"), "w").write(trend)
    files = make_videos(script, work)
    heard = listen_to(files, script)
    yaml.safe_dump(topics, open(TOPICS_PATH, "w"), allow_unicode=True)

    entry = {"slug": slug, "title": script["title"], "short_title": script["short"]["title"],
             "opening": {"kind": script["short"].get("opening"), "line": script["short"]["segments"][0]["narration"]},
             "closing": script["short"]["segments"][-1]["narration"],
             "thumb": script.get("thumb_object"),
             "still_stretches": {f: files.get(f + "_stills", []) for f in ("long", "vertical")},
             "topic": topic, "early_trend": bool(hot), "produced": now().isoformat(), "fact_check_issues": issues, "heard": heard, "scenes_not_drawn": missing}
    if upload:
        from pipeline import youtube
        # a saved script was already reviewed as a test render, so it takes the next slot
        pub = publish_slot(now() + timedelta(hours=1 if saved else CFG["review_hours"]))
        syn = CFG.get("declare_synthetic", False)
        desc = script["description"] + "\n\n" + CFG.get("description_footer", "")
        entry["yt_long_id"] = youtube.upload(files["long"], script["title"], desc,
                                             script.get("tags", []), pub.isoformat(), syn, files["thumb"])
        entry["yt_short_id"] = youtube.upload(files["vertical"], script["short"]["title"],
                                              desc, script.get("tags", []), pub.isoformat(), syn)
        entry["publish_at"] = pub.isoformat()
        if CFG.get("instagram", True):
            os.makedirs(OUTBOX, exist_ok=True)
            entry["ig_file"] = shutil.copy(files["vertical"], os.path.join(OUTBOX, f"{slug}.mp4"))
            entry["ig_due"] = (pub + timedelta(hours=1)).isoformat()
            entry["ig_status"] = "pending"
        print(f"YouTube: https://youtu.be/{entry['yt_long_id']} goes public {pub} UTC")
    old = [v for v in state["videos"] if v["slug"] == slug]
    if saved and old:  # a remake replaces the old entry and keeps its date, so today's daily video still runs
        entry["produced"] = old[-1]["produced"]
        state["videos"] = [v for v in state["videos"] if v["slug"] != slug]
    state["videos"].append(entry)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--thumbs", action="store_true", help="add thumbnails to already-uploaded long videos")
    a = ap.parse_args()

    if a.thumbs:
        from pipeline import youtube
        os.makedirs(OUT, exist_ok=True)
        for v in load_state()["videos"]:
            if v.get("yt_long_id"):
                path = os.path.join(OUT, f"{v['slug']}-thumb.png")
                render.thumbnail(v["title"], path)  # videos aren't kept after upload, so text only
                print(v["title"], "->", youtube.set_thumbnail(v["yt_long_id"], path))
        return

    if a.demo:
        script = json.load(open(os.path.join(ROOT, "demo_script.json")))
        make_videos(script, os.path.join(OUT, "demo"), silent=bool(os.environ.get("SILENT")))
        return

    state = load_state()
    if not a.no_upload:
        publish_due(state)
        save_state(state)
    last = max((datetime.fromisoformat(v["produced"]) for v in state["videos"]), default=None)
    if a.force or last is None or now() - last >= timedelta(days=CFG["produce_every_days"], hours=-6):
        produce(state, upload=not a.no_upload)
        save_state(state)
    else:
        print("Not time for a new video yet.")


if __name__ == "__main__":
    main()
