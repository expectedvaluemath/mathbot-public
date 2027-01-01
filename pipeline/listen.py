"""Gemini listens to a finished video and lists what sounds wrong. Needs GEMINI_API_KEY (the free tier is enough).
python -m pipeline.listen video.mp4 [narration.txt]"""
import base64, json, os, subprocess, sys, time

import requests

URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent"
# It hears lost and garbled words well; it missed a planted beep and a music track the user found annoying, so no music rating.
ASK = """This is the complete sound of a short YouTube video: one AI narrator, background music and sound effects.
Listen as a picky viewer. List only what you can actually hear going wrong: a mispronounced or garbled word, an odd pause,
a harsh or too loud sound, music that drowns the voice, an effect that sounds out of place.
Give the second where each starts. Go through it second by second, including every beep, click and garbled word."""
S = {"type": "STRING"}
SCHEMA = {"type": "ARRAY", "items": {"type": "OBJECT", "required": ["second", "what", "severity"], "properties": {
    "second": {"type": "NUMBER"}, "what": S, "severity": {"type": "STRING", "enum": ["minor", "serious"]}}}}


def check(path, narration=""):
    mp3 = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-b:a", "96k", "-f", "mp3", "-"],
                         check=True, capture_output=True).stdout  # Gemini mixes to mono anyway; 20 MB a request = about 20 min
    text = ASK + (f"\n\nThe narrator should say exactly this:\n{narration}" if narration else "")
    body = {"contents": [{"parts": [{"text": text}, {"inline_data": {"mime_type": "audio/mp3", "data": base64.b64encode(mp3).decode()}}]}],
            "generation_config": {"response_mime_type": "application/json", "response_schema": SCHEMA}}
    for wait in (20, 60, 180, 300, 0):  # the free tier is sometimes busy for minutes
        r = requests.post(URL, headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, json=body, timeout=300)
        if r.status_code not in (429, 500, 503) or not wait:
            break
        time.sleep(wait)
    if not r.ok:
        raise RuntimeError(f"Gemini said {r.status_code}: {r.text[:500]}")
    return json.loads("".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"]))


if __name__ == "__main__":
    print(json.dumps(check(sys.argv[1], open(sys.argv[2]).read() if len(sys.argv) > 2 else ""), indent=1))
