"""YouTube Data API v3 upload (headless, via stored refresh token)."""
import os

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.readonly"]


def client(api="youtube", version="v3"):
    creds = Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"],
                        token_uri="https://oauth2.googleapis.com/token",
                        client_id=os.environ["YT_CLIENT_ID"],
                        client_secret=os.environ["YT_CLIENT_SECRET"], scopes=SCOPES)
    return build(api, version, credentials=creds, cache_discovery=False)


def upload(path, title, description, tags, publish_at_iso, synthetic=False, thumb=None):
    """Uploads as private with a scheduled publish time (your review window)."""
    yt = client()
    body = {
        "snippet": {"title": title[:100], "description": description[:4900],
                    "tags": tags[:15], "categoryId": "27"},  # 27 = Education
        "status": {"privacyStatus": "private", "publishAt": publish_at_iso,
                   "selfDeclaredMadeForKids": False, "containsSyntheticMedia": synthetic},
    }
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(path, chunksize=-1, resumable=True))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = resp["id"]
    if thumb:
        set_thumbnail(vid, thumb, yt)
    return vid


def set_thumbnail(vid, path, yt=None):
    try:  # needs a phone-verified channel; harmless if it fails
        (yt or client()).thumbnails().set(videoId=vid, media_body=MediaFileUpload(path)).execute()
        return True
    except Exception as e:
        print("thumbnail skipped:", e)
        return False


def shorts_info(ids):
    """{id: {"views", "secs"}} for those that are public."""
    from .trends import _secs
    items = client().videos().list(part="statistics,status,contentDetails", id=",".join(ids)).execute()["items"]
    return {i["id"]: {"views": int(i["statistics"].get("viewCount", 0)), "secs": _secs(i["contentDetails"]["duration"])}
            for i in items if i["status"]["privacyStatus"] == "public"}


def still_watching(video_id, secs, start, end, at=3):
    """Share of viewers still there `at` seconds in (YouTube's retention curve), or None if it has no data or the YouTube
    Analytics API isn't switched on for our Google project."""
    try:
        rows = client("youtubeAnalytics", "v2").reports().query(
            ids="channel==MINE", startDate=start, endDate=end, dimensions="elapsedVideoTimeRatio", metrics="audienceWatchRatio",
            filters=f"video=={video_id}").execute().get("rows") or []
        return float(min(rows, key=lambda r: abs(r[0] * secs - at))[1]) if rows and secs else None
    except Exception as e:  # say why, but no ids or numbers: the logs are public
        print("viewer retention not readable:", str(getattr(e, "reason", "") or type(e).__name__)[:40])
        return None


def views(ids):
    """{id: view count} for the ones that are public (up to 50 ids)."""
    return {k: v["views"] for k, v in shorts_info(ids).items()}


def is_public(video_id):
    """False if you deleted it or kept it private during review."""
    items = client().videos().list(part="status", id=video_id).execute().get("items", [])
    return bool(items) and items[0]["status"]["privacyStatus"] == "public"
