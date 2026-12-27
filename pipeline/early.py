"""Catch math topics that are taking off but haven't peaked, so we can post within a day or two.

Free signals, each best-effort (a dead source never breaks a run):
  1. YouTube view speed: math videos from the last 2 days pulling far more views than their channel's average video.
  2. Rising searches: math terms in Google's daily trending searches, and YouTube autocomplete
     suggestions that weren't there on earlier runs.
  3. Early chatter: fast-climbing posts in rising on r/math, r/theydidthemath and r/puzzles.
Claude then picks the one flagged item (if any) that would make a strong video for this channel.
"""
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

import requests

UA = {"User-Agent": "mathbot-trend-scan/1.0"}
MATHY = re.compile(r"\b(math\w*|probab\w*|statistic\w*|paradox\w*|puzzle\w*|riddle|calculus|algebra|geometry|"
                   r"equation|theorem|proof|prime\w*|infinit\w*|pi|integral|derivative|matrix|lottery|monty hall|"
                   r"birthday problem|chess|sudoku|logic)\b", re.I)


def _age_h(iso, now):
    return max((now - datetime.fromisoformat(iso.replace("Z", "+00:00"))).total_seconds() / 3600, 1)


def youtube_speed(yt, queries, min_ratio=3, min_per_hour=500, hours=48):
    """Recent videos whose views already beat `min_ratio` x their channel's average video."""
    now = datetime.now(timezone.utc)
    since = (now - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = []
    for q in queries:  # ~100 quota units each
        res = yt.search().list(part="id", q=q, type="video", order="viewCount", publishedAfter=since,
                               maxResults=15, relevanceLanguage="en").execute()
        ids += [i["id"]["videoId"] for i in res.get("items", []) if i["id"]["videoId"] not in ids]
    vids = []
    for i in range(0, len(ids), 50):
        vids += yt.videos().list(part="snippet,statistics", id=",".join(ids[i:i + 50])).execute()["items"]
    chans = list({v["snippet"]["channelId"] for v in vids})
    avg = {}
    for i in range(0, len(chans), 50):
        for c in yt.channels().list(part="statistics", id=",".join(chans[i:i + 50])).execute()["items"]:
            s = c["statistics"]
            avg[c["id"]] = int(s.get("viewCount", 0)) / max(int(s.get("videoCount", 1)), 1)
    out = []
    for v in vids:
        views = int(v["statistics"].get("viewCount", 0))
        per_h = views / _age_h(v["snippet"]["publishedAt"], now)
        ratio = views / max(avg.get(v["snippet"]["channelId"], 0), 1)
        if per_h >= min_per_hour and ratio >= min_ratio:
            out.append({"source": "youtube", "title": v["snippet"]["title"], "score": per_h,
                        "note": f"{per_h:,.0f} views/hour, {ratio:.0f}x its channel's average ({v['snippet']['channelTitle']})"})
    return out


def google_trending(geo="US"):
    """Math-looking terms in Google's daily trending searches."""
    xml = requests.get(f"https://trends.google.com/trending/rss?geo={geo}", headers=UA, timeout=20).text
    ns = {"ht": "https://trends.google.com/trending/rss"}
    out = []
    for it in ET.fromstring(xml).iter("item"):
        title = it.findtext("title", "")
        news = " ".join(n.findtext("ht:news_item_title", "", ns) for n in it.findall("ht:news_item", ns))
        if MATHY.search(title + " " + news):
            traffic = it.findtext("ht:approx_traffic", "", ns)
            out.append({"source": "google", "title": title, "score": 0, "note": f"trending search, {traffic} searches; news: {news[:200]}"})
    return out


def autocomplete(seeds):
    """YouTube's suggestions for each seed term (free, no key)."""
    got = set()
    for s in seeds:
        r = requests.get("https://suggestqueries.google.com/complete/search",
                         params={"client": "firefox", "ds": "yt", "q": s}, headers=UA, timeout=20)
        got.update(x.lower() for x in r.json()[1])
    return got


def new_suggestions(now_seen, before):
    """Suggestions that appeared since earlier runs. The first run only records a baseline."""
    return [] if not before else sorted(now_seen - set(before))


def reddit_rising(subs, min_per_hour=20):
    """Posts in /rising climbing at least `min_per_hour` upvotes an hour."""
    # Reddit blocks GitHub's servers unless the request is signed in: a free "script" app at
    # reddit.com/prefs/apps gives the REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET secrets.
    host, headers = "https://www.reddit.com", dict(UA)
    if os.environ.get("REDDIT_CLIENT_ID"):
        tok = requests.post("https://www.reddit.com/api/v1/access_token", data={"grant_type": "client_credentials"},
                            auth=(os.environ["REDDIT_CLIENT_ID"], os.environ.get("REDDIT_CLIENT_SECRET", "")),
                            headers=UA, timeout=20).json()["access_token"]
        host, headers["Authorization"] = "https://oauth.reddit.com", f"bearer {tok}"
    r = requests.get(f"{host}/r/{'+'.join(subs)}/rising?limit=50&raw_json=1", headers=headers, timeout=20)
    r.raise_for_status()
    now = datetime.now(timezone.utc).timestamp()
    out = []
    for p in (c["data"] for c in r.json()["data"]["children"]):
        per_h = p["ups"] / max((now - p["created_utc"]) / 3600, 1)
        if per_h >= min_per_hour:
            out.append({"source": "reddit", "title": p["title"], "score": per_h,
                        "note": f"r/{p['subreddit']}, {per_h:.0f} upvotes/hour, {p['num_comments']} comments"})
    return out


def _try(name, fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except Exception as e:
        print(f"early trends: {name} skipped:", e)
        return []


def scan(cfg, state):
    """All flagged items. Updates state['autocomplete_seen'] (kept between runs)."""
    flagged = []
    try:
        from . import youtube
        flagged += _try("youtube", youtube_speed, youtube.client(), cfg.get("youtube_queries", []),
                        cfg.get("min_ratio", 3), cfg.get("min_views_per_hour", 500))
    except Exception as e:
        print("early trends: youtube skipped:", e)
    flagged += _try("google trends", google_trending)
    seen = _try("autocomplete", autocomplete, cfg.get("autocomplete_seeds", []))
    if seen:
        flagged += [{"source": "autocomplete", "title": s, "score": 0, "note": "new YouTube search suggestion"}
                    for s in new_suggestions(seen, state.get("autocomplete_seen"))]
        # shortcut: the seen set only grows, so a term that drops out and comes back isn't re-flagged
        state["autocomplete_seen"] = sorted(set(state.get("autocomplete_seen", [])) | seen)
    flagged += _try("reddit", reddit_rising, cfg.get("subreddits", []), cfg.get("min_reddit_per_hour", 20))
    return sorted(flagged, key=lambda f: -f["score"])[:25]


def pick(flagged, past_titles, model):
    """Claude's pick of a flagged item that would make a strong video, or None."""
    if not flagged:
        return None
    import anthropic
    from .scenes import CATALOG
    from .scriptgen import _ask
    out = _ask(anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"]), model,
               "You spot early math trends for a faceless YouTube channel that explains math, statistics and probability "
               "with animated simulations. From the items below, which are rising fast right now, choose the ONE that "
               "would make a strong video for this channel while interest is still climbing, or none. Only choose it if "
               "the math is real, there is a real thing viewers can watch act it out, and it is explainable with these visuals "
               "(strongly prefer a listed scene that shows the real thing; custom can try to draw another, but may fail):\n" + CATALOG +
               "\nSkip news with no math in it, homework help, memes, and anything we've already covered. Frame the topic "
               "as a puzzle, paradox or surprising question, and name the real thing to show. "
               'Return ONLY JSON {"topic": str or null, "why": str}',
               f"Already covered: {past_titles}\n\nRising now:\n" + "\n".join(f"- [{f['source']}] {f['title']} ({f['note']})" for f in flagged))
    print("early trends pick:", out.get("topic"), "-", out.get("why"))
    return out.get("topic") or None


if __name__ == "__main__":
    assert new_suggestions({"a", "b"}, None) == [] and new_suggestions({"a", "b"}, ["a"]) == ["b"]
    assert MATHY.search("Monty Hall problem goes viral") and not MATHY.search("Eagles vs Giants")
    print("ok")
