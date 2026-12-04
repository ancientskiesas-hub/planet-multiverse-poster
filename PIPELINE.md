# Planet Multiverse hourly news run — how it works

Each hourly run (7:30 AM–9:30 PM Central) does this:

1. **Scan** for fresh Marvel news from roughly the last few hours: MCU, Marvel Comics, Marvel games (Marvel Rivals, Marvel's Iron Man, Wolverine, etc.), leaks/rumors, and general Marvel news.
   Skip anything already listed in `posts/covered.json` (any status). Only offer stories that are genuinely new and worth posting. If nothing is, offer nothing.
2. **For each strong story (usually 1–3)**, create `posts/pending/<YYYY-MM-DD>-<slug>/`:
   - **Images:** get 3–4 different images for that story (the article's og:image, official stills, posters, official social posts). Fetch them through GitHub by pushing `fetch/<slug>.txt` with lines `filename url`. The **Fetch images** action saves them to `incoming/<slug>/`. Pull, view each image, and copy the good ones into the pending folder. This GitHub fetch route was approved by Matthew for this pipeline.
   - **design.json**, then run `python3 render.py posts/pending/<slug>` to make `x-card.png` (16:9; two panels when 2+ images) and `ig-1.png`… (Instagram carousel of 2–4 slides; see "Carousel length" below). Use a different image on each slide. Keep faces in frame with `pos`, or use `"fit": "contain"` for posters and tall images. Look at the renders before offering them.
   - **post.json:** `x_text` (no hashtags ever, no links), `fb_text` (hashtags OK), `ig_caption` (hashtags OK), `x_image` and `fb_image` = `x-card.png`, `ig_images` = the ig-N.png files actually rendered. Credit the source in every caption ("via GQ" / "Source: GQ").
   - **Leaks and rumors:** use the pill "LEAK" or "RUMOR" on every card, and say clearly in every caption that it's a leak or rumor.
   - Facts must match the source. Never invent quotes, dates or casting.
**Cross-check every story (Matthew, Dec 4, 2026):** before offering a story, confirm its key facts (who said what, dates, casting, numbers) in at least two independent sources, ideally the original source (the interview, the official post or press release) plus another reputable outlet. Check the publish date too, since search results can surface old articles as new. If a claim can't be confirmed beyond one outlet, either label it clearly (REPORT / RUMOR, naming the outlet) or don't offer it. Only send Matthew what has been checked.

3. **Add** each offered story to `posts/covered.json` as `{"slug", "title", "source_url", "status": "offered", "date"}`, then push.
4. **Notify Matthew** with the cards for each story and the captions, numbered. Ask which ones to post.
5. **When he approves:** move each chosen folder from `posts/pending/` to `posts/approved/`. Give the first `post_at` = now, and each one after it +5 minutes (ISO UTC, e.g. `2026-12-03T15:05:00Z`). Push (the run that push starts stays open and posts each story at its `post_at`, up to 75 minutes ahead), then mark them `"status": "approved"` in covered.json. The **Post approved stories** action posts each one on time, to X + Facebook (the card) and Instagram (the carousel). Check the action's log and report what posted. Stories he passes on: delete the pending folder and mark them `"status": "skipped"`.

Platform rules: the X card goes on X and Facebook only. The carousel goes on Instagram only and never includes the X card.

**Spacing:** the first `post_at` in a batch must be at least 5 minutes after the most recent post that already went out (check `posted.json` / the last run), not just "now".

**Instagram blocks:** if Instagram rejects a publish (e.g. "Application request limit reached" / "action is blocked", code 4 / 2207051), leave it alone, don't hold it (Matthew's call, Dec 3, 2026). The carousel is uploaded once (`ig_container.json`, kept 24h), and every later posting run just retries the final publish (1–2 API calls). GitHub's 5-minute timer hasn't been firing reliably, so to retry now, dispatch **Post approved stories** (REST: `gh api -X POST repos/ancientskiesas-hub/planet-multiverse-poster/actions/workflows/post.yml/dispatches -f ref=main`), at most about once an hour while blocked. Tell Matthew Instagram is failing and being retried; X and Facebook still post.

**Recording posts:** if a "Post approved stories" run posted but its "Save what was posted" step failed, write `posted.json` yourself from the log IDs right away, or the next 5-minute run will post the story again.


**Instagram false errors (found Dec 3, 2026):** Instagram can answer a publish with "action is blocked" / "Application request limit reached" yet still publish the post. Retries then made duplicates (the BP3 rumor went up twice). post.py now checks the account for the same caption before every Instagram attempt and after any error, so a story can never go up twice. Check the "Instagram check" action if in doubt.

## Daily Shorts (two a day: 12:00 PM and 3:30 PM Central)

**Format change (Matthew, Dec 4, 2026): Shorts are the carousel, animated.** The old one-line-per-beat Shorts were too vague. Every text beat now carries the same info as the matching carousel slide: a punchy `headline` plus a `sub` (1–2 sentences of real detail: who, what, when, the source's key quote/fact, the release date). Each slide stays on screen **4–5 s** (`dur` 4.5–5.0; a longer sub gets 5.0). Typically: opener (with sub) → one beat per carousel slide's worth of info (3–4 beats) → poll. Total is about 28–34 s plus the end card. The rest of the house style below (pills, opener badge, poll, end card, pops, music) stays the same.

Runs at about 10:30 AM and 1:30 PM pick the strongest story Matthew approved that day (posts/approved, newest first, not already in a Short; see `shorts/*/`), and build a ~15–20 s "Video no voiceover" Short:

1. Make `shorts/pending/<slug>/`, copy that story's images in, and write `short.json` in Matthew's house structure (the "Deadpool & Wolverine swap" Short he likes): 5–6 beats of 4–5 s (see Format change above), each with its own short pill (e.g. MARVEL RIVALS → THE SKINS → HOW TO GET ONE → YOUR TURN). Open with a split screen and a round badge ("SWAP", "VS", "×" for collabs). Text beats get a punchy left-aligned headline with teal keywords plus a `sub` with the details; use `keep_text` when the same line stays over an image swap. End with a two-button `poll` (image panel, question, side-by-side buttons, "Tell us in the comments" ↓; option `colors` can be set per button). The builder adds the end card on its own: PM logo, "Follow for more Marvel news", Follow tapped to Following, confetti. Audio uses soft low pops on text changes (not whooshes) and light pops on buttons. Total is about 28–34 s. Also add `yt_title` (hooky, true, under 70 chars, no clickbait), `yt_description` (long, around 500 characters, source credited, ends with hashtags including #shorts, no Ancient Skies links), `yt_tags`, and `reel_caption` (Instagram/Facebook, hashtags OK).
2. `python3 make_short.py shorts/pending/<slug>` builds `short.mp4` (~1.5 min) plus preview stills. Watch the stills, then send Matthew the video (SendUserFile) with the title and captions. **Nothing uploads until he approves.**
3. On approval: move the folder to `shorts/approved/<slug>/`, copy `short.mp4` to `docs/shorts/<slug>.mp4` (GitHub Pages serves it to Instagram/Facebook), and set `post_at` to that slot (12:00 or 15:30 Central, as UTC; if the slot has passed, now + 5 min). Push. The **Upload approved Shorts** action waits for `post_at`, then uploads to YouTube, Facebook and Instagram (Reel), and records `uploaded.json`.
4. YouTube: until Google approves the app's API audit, uploads land as **private**. Tell Matthew to switch each one to Public in YouTube Studio. If the YouTube token fails, he reruns **Connect YouTube** (the Google app is in Testing, so the login lasts 7 days).

**Music:** every Short uses the approved Planet Multiverse news bed (`assets/music/pm_news_bed.py`: 100 BPM electric piano, original, no copyright claims) at about -25 dB under the pops. To remix only the sound without re-rendering the picture: `AUDIO_ONLY=1 python3 make_short.py <folder>`.

**Photos must fit (Matthew, Dec 3, 2026):** the X/Facebook card uses ONE panel with the main image shown whole on a blurred fill. Don't add a second "random" crop panel. In render.py, panels default to `fit: contain` (whole image plus blur fill). Use `fit: "cover"` with `pos` only when an image already fills the panel shape and nothing important gets cut off.

**Comic pages (Matthew, Dec 3, 2026):** when a slide uses an interior comic page, don't shrink the whole page into the panel. Crop to one panel (or a strip of panels) that fits the slide's image shape so the speech bubbles are readable, upscale the crop 2x, and use `fit: "cover"`. Covers can still use `fit: "contain"`.

**Carousel length (Matthew, Dec 3, 2026):** don't force 4 slides. Pick whatever fits the story best: 2 slides (hook + "Your turn") is great, 3 is fine, 4 is awesome when the story really has that much. Never stretch it with random or unimportant info just to fill pages. No filler slides (e.g. a generic "RDJ is Doctor Doom" slide). render.py takes any number of slides and numbers them 1/N.
