"""Uploads the door lock Short, private until its publish time. Does nothing if the channel already has it."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from pipeline import youtube

TITLE = "Does a Stranger Have Your House Key?"
WHEN = "2027-01-01T23:00:00+00:00"
TEXT = """Inside a pin tumbler lock: why one pin is easy to beat, why five pins make 7,776 different keys, and why strangers can still end up with the same one.

The maths: with six possible heights per pin, five pins give 6 x 6 x 6 x 6 x 6 = 7,776 keys. Spread evenly over a million doors, that is about 129 doors for every key. Real locks vary in how many pins and heights they use, so this is a simplified lock.

Animated in 3D with Blender. Narration voiced with AI.

#math #howitworks #locks"""
TAGS = ["how locks work", "pin tumbler lock", "how it works", "math", "probability", "combinations", "3d animation", "keys"]

yt = youtube.client()
uploads = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
have = yt.playlistItems().list(part="snippet", playlistId=uploads, maxResults=50).execute()["items"]
old = [i["snippet"]["resourceId"]["videoId"] for i in have if i["snippet"]["title"] == TITLE]
vid = old[0] if old else youtube.upload(os.path.join(os.path.dirname(os.path.abspath(__file__)), "short.mp4"), TITLE, TEXT, TAGS, WHEN)
v = yt.videos().list(part="status,contentDetails", id=vid).execute()["items"][0]
print("already there:" if old else "uploaded:", vid, v["status"]["privacyStatus"], v["status"].get("publishAt"), v["contentDetails"]["duration"])
