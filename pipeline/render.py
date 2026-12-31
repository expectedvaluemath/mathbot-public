"""Render segments to video frames (matplotlib) and mux with narration (ffmpeg)."""
import re
import subprocess
import textwrap
import wave

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath

from . import sfx
from .scenes import CHARTS, SCENES, BG, FG

FORMATS = {"long": (1920, 1080), "vertical": (1080, 1920)}
PAD = 0.35  # seconds of breathing room after each line
LEAD = 1.5  # seconds manim_render plays before the video starts; finalize() cuts them off, so frame one is a full, moving scene


def caption_chunks(narration, words_per_chunk=7):
    w = narration.split()
    chunks = [w[i:i + words_per_chunk] for i in range(0, len(w), words_per_chunk)]
    if len(chunks) > 1 and len(chunks[-1]) < 3:  # no orphan words
        last = chunks.pop()
        chunks[-1] += last
    return [" ".join(c) for c in chunks] or [""]


def build_audio(clips, durations, out_wav, sr=44100):
    """Concatenate per-segment audio (any format ffmpeg reads) with padding."""
    parts = []
    # a different quiet effect on every cut, in a new order each video
    rng = np.random.default_rng()
    effects = [None] + [(sfx.make(name, rng, sr) * 32767).astype(np.int16) for name in sfx.deal(len(clips) - 1, rng)]
    for i, (clip, dur) in enumerate(zip(clips, durations)):
        if clip:
            raw = subprocess.run(["ffmpeg", "-v", "error", "-i", clip, "-f", "s16le", "-ac", "1",
                                  "-ar", str(sr), "-"], capture_output=True, check=True).stdout
            a = np.frombuffer(raw, np.int16)
        else:
            a = np.zeros(0, np.int16)
        target = int(dur * sr)
        a = np.concatenate([a[:target], np.zeros(max(0, target - len(a)), np.int16)])
        if i:
            fx = effects[i][:len(a)]
            a = np.clip(a.astype(np.int32) + np.pad(fx, (0, len(a) - len(fx))), -32768, 32767).astype(np.int16)
        parts.append(a)
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(np.concatenate(parts).tobytes())


def render(segments, durations, audio_wav, out_mp4, fmt="long", fps=24, seed=7, brand=""):
    W, H = FORMATS[fmt]
    vertical = fmt == "vertical"
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor=BG)
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
         "-r", str(fps), "-i", "-", "-i", audio_wav, "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest",
         "-movflags", "+faststart", out_mp4], stdin=subprocess.PIPE)
    rng = np.random.default_rng(seed)
    wrap = 34 if vertical else 60
    for seg, dur in zip(segments, durations):
        fig.clf()
        ax = fig.add_axes([0.12, 0.30, 0.80, 0.45] if vertical else [0.08, 0.24, 0.86, 0.68])
        vis = seg.get("visual", {"kind": "text", "params": {"lines": []}})
        try:
            update = SCENES[vis["kind"]](ax, vis.get("params", {}), rng)
        except Exception as e:  # bad AI params -> safe fallback, never crash the run
            print(f"scene {vis.get('kind')} failed ({e}); using text fallback")
            ax.clear()
            update = SCENES["text"](ax, {"lines": []}, rng)
        cap = fig.text(0.5, 0.17 if vertical else 0.08, "", ha="center", va="center",
                       color=FG, fontsize=34 if vertical else 30, weight="bold",
                       bbox=dict(facecolor="#000000", alpha=0.55, edgecolor="none", pad=10))
        if brand:
            fig.text(0.5, 0.94 if vertical else 0.965, brand, ha="center", color="#5c6175", fontsize=16)
        chunks = caption_chunks(seg["narration"])
        speech = max(0.1, dur - PAD)
        nframes = max(1, int(round(dur * fps)))
        for f in range(nframes):
            ts = f / fps
            update(f / nframes)
            ci = min(len(chunks) - 1, int(ts / speech * len(chunks)))
            cap.set_text(textwrap.fill(chunks[ci], wrap) if ts < speech else "")
            fig.canvas.draw()
            ff.stdin.write(fig.canvas.buffer_rgba())
    ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    plt.close(fig)


