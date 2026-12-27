"""YouTube Data API v3 upload (headless, via stored refresh token)."""
import os

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.readonly"]


def client():
    creds = Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"],
                        token_uri="https://oauth2.googleapis.com/token",
                        client_id=os.environ["YT_CLIENT_ID"],
                        client_secret=os.environ["YT_CLIENT_SECRET"], scopes=SCOPES)
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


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


def views(ids):
    """{id: view count} for the ones that are public (up to 50 ids)."""
    items = client().videos().list(part="statistics,status", id=",".join(ids)).execute().get("items", [])
    return {i["id"]: int(i["statistics"].get("viewCount", 0)) for i in items if i["status"]["privacyStatus"] == "public"}


def is_public(video_id):
    """False if you deleted it or kept it private during review."""
    items = client().videos().list(part="status", id=video_id).execute().get("items", [])
    return bool(items) and items[0]["status"]["privacyStatus"] == "public"
