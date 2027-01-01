"""python post.py NAME: uploads samples/NAME/short.mp4 as its post.json says, private until its publish time. Does nothing if the channel already has it."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from pipeline import youtube

NAME = sys.argv[1]; HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), NAME)
P = json.load(open(os.path.join(HERE, "post.json")))

yt = youtube.client()
uploads = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
have = yt.playlistItems().list(part="snippet", playlistId=uploads, maxResults=50).execute()["items"]
old = [i["snippet"]["resourceId"]["videoId"] for i in have if i["snippet"]["title"] == P["title"]]
vid = old[0] if old else youtube.upload(os.path.join(HERE, "short.mp4"), P["title"], P["text"], P["tags"], P["when"])
v = yt.videos().list(part="status,contentDetails", id=vid).execute()["items"][0]
print("already there:" if old else "uploaded:", vid, v["status"]["privacyStatus"], v["status"].get("publishAt"), v["contentDetails"]["duration"])
