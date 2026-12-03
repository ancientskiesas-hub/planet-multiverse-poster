# Planet Multiverse hourly news run — how it works

Each hourly run (7:30 AM–9:30 PM Central) does this:

1. **Scan** for fresh Marvel news from roughly the last few hours: MCU, Marvel Comics, Marvel games (Marvel Rivals, Marvel's Iron Man, Wolverine, etc.), leaks/rumors, and general Marvel news.
   Skip anything already listed in `posts/covered.json` (any status). Only offer stories that are genuinely new and worth posting. If nothing is, offer nothing.
2. **For each strong story (usually 1–3)**, create `posts/pending/<YYYY-MM-DD>-<slug>/`:
   - **Images:** get 3–4 different images for that story (the article's og:image, official stills, posters, official social posts). Fetch them through GitHub by pushing `fetch/<slug>.txt` with lines `filename url`. The **Fetch images** action saves them to `incoming/<slug>/`. Pull, view each image, and copy the good ones into the pending folder. This GitHub fetch route was approved by Matthew for this pipeline.
   - **design.json**, then run `python3 render.py posts/pending/<slug>` to make `x-card.png` (16:9; two panels when 2+ images) and `ig-1..4.png` (4-slide carousel: hook, backstory/context, the update, "Your turn" question). Use a different image on each slide. Keep faces in frame with `pos`, or use `"fit": "contain"` for posters and tall images. Look at the renders before offering them.
   - **post.json:** `x_text` (no hashtags ever, no links), `fb_text` (hashtags OK), `ig_caption` (hashtags OK), `x_image` and `fb_image` = `x-card.png`, `ig_images` = `ig-1..4.png`. Credit the source in every caption ("via GQ" / "Source: GQ").
   - **Leaks and rumors:** use the pill "LEAK" or "RUMOR" on every card, and say clearly in every caption that it's a leak or rumor.
   - Facts must match the source. Never invent quotes, dates or casting.
3. **Add** each offered story to `posts/covered.json` as `{"slug", "title", "source_url", "status": "offered", "date"}`, then push.
4. **Notify Matthew** with the cards for each story and the captions, numbered. Ask which ones to post.
5. **When he approves:** move each chosen folder from `posts/pending/` to `posts/approved/`. Give the first `post_at` = now, and each one after it +5 minutes (ISO UTC, e.g. `2026-12-03T15:05:00Z`). Push, then mark them `"status": "approved"` in covered.json. The **Post approved stories** action posts each one on time, to X + Facebook (the card) and Instagram (the carousel). Check the action's log and report what posted. Stories he passes on: delete the pending folder and mark them `"status": "skipped"`.

Platform rules: the X card goes on X and Facebook only. The carousel goes on Instagram only and never includes the X card.

**Spacing:** the first `post_at` in a batch must be at least 5 minutes after the most recent post that already went out (check `posted.json` / the last run), not just "now".

**Instagram blocks:** if Instagram rejects a publish with "Application request limit reached" / "action is blocked" (code 4, subcode 2207051), `post.py` records `"instagram": "HELD: ..."` in that story's `posted.json` so it isn't retried every 5 minutes; X and Facebook still post. While a hold is active from earlier the same day, pre-write the same HELD line into `posted.json` for newly approved stories. Tell Matthew which carousels are held. To retry later, remove the HELD lines (space retries 5+ minutes apart).

**Recording posts:** if a "Post approved stories" run posted but its "Save what was posted" step failed, write `posted.json` yourself from the log IDs right away, or the next 5-minute run will post the story again.

