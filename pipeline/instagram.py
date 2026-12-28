"""Posts each Short to Instagram as a Reel, once the Short is public on YouTube.

  python -m pipeline.instagram     post the Reels that are due (.github/workflows/instagram.yml, daily)

Uses the Instagram API with Unified Login: a professional account, no Facebook Page. The only secret is IG_ACCESS_TOKEN.
Until it's posted, the video waits in a draft GitHub release: only people who can push to the repo can see those."""
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

import requests

VER = "v27.0"
G = f"https://graph.facebook.com/{VER}"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_PER_RUN = 2  # a backlog clears one extra Reel a day instead of flooding the account


def _call(method, url, auth="Bearer", timeout=60, headers=None, **kw):
    """The logs are public: the token goes in a header, never the URL, and errors show only Instagram's message."""
    r = requests.request(method, url, timeout=timeout, **kw,
                         headers={"Authorization": f"{auth} {os.environ['IG_ACCESS_TOKEN']}", **(headers or {})})
    try:
        body = r.json()
    except ValueError:
        body = {}
    if not r.ok or "error" in body:
        err = body.get("error") or body.get("debug_info") or {}
        raise RuntimeError(f"Instagram said {r.status_code}: {err.get('message', 'no details')}")
    return body


def _gh(*args):
    subprocess.run(["gh", "release", *args], cwd=ROOT, check=True)


def _tag(short_id):
    return f"reel-{short_id}"


def keep(path, short_id):
    """Store the Short until its Reel is due, in the exact format Instagram documents (128k audio, no edit list, which rules out B-frames)."""
    with tempfile.TemporaryDirectory() as d:
        reel = os.path.join(d, "reel.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-c:v", "libx264", "-crf", "16", "-bf", "0",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-use_editlist", "0", "-movflags", "+faststart", reel], check=True)
        _gh("create", _tag(short_id), reel, "--draft", "--title", _tag(short_id), "--notes", "Waiting to be posted as a Reel")


def publish_reel(path, caption):
    accounts = _call("GET", f"{G}/me/assigned_instagram_accounts", params={"fields": "id"})["data"]
    if len(accounts) != 1:
        raise RuntimeError(f"the token must cover exactly one Instagram account, not {len(accounts)}")
    uid = accounts[0]["id"]
    # is_ai_generated: Instagram requires its AI label on realistic AI voiceovers and stops recommending unlabeled ones
    cid = _call("POST", f"{G}/{uid}/media", data={"media_type": "REELS", "upload_type": "resumable", "caption": caption[:2150],
                                                  "share_to_feed": "true", "is_ai_generated": "true"})["id"]
    with open(path, "rb") as f:
        _call("POST", f"https://rupload.facebook.com/ig-api-upload/{VER}/{cid}", auth="OAuth", timeout=600, data=f,
              headers={"offset": "0", "file_size": str(os.path.getsize(path))})

    def status():
        return _call("GET", f"{G}/{cid}", params={"fields": "status_code"}).get("status_code")

    for _ in range(40):  # Instagram processes the video first (up to ~10 min)
        s = status()
        if s == "FINISHED":
            break
        if s in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram could not process the video ({s})")
        time.sleep(15)
    else:
        raise TimeoutError("Instagram processing timed out")
    try:
        return _call("POST", f"{G}/{uid}/media_publish", data={"creation_id": cid})["id"]
    except Exception:
        if status() == "PUBLISHED":  # the answer got lost but the Reel is up: posting again would duplicate it
            return None
        raise


def publish_due(state, cfg, save):
    """Post what's due, oldest first. Returns how many failed; those stay pending and are tried again next run."""
    from . import youtube
    now = datetime.now(timezone.utc)
    due = [v for v in state["videos"] if v.get("ig_status") == "pending" and datetime.fromisoformat(v["ig_due"]) <= now]
    posted = failed = 0
    for v in due:
        if posted + failed == MAX_PER_RUN:
            break
        try:
            if not youtube.is_public(v["yt_short_id"]):
                v["ig_status"] = "skipped (Short not public on YouTube)"
            else:
                caption = f"{v['short_title']}\n\nFull video on YouTube: {cfg['channel_name']}\n" + " ".join(cfg.get("hashtags", []))
                with tempfile.TemporaryDirectory() as d:
                    _gh("download", _tag(v["yt_short_id"]), "--dir", d)
                    v["ig_media_id"] = publish_reel(os.path.join(d, "reel.mp4"), caption)
                v["ig_status"] = "published"
                posted += 1
        except Exception as e:
            print(v["slug"], "-> will retry next run:", e)
            failed += 1
            continue
        save(state)
        print(v["slug"], "->", v["ig_status"])
        try:
            _gh("delete", _tag(v["yt_short_id"]), "--yes")
        except Exception as e:
            print("draft release not deleted:", e)
    return failed


def main():
    import yaml
    if not os.environ.get("IG_ACCESS_TOKEN"):
        print("Instagram isn't connected yet (no IG_ACCESS_TOKEN secret), so nothing is posted.")
        return
    path = os.path.join(ROOT, "state.json")

    def save(s):
        json.dump(s, open(path, "w"), indent=2)
    failed = publish_due(json.load(open(path)), yaml.safe_load(open(os.path.join(ROOT, "config.yaml"))), save)
    if failed:
        sys.exit(f"{failed} Reel(s) not posted")  # a red run makes GitHub email the owner


if __name__ == "__main__":
    main()
