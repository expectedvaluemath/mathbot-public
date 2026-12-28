"""Text-to-speech. Default: Kokoro (free, runs here, Apache 2.0). Optional: edge-tts, ElevenLabs or OpenAI."""
import asyncio
import functools
import os
import re
import subprocess
import time

import requests


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    return float(out.strip())


@functools.cache
def _kokoro_model():
    from kokoro_onnx import Kokoro
    d = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
    return Kokoro(os.path.join(d, "kokoro-v1.0.onnx"), os.path.join(d, "voices-v1.0.bin"))


def _word_starts(spoken, counts):
    """Start time of each written word. spoken = [(sound, start)]; counts = how many spoken words each written word
    becomes ("262,144" is seven), so captions stay on time after a big number."""
    starts, new = [], True
    for sound, start in spoken:
        if sound == " ":
            new = True
        elif new and (sound.isalpha() or sound in "ˈˌ"):
            starts.append(start)
            new = False
    out, k = [], 0
    for c in counts:
        # the voice can run small words together ("of the"), so scale the position to what was spoken
        out.append(starts[min(len(starts) - 1, round(k * len(starts) / max(1, sum(counts))))])
        k += c
    return out


def _say(text):
    """What to speak for each written word: the voice reads 1/3 as "1 slash 3" and $5 as "1.05"."""
    text = re.sub(r"\$([\d,.]*\d) (thousand|million|billion|trillion)\b", r"\1 \2~dollars", text)  # ~ = still one written word
    text = re.sub(r"\$([\d,.]*\d)", r"\1~dollars", text)
    text = re.sub(r"(?<=[\w)])/(?=[\w(])", "~over~", text)
    text = re.sub(r"(?<=[\w)])\^(?=[\w(-])", "~to~the~", text)
    return [w.replace("~", " ").replace("=", " equals ") for w in text.split()]


def _kokoro(text, path, voice, rate=1.0):
    """Also returns each word's start time in seconds. rate is a multiplier: 1.0 = the voice's own speed."""
    import soundfile
    k = _kokoro_model()
    said = _say(text)
    audio, sr, spoken = k.create_timed(" ".join(said), voice, speed=rate)
    soundfile.write(path, audio, sr, format="WAV")
    counts = [len(k.tokenizer.phonemize(w, "en-us").split()) for w in said]
    return _word_starts([(s.phoneme, s.start) for s in spoken], counts)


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


PROVIDERS = {"kokoro": _kokoro, "edge": _edge, "elevenlabs": _elevenlabs, "openai": _openai}


def _start_now(path):
    """Cut the silence before the first word: a Short has about a second to win a viewer. Returns the new path and seconds cut."""
    out = path + ".wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", path, "-af", "silenceremove=start_periods=1:start_threshold=-40dB", out], check=True)
    return out, max(0.0, duration(path) - duration(out))


def speak_all(segments, outdir, provider="edge", voice="en-US-AndrewNeural", silent=False, rate="+12%", pad=None):
    """Returns (clip_paths, durations). silent=True makes timing-only placeholders (for offline tests).
    Kokoro and Edge also store each word's start time in seg["_words"] for the captions."""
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
        if i == 0:
            path, cut = _start_now(path)
            if seg.get("_words"):
                seg["_words"] = [max(0.0, w - cut) for w in seg["_words"]]
        clips.append(path)
        durs.append(duration(path) + pad)
    return clips, durs


if __name__ == "__main__":
    assert _say("13/27, $2.50. 2^10 $1 million.") == ["13 over 27,", "2.50 dollars.", "2 to the 10", "1", "million dollars."]
    said = [("ˈ", 0.1), ("a", 0.2), (" ", 0.3), ("b", 0.4), ("c", 0.5), (" ", 0.6), ("d", 0.7), (".", 0.8), (" ", 0.9), ("e", 1.0)]
    assert _word_starts(said, [1, 1, 1, 1]) == [0.1, 0.4, 0.7, 1.0]
    assert _word_starts(said, [1, 2, 1]) == [0.1, 0.4, 1.0]  # a number said as two words
    assert len(_word_starts(said, [1] * 5)) == 5  # two words run together
