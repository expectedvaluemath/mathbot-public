"""Text-to-speech. Default: edge-tts (free, no key). Optional: ElevenLabs or OpenAI."""
import asyncio
import os
import subprocess
import time

import requests


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    return float(out.strip())


def _edge(text, path, voice, rate="+12%"):
    """Also returns each word's start time in seconds, so captions can follow the real voice."""
    import edge_tts

    async def go():
        words = []
        with open(path, "wb") as f:
            async for c in edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary").stream():
                if c["type"] == "audio":
                    f.write(c["data"])
                elif c["type"] == "WordBoundary":
                    words.append(c["offset"] / 1e7)  # 100 ns units
        return words
    return asyncio.run(go())


def _elevenlabs(text, path, voice, rate=None):
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
                      headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
                      json={"text": text, "model_id": "eleven_multilingual_v2"}, timeout=120)
    r.raise_for_status()
    open(path, "wb").write(r.content)


def _openai(text, path, voice, rate=None):
    r = requests.post("https://api.openai.com/v1/audio/speech",
                      headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
                      json={"model": "gpt-4o-mini-tts", "voice": voice, "input": text}, timeout=120)
    r.raise_for_status()
    open(path, "wb").write(r.content)


PROVIDERS = {"edge": _edge, "elevenlabs": _elevenlabs, "openai": _openai}


def speak_all(segments, outdir, provider="edge", voice="en-US-AndrewNeural", silent=False, rate="+12%", pad=None):
    """Returns (clip_paths, durations). silent=True makes timing-only placeholders (for offline tests).
    Edge also stores each word's start time in seg["_words"] for the captions."""
    from .render import PAD
    pad = PAD if pad is None else pad
    clips, durs = [], []
    for i, seg in enumerate(segments):
        if silent:
            clips.append(None)
            durs.append(len(seg["narration"].split()) / 2.6 + pad)
            continue
        path = os.path.join(outdir, f"seg{i:02d}.mp3")
        for attempt in range(10):  # the free voice service has slow spells of several minutes; waits add up to ~9 min
            try:
                words = PROVIDERS[provider](seg["narration"], path, voice, rate)
                if words:
                    seg["_words"] = words
                break
            except Exception as e:
                if attempt == 9:
                    raise
                print(f"voice attempt {attempt + 1} failed ({e}); retrying")
                time.sleep(min(3 * 2 ** attempt, 120))
        clips.append(path)
        durs.append(duration(path) + pad)
    return clips, durs
