"""What's working in our niche right now: topics, and the hooks and video styles behind the breakout videos."""
import os
import re
from datetime import datetime, timedelta, timezone


def _secs(iso):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    h, mi, s = (int(x or 0) for x in m.groups()) if m else (0, 0, 0)
    return h * 3600 + mi * 60 + s


def _fmt(n):
    return f"{n / 1e6:.1f}M" if n >= 1e6 else f"{n / 1e3:.0f}k" if n >= 1e3 else str(int(n))


def top_videos(yt, queries, days=60, limit=20):
    """Top videos for the queries from the last `days`, ranked by views per day.
    `outlier` = views / the channel's average video: high means the video itself (hook, format) did the work,
    not the channel's size. Costs ~100 API quota units per query (daily quota is 10,000)."""
    now = datetime.now(timezone.utc)
    since = (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = []
    for q in queries:
        res = yt.search().list(part="id", q=q, type="video", order="viewCount", publishedAfter=since,
                               maxResults=15, relevanceLanguage="en").execute()
        ids += [i["id"]["videoId"] for i in res.get("items", []) if i["id"]["videoId"] not in ids]
    vids = []
    for i in range(0, len(ids), 50):
        vids += yt.videos().list(part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50])).execute()["items"]
    chans, avg = list({v["snippet"]["channelId"] for v in vids}), {}
    for i in range(0, len(chans), 50):  # 1 quota unit per 50 channels
        for c in yt.channels().list(part="statistics", id=",".join(chans[i:i + 50])).execute()["items"]:
            s = c["statistics"]
            avg[c["id"]] = int(s.get("viewCount", 0)) / max(int(s.get("videoCount", 1)), 1)
    rows = []
    for v in vids:
        t = v["snippet"]["title"]
        if sum(c.isascii() for c in t) < 0.9 * len(t) - 3:  # skip non-English titles (emoji allowed)
            continue
        views = int(v["statistics"].get("viewCount", 0))
        age = max((now - datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))).days, 1)
        rows.append({"id": v["id"], "title": t, "channel": v["snippet"]["channelTitle"], "views": views,
                     "per_day": views / age, "secs": _secs(v["contentDetails"]["duration"]),
                     "outlier": views / max(avg.get(v["snippet"]["channelId"], 0), 1),
                     "desc": v["snippet"].get("description", "").strip().split("\n")[0][:200]})
    return sorted(rows, key=lambda r: -r["per_day"])[:limit]


def summary(rows):
    return "\n".join(f"- {_fmt(r['views'])} views ({_fmt(r['per_day'])}/day), {r['secs'] // 60}:{r['secs'] % 60:02d}, "
                     f"\"{r['title']}\" ({r['channel']})" for r in rows)


def breakouts(rows, n=8, min_outlier=2):
    """The videos that beat their own channel's average the most: where the hook and style did the work."""
    return sorted((r for r in rows if r.get("outlier", 0) >= min_outlier), key=lambda r: -r["outlier"])[:n]


STYLE = """You study breakout YouTube videos (long and Shorts) so a faceless math channel can borrow what's working
right now. Each video below beat its own channel's average by the given factor, so its packaging and format,
not the channel's size, drove the views. You get each one's thumbnail, title, length and description opening.

Work out the current patterns, not timeless advice:
- hooks: the opening move each uses (title wording, the claim or question, the number, what the thumbnail
  shows and says). Write each as a reusable formula with one example rewritten for a probability/math puzzle.
- styles: the video style/format (e.g. one continuous simulation, countdown/ranking, "I tried it 10,000 times",
  real-world scene then the math, on-screen question that stays up, a fast race/comparison, a perfect loop),
  plus pacing and length that's working for long videos vs Shorts.
Only report a pattern you can see in at least two of the videos. Return ONLY JSON:
{"hooks": [{"formula": str, "example": str, "seen_in": int}],
 "styles": [{"style": str, "how_to_use": str, "seen_in": int}],
 "thumbnails": str (what the breakout thumbnails have in common, one sentence)}"""


def styles(rows, model):
    """Claude's read of the hooks and styles behind the breakout videos, as prompt text. '' if none."""
    rows = breakouts(rows)
    if len(rows) < 2:
        return ""
    import anthropic
    from .scriptgen import _json
    content = []
    for r in rows:
        content += [{"type": "image", "source": {"type": "url", "url": f"https://i.ytimg.com/vi/{r['id']}/hqdefault.jpg"}},
                    {"type": "text", "text": f"{r['outlier']:.0f}x its channel's average, {_fmt(r['views'])} views, "
                                             f"{r['secs'] // 60}:{r['secs'] % 60:02d}{' (Short)' if r['secs'] <= 180 else ''}, "
                                             f"\"{r['title']}\" - {r['desc']}"}]
    msg = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"]).messages.create(
        model=model, max_tokens=8000, system=STYLE, messages=[{"role": "user", "content": content}])
    return brief(_json("".join(b.text for b in msg.content if b.type == "text")))


def brief(out):
    lines = ["Hooks working now:"] + [f"- {h['formula']} (e.g. \"{h['example']}\"; {h.get('seen_in', '?')} breakouts)"
                                      for h in out.get("hooks", [])]
    lines += ["Video styles working now:"] + [f"- {s['style']}: {s['how_to_use']} ({s.get('seen_in', '?')} breakouts)"
                                              for s in out.get("styles", [])]
    if out.get("thumbnails"):
        lines.append("Thumbnails: " + out["thumbnails"])
    return "\n".join(lines)


def get(queries, style_queries=(), model=None):
    """Top niche videos, plus the hooks/styles of breakout videos (from niche + style_queries).
    Never breaks a run: each part returns '' if it fails."""
    try:
        from . import youtube
        yt = youtube.client()
        rows = top_videos(yt, queries)
        extra = top_videos(yt, style_queries) if style_queries else []
    except Exception as e:
        print("trend research skipped:", e)
        return ""
    text = summary(rows)
    if model:
        try:
            seen = {r["id"] for r in rows}
            text += "\n\n" + styles(rows + [r for r in extra if r["id"] not in seen], model)
        except Exception as e:
            print("style/hook research skipped:", e)
    return text.strip()


if __name__ == "__main__":
    assert _secs("PT1H2M3S") == 3723 and _secs("PT45S") == 45 and _secs("P0D") == 0
    assert summary([{"title": "T", "channel": "C", "views": 1_500_000, "per_day": 2500, "secs": 42}]) \
        == '- 1.5M views (2k/day), 0:42, "T" (C)'
    assert [r["id"] for r in breakouts([{"id": "a", "outlier": 1}, {"id": "b", "outlier": 9}, {"id": "c", "outlier": 3}])] == ["b", "c"]
    assert brief({"hooks": [{"formula": "F", "example": "E", "seen_in": 3}], "styles": [{"style": "S", "how_to_use": "U", "seen_in": 2}],
                  "thumbnails": "T"}) == 'Hooks working now:\n- F (e.g. "E"; 3 breakouts)\nVideo styles working now:\n- S: U (2 breakouts)\nThumbnails: T'
    print("ok")