def thumb_segment(segments):
    """The segment that shows the video's subject: the one the script marked, else the first that shows a thing
    instead of a chart. None if there is neither."""
    chart = lambda s: (s.get("visual") or {}).get("kind") in CHARTS
    s = min(segments, key=lambda s: (chart(s), not s.get("thumb")))
    return None if chart(s) and not s.get("thumb") else s


def best_frame(video, out_png, n=12):
    """The most colourful frame between 20% and 85% of the video (busy animation beats an empty transition),
    cropped to a square around its colourful part."""
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                         "-of", "csv=p=0", video]))
    best, score = None, -1
    for k in range(n):
        f = f"{out_png}.f{k}.png"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{dur * (0.2 + 0.65 * k / (n - 1)):.2f}", "-i", video,
                        "-frames:v", "1", "-vf", "scale=1920:1080", f], check=True)
        img = plt.imread(f)[:, :, :3]
        sat = img.max(axis=2) - img.min(axis=2)  # rough colourfulness
        sat[:135] = sat[-195:] = 0  # ignore titles/readouts at the top and burned captions at the bottom
        if sat.mean() > score:
            best, score = (img, sat), sat.mean()
    img, sat = best
    ys, xs = np.nonzero(sat > 0.25)
    if not len(xs):
        raise ValueError("nothing to see in the video")  # the caller makes a text-only thumbnail
    (y0, y1), (x0, x1) = np.percentile(ys, [1, 99]), np.percentile(xs, [1, 99])
    half = int(np.clip(max(y1 - y0, x1 - x0) * 0.6, 330, 540))  # the whole object, with a little air
    cy = int(np.clip((y0 + y1) / 2, half, 1080 - half))
    cx = int(np.clip((x0 + x1) / 2, half, 1920 - half))
    return img[cy - half:cy + half, cx - half:cx + half]


def thumbnail(text, out_png):
    """1280x720, words only: for when thumb.design() can't draw one. The key line is on a yellow highlight bar."""
    import matplotlib.patheffects as pe
    from .scenes import A, C
    W, H = 1280, 720
    fig = plt.figure(figsize=(12.8, 7.2), dpi=100, facecolor=BG)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)
    ax.axis("off")
    yy, xx = np.mgrid[0:H, 0:W]
    glow = np.exp(-(((xx - 330) / 520) ** 2 + ((yy - 360) / 380) ** 2))[..., None]
    bg = np.array(matplotlib.colors.to_rgb(BG)) * (1 - 0.35 * glow) + np.array(matplotlib.colors.to_rgb(A)) * 0.35 * glow
    ax.imshow(bg, extent=(0, W, H, 0))
    lines = textwrap.wrap(text.upper(), 10)[:3]
    key = next((i for i, l in enumerate(lines) if any(ch.isdigit() for ch in l)), len(lines) - 1)
    font = FontProperties(family=["Inter Display", "Inter", "DejaVu Sans"], weight="bold")
    wide = max(TextPath((0, 0), l, size=72, prop=font).get_extents().width for l in lines)  # at 72 pt
    size = min(112, 72 * 560 / (wide * 100 / 72))  # the longest line fits 560 px (100 dpi)
    step = size * 1.75
    y0 = H / 2 - step * (len(lines) - 1) / 2
    shadow = [pe.withSimplePatchShadow(offset=(4, -4), alpha=0.6, shadow_rgbFace=BG)]
    for i, line in enumerate(lines):
        kw = dict(fontproperties=font, fontsize=size, va="center", ha="left")
        if i == key:
            ax.text(60, y0 + i * step, line, color=BG, **kw,
                    bbox=dict(boxstyle="round,pad=0.18,rounding_size=0.25", fc=C, ec="none"))
        else:
            ax.text(60, y0 + i * step, line, color=FG, path_effects=shadow, **kw)
    ax.text(60, H - 48, "E[X]", color=A, fontsize=30, weight="bold", va="center", ha="left")
    fig.savefig(out_png, facecolor=BG)
    plt.close(fig)


