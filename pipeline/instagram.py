"""Instagram Reels via the Graph API (Business/Creator account linked to a Facebook Page).
Uses resumable upload so no public video hosting is needed."""
import os
import time

import requests

VER = os.environ.get("IG_GRAPH_VERSION", "v23.0")
G = f"https://graph.facebook.com/{VER}"


def publish_reel(path, caption):
    uid, tok = os.environ["IG_USER_ID"], os.environ["IG_ACCESS_TOKEN"]
    r = requests.post(f"{G}/{uid}/media", data={
        "media_type": "REELS", "upload_type": "resumable", "caption": caption[:2150],
        "share_to_feed": "true", "access_token": tok}, timeout=60)
    r.raise_for_status()
    cid = r.json()["id"]

    size = os.path.getsize(path)
    with open(path, "rb") as f:
        up = requests.post(f"https://rupload.facebook.com/ig-api-upload/{VER}/{cid}",
                           headers={"Authorization": f"OAuth {tok}", "offset": "0",
                                    "file_size": str(size)}, data=f, timeout=600)
    up.raise_for_status()

    for _ in range(60):  # wait for Instagram to process (up to ~10 min)
        s = requests.get(f"{G}/{cid}", params={"fields": "status_code,status",
                                               "access_token": tok}, timeout=30).json()
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") == "ERROR":
            raise RuntimeError(f"Instagram processing failed: {s}")
        time.sleep(10)
    else:
        raise TimeoutError("Instagram processing timed out")

    pub = requests.post(f"{G}/{uid}/media_publish",
                        data={"creation_id": cid, "access_token": tok}, timeout=60)
    pub.raise_for_status()
    return pub.json()["id"]
