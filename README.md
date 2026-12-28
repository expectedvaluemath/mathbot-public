# MathBot: an automated stats & math channel

Runs every day on GitHub Actions (free). Every `produce_every_days` days it:

1. Takes the next topic from `topics.yaml` (Claude invents new topics once the queue is empty)
2. Has Claude write a long script plus a separate <55 s vertical script, then runs a **second Claude pass that fact-checks the math**
3. Renders animations from **real simulations** (Monty Hall, birthday paradox, dice CLT, drop chances, regression…), so the numbers on screen are computed, not invented
4. Adds an AI voiceover (free Microsoft Edge voices by default) and burned-in captions
5. Uploads the long video and the Short to YouTube as **private, scheduled to go public in 48 h**
6. Posts the vertical cut as an Instagram Reel the same afternoon the Short goes public (`.github/workflows/instagram.yml`)

**Your only job, and it's optional:** glance at the video in the YouTube Studio app during the 48 h window. If it's wrong, delete it or keep it private. The Instagram post is skipped automatically if the YouTube Short isn't public.

---

## Setup (about 1 hour, one time)

### 1. GitHub repo
Create a **private** GitHub repo and upload this folder. Actions → enable workflows.

### 2. Claude API key
console.anthropic.com → API Keys. Add it as repo secret `ANTHROPIC_API_KEY`
(Settings → Secrets and variables → Actions → New repository secret).
Cost: roughly $0.10–0.30 per video.

### 3. YouTube
1. Create the channel (a Brand Account lets you keep it separate from your personal one). Verify it by phone so you can upload long videos and custom thumbnails.
2. console.cloud.google.com → new project → enable **YouTube Data API v3**.
3. OAuth consent screen → External → add yourself as a test user → **then click "Publish app"**. Otherwise the token expires after 7 days.
4. Credentials → Create OAuth client ID → **Desktop app** → download it as `client_secret.json` into this folder.
5. On your PC: `pip install -r requirements.txt` then `python get_youtube_token.py` and sign in with the channel's account.
6. Add the three printed values as secrets: `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`.

> Note: until Google audits your API project, videos uploaded by unverified projects may be locked to private. If that happens, apply for the audit (free) in the API console. Until then the pipeline still saves you all the work, and you just flip each video to public in YouTube Studio.

### 4. Instagram
1. In the Instagram app, switch the account to **Professional** (Creator or Business). No Facebook Page is needed.
2. developers.facebook.com/apps/creation → use case **Manage messaging & content on Instagram** → create or pick a business portfolio (it has to own the app). The app can stay in Development mode: no App Review for your own account.
3. Use cases → Manage messaging & content on Instagram → Customize → **API setup with Unified login** → **Create new configuration**. Keep `instagram_basic` and `instagram_content_publish`, choose a token that never expires if offered, then **Use this configuration**. Any HTTPS page of yours works as the Redirect URL.
4. **Add account** → invite the account as Instagram Tester → accept on instagram.com (Settings → Website permissions → Apps and websites → Tester Invites) → **Generate token**.
5. Add it as the secret `IG_ACCESS_TOKEN`. Posting starts by itself. If the token ever expires, the `instagram` run fails, GitHub emails you, and Reels wait until you replace it.

Until its Reel is posted, each Short waits in a draft release, which only people with push access can see. Reels carry Instagram's AI label because the narration is an AI voice.
Don't want Instagram? Set `instagram: false` in `config.yaml`.

### 5. Go
Actions → mathbot → Run workflow → tick **force**. About 15–30 minutes later you'll have a scheduled video in YouTube Studio.

---

## Music
Every video gets quiet background music that automatically dips under the voice. With no tracks added, a soft
generated track is used. For better music, download tracks from the **YouTube Audio Library**
(Studio → Audio Library; those are free and safe to monetize), then put the .mp3 files in a `music/` folder in this repo.
A random one is picked for each video. Set `music_volume: 0` in `config.yaml` to turn music off.

## Customize
- `config.yaml`: channel name, how often to post, review window, voice
- `topics.yaml`: reorder or add topics
- Follow-ups (`follow_ups` in config.yaml): when one of our Shorts gets 3x our usual views (and at least 500), Claude adds 2-3 related but distinct topics to `topics.yaml`, in every other place
- Openings (`pipeline/openings.py`): each Short gets several openings, a second Claude scores them like someone scrolling past, and the best is used. Past results steer the next ones: public views, plus the share still watching after 3 seconds once the YouTube Analytics API is enabled in the Google project
- Early trends (`early_trends` in config.yaml): each run checks YouTube view speed, Google trending searches, new YouTube autocomplete terms and rising Reddit posts; a strong math topic jumps the queue. Reddit needs a free "script" app (reddit.com/prefs/apps) as secrets `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET`.
- Better voice: `tts.provider: elevenlabs` + secret `ELEVENLABS_API_KEY`, and put the voice ID in `voice`
- Real-life scenes live in `pipeline/life.py` (glass bridge, crowds, coins, dice, loot boxes) and `pipeline/props.py` (dial, pizza, calculator, hill, rubber sheet, pin board) and are drawn in 3D by `pipeline/stage/` (three.js in headless Chrome; run `npm ci --prefix pipeline/stage` once, and set `CHROME_PATH` if Chrome isn't installed the usual way). Without them the same scenes play flat; the shapes left on screen turn into the next scene or chart
- Topics about anything else get their own scene: the script describes it, `pipeline/custom.py` has Claude write the three.js code, draws test frames and lets Claude check and fix them (up to 4 versions). An act that never gets good enough uses the fallback visual from the script, and `scenes_not_drawn` in `state.json` names it. A test run also saves the test frames to its `test-output` branch
- Remake a video from a saved script: run the workflow with `script` set to e.g. `scripts/glass-bridge.json`. Tick `test` first to review it; without `test` it uploads and goes public at the next peak slot
- New animation types: add a function to `pipeline/scenes.py` and register it in `SCENES` and `CATALOG`, and Claude starts using it automatically

## Test locally
```
pip install -r requirements.txt   # plus ffmpeg on your PATH
python run.py --demo              # renders out/demo/long.mp4 and vertical.mp4
python run.py --force --no-upload # full AI pipeline, no uploading
```

## Staying monetizable
Since July 2026 YouTube demonetizes "generic, repetitive or template-based" channels. This pipeline varies structure and uses real simulations, but the safest growth move is still to **record your own voice** for some videos, or add your own takes to the scripts in `out/<video>/script.json` before they go public. Fully hands-off channels can get rejected at YPP review.