# ---------------- captions, music and final mix (used with the Manim renderer) ----------------

def _ts(t):
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def chunk_times(chunks, words, speech):
    """Start/end of each caption chunk within its line. With the voice's word start times, each chunk starts
    on its first word; without them, time is shared out by word count (drifts at pauses)."""
    counts = [len(c.split()) for c in chunks]
    n = sum(counts)
    starts, k = [], 0
    for c in counts:
        # the voice can split words differently from str.split() (numbers, hyphens): map by position
        starts.append(words[min(len(words) - 1, round(k * len(words) / n))] if words else speech * k / n)
        k += c
    if words:
        starts[0] = min(starts[0], words[0])
    return [(s, max(e, s + 0.1)) for s, e in zip(starts, starts[1:] + [max(speech, starts[-1] + 0.1)])]


def make_ass(segments, durations, fmt, path, pad=PAD):
    """Short serif captions (3-4 words) that fade in, timed to the narration."""
    W, H = FORMATS[fmt]
    vertical = fmt == "vertical"
    size, margin = (64, 400) if vertical else (54, 85)
    lines = [f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\n\n[V4+ Styles]\n"
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
             "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
             "Alignment, MarginL, MarginR, MarginV, Encoding\n"
             f"Style: Cap,CMU Serif,{size},&H00E3E6E8,&H00E3E6E8,&H000B0705,&H96000000,0,0,0,0,100,100,0,0,1,5,0,2,80,80,{margin},1\n\n"
             "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"]
    t0 = 0.0
    for seg, dur in zip(segments, durations):
        chunks = caption_chunks(seg["narration"], 4)
        speech = max(0.1, dur - pad)
        for c, (a, b) in zip(chunks, chunk_times(chunks, seg.get("_words"), speech)):
            first = t0 == 0 and c is chunks[0]  # on screen from the very first frame
            a, pop = (0, "") if first else (a, r"{\fad(80,0)}")  # quiet fade-in, no bounce
            lines.append(f"Dialogue: 0,{_ts(t0 + a)},{_ts(t0 + b)},Cap,,0,0,0,,{pop}{c}\n")
        t0 += dur
    open(path, "w").write("".join(lines))


def ambient_music(seconds, path, sr=44100, seed=0):
    """Royalty-free generated backing track: soft pads (Am-F-C-G) plus a gentle arpeggio."""
    rng = np.random.default_rng(seed)
    n = int(seconds * sr)
    t = np.arange(n) / sr
    out = np.zeros(n)
    chords = [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]  # MIDI notes
    bar = 4.0
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    for i in range(int(seconds // bar) + 1):
        s, e = int(i * bar * sr), min(n, int((i + 1) * bar * sr + 0.8 * sr))
        if s >= n:
            break
        tt = t[s:e] - i * bar
        env = np.minimum(1, tt / 0.8) * np.clip((bar + 0.8 - tt) / 0.8, 0, 1)
        ch = chords[i % 4]
        for m in ch + [ch[0] - 12]:
            for det in (-0.12, 0.12):
                out[s:e] += np.sin(2 * np.pi * hz(m + det) * tt) * env * 0.05
        for j in range(8):  # eighth-note arpeggio
            st = s + int(j * bar / 8 * sr)
            if st >= n:
                break
            m = ch[[0, 1, 2, 1][j % 4]] + 12
            L = min(int(0.45 * sr), n - st)
            ta = np.arange(L) / sr
            out[st:st + L] += np.sin(2 * np.pi * hz(m) * ta) * np.exp(-ta * 7) * 0.06 * (0.8 + 0.2 * rng.random())
    out = out / (np.abs(out).max() + 1e-9) * 0.6
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((out * 32767).astype(np.int16).tobytes())


def stills(video, longest=2.5):
    """[start, seconds] of every stretch where the picture stands still (give it the video without captions)."""
    log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", video, "-an", "-vf", f"fps=6,scale=480:-2,tpad=stop_duration=1:color=white,"
                          f"freezedetect=n=0.0002:d={longest}",
                          "-f", "null", "-"], capture_output=True, text=True).stderr  # only a report: never fails a run
    starts, lengths = (re.findall(rf"freeze_{k}: ([\d.]+)", log) for k in ("start", "duration"))
    return [[round(float(a), 1), round(float(n), 1)] for a, n in zip(starts, lengths)]


def finalize(video, voice_wav, music, segments, durations, fmt, out_mp4, music_volume=0.22, pad=PAD):
    """Burn captions, duck music under the voice, mux everything."""
    import os
    d = os.path.dirname(os.path.abspath(out_mp4))
    make_ass(segments, durations, fmt, os.path.join(d, f"{fmt}.ass"), pad)
    total = sum(durations)
    fi, fo = (0.05, 0.05) if fmt == "vertical" else (1.5, 2.5)  # Shorts loop: no audible fade at the seam
    # Shorts replay: melt the end into the opening frame instead of dipping to black
    loop = ("split[x][y];[y]trim=end_frame=1,loop=-1:1,setpts=N/FRAME_RATE/TB,format=yuva420p,"
            f"fade=t=in:st={max(0, total - 0.3):.2f}:d=0.27:alpha=1[y];[x][y]overlay=shortest=1," if fmt == "vertical" else "")
    fc = (f"[0:v]{loop}ass={fmt}.ass[v];"
          f"[2:a]volume={music_volume},afade=t=in:d={fi},afade=t=out:st={max(0, total - fo):.2f}:d={fo}[m];"
          "[1:a]asplit=2[vo][sc];[m][sc]sidechaincompress=threshold=0.02:ratio=8:attack=15:release=500[md];"
          "[vo][md]amix=inputs=2:duration=first:normalize=0,"
          "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]")  # YouTube/IG play at -14 LUFS: match it so nothing gets turned down
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(LEAD), "-i", os.path.abspath(video), "-i", os.path.abspath(voice_wav),
                    "-stream_loop", "-1", "-i", os.path.abspath(music), "-filter_complex", fc,
                    "-map", "[v]", "-map", "[a]", "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "slow",
                    "-tune", "animation", "-crf", "16", "-profile:v", "high", "-pix_fmt", "yuv420p",
                    "-g", "60", "-bf", "2",  # YouTube's recommended GOP; crf 16 + animation tune keeps thin lines and text crisp
                    "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart",
                    os.path.abspath(out_mp4)], check=True, cwd=d)


if __name__ == "__main__":
    ch = ["one two three four", "five six"]
    assert chunk_times(ch, [0.1, 0.4, 0.6, 0.9, 1.8, 2.0], 2.4) == [(0.1, 1.8), (1.8, 2.4)]  # waits out the pause
    assert chunk_times(ch, None, 3.0) == [(0.0, 2.0), (2.0, 3.0)]
    assert chunk_times(ch, [0.2, 1.0, 2.0], 3.0)[1][0] == 2.0  # fewer voice words than text words

    def seg(kind, **k):
        return {"visual": {"kind": kind}, **k}
    s = [seg("bar", thumb=True), seg("crowd"), seg("revolve", thumb=True)]
    assert thumb_segment(s) is s[2] and thumb_segment(s[:2]) is s[1] and thumb_segment(s[:1]) is s[0]
    assert thumb_segment([seg("bar")]) is None

    import os
    import tempfile
    p = os.path.join(tempfile.mkdtemp(), "a.ass")
    make_ass([{"narration": "one two three four five six seven", "_words": [0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.4]}] * 2, [2.0, 2.0], "long", p)
    starts = [l.split(",")[1] for l in open(p) if l.startswith("Dialogue")]
    assert starts == ["0:00:00.00", "0:00:01.00", "0:00:02.20", "0:00:03.00"]  # only the video's first caption is early
    clip = p[:-3] + "mp4"  # 1 s moving, 4 s still, to the very end
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=d=1:r=10,tpad=stop_mode=clone:stop_duration=4", clip], check=True)
    (start, length), = stills(clip)
    assert 0.5 < start < 1.5 and 3.5 < length < 4.6
    print("ok")
