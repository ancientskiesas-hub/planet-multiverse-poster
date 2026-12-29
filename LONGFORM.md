# This Week at Marvel (long-form)

Matthew, Dec 16, 2026: at the end of each week, a long-form video that breaks down the week's Marvel news, in
his cloned voice, in a format close to the X card (same text style, same imagery) but built for long form.
Marvel images only for now: the pipeline avoids movie clips (Facebook and Instagram flag them, X takes them down,
and they risk strikes). Clips only if Matthew decides otherwise.

Nothing here posts or schedules anything. Every episode goes to Matthew to review first.

## Files
- `make_longform.py`: the renderer (1920x1080, 30 fps, Pillow + ffmpeg, no browser).
- `tools/longform_voice.py`: splits the script into 8 parts for the voice clone and joins them back.
- `.github/workflows/this-week.yml` ("This Week at Marvel" action): narrates the parts side by side with
  `tools/clone_voice.py` (unchanged), joins them, renders, uploads `episode.mp4` as the "episode" artifact and
  commits `vo.wav`, `lines.json`, `clone-report.txt`, `previews/`. `voice=no` re-renders with the committed voice.
- One folder per episode: `longform/<date>-this-week-at-marvel[-...]/` with `script.txt`, `episode.json`, `images/`.

## Script rules
- One paragraph per line, 12 to 25 words. Spell out numbers, "Junior", "Doctor" (the clone reads what it sees).
- Strictly true hook in the first line, no clickbait. Every fact checked in two or more sources (PIPELINE.md).
- End with a question and a call to action (comment + subscribe). No Ancient Skies links. Never his last name.
- `caption_fixes` in episode.json turns spoken words back into digits for the captions ("fifty percent" -> "50%").

## Layout (episode.json beats; each starts at its script `line`)
- `hook`: X card exactly: full photo, dark fade, topic pill, big centered Anton headline with `<t>teal</t>` words.
- `title`: logo, "THIS WEEK AT MARVEL", date pill. `rundown`: numbered list of the episode's stories.
- `story`: an X card for each story, with a "STORY 01" tag beside the topic pill (quick hits: no number).
- `detail` (split layout since Dec 18, 2026: Matthew didn't want big text boxes covering the picture): the photo
  fills the right side uncovered (or sits there whole as a card if small, or with `fit: contain`), and the Anton
  header, source line and one panel stay in the left text column (`COL_W` = 720 px), never over the photo:
  `stat` [value, label], `quotes` [[quote, who]...], `bars` [[label, %]...], `facts` [[label, value]...],
  `names` [...], or `note` [label, text].
- `outro`: the question + comment/subscribe pills. `end`: "See you next week" with room for YouTube end screen
  elements (`tail` seconds after the voice ends).
- Always: PM logo badge top-right, captions centered at the bottom (one line, never cut off), progress rail.
- Images: `pos` = focal point, `fit: contain` for small or tall pictures (never blown up more than 1.35x).

## Every Friday (Matthew said yes on Dec 16, 2026)
A scheduled Claude run builds the week's episode and sends it to Matthew to review. It never schedules or posts.
1. Gather the week's Marvel news (Saturday to Friday): posts/covered.json and posts/approved/ are the starting
   list; add anything bigger from the week. Skip death stories. Check every fact in two or more sources.
2. Make `longform/<friday date>-this-week-at-marvel/`: script.txt (rules above, about 600 to 900 words),
   episode.json (copy the sample's shape), images/ (reuse the story folders' pictures; max 2400 px wide).
3. Check the stills: `python3 make_longform.py <folder> --stills`, look at previews/contact-sheet.jpg.
4. Push, then start the action with voice=yes. It takes about 30 to 40 minutes.
5. Get the video: download the "episode" artifact. If the artifact can't be downloaded, `git pull` and render it
   from the committed vo.wav with `python3 make_longform.py <folder>` (about 3x the video's length).
6. Check clone-report.txt (flagged lines) and a few frames, then send Matthew the video with post-text.txt:
   - an engaging YouTube title (true, no clickbait, under 100 characters),
   - a YouTube description of about 500 words, sources named, with chapters (0:00 Intro first, then the story
     cards' times from episode-info.json; every chapter at least 10 seconds, so merge short ones like quick hits),
   - about 5 hashtags, nothing more (YouTube and Facebook/Instagram alike),
   - Facebook/Instagram text, and a ChatGPT thumbnail prompt in his thumbnail style.
   (Matthew's rules, Dec 18, 2026.) Wait for his yes before any scheduling (future slots, no Sundays).

**Auto-upload unanswered episodes (Matthew, Dec 29, 2026: "if I don't ever reply on the longform just full send and upload").** If Matthew hasn't answered an episode about 1 hour after it was sent, upload it as-is: put `episode.mp4` and `youtube.json` in the folder (next free slot, no Sundays, never in the past; title/description/tags from post-text.txt), push, run the **Upload This Week at Marvel** action, and tell him in one line. If he answers first, do what he says. This replaces "wait for his yes" above.

**Skipped:** the Dec 25 episode (longform/2026-12-25-this-week-at-marvel) was skipped by Matthew on Dec 29, 2026. Never upload it.

## Posting an episode (YouTube only)
Only after Matthew says yes to that episode: put `episode.mp4` and `youtube.json` (publish_at in UTC, title, description with hashtags at the end, tags) in its folder, push, then run the **Upload This Week at Marvel** action (`longform-upload.yml`, input `folder`). It uploads private with YouTube's own scheduled time and writes `uploaded.json` (never uploads twice). Until Google audits the app, YouTube may keep API uploads private, so tell Matthew to check the video in YouTube Studio at the slot time and switch it to Public if needed, and that he can add his thumbnail there. First one: the Dec 16 sample, https://youtu.be/9F3H9YGZ1XI, scheduled 7 PM CT Dec 16.

Thumbnail: Matthew makes a background in Gemini (no characters or logos) from a prompt we give him; we add a Marvel cutout and the words, show him, and only after his yes put it in the folder as `thumbnail.jpg` (16:9, under 2 MB) and run the **Set This Week at Marvel thumbnail** action (`longform-thumbnail.yml`, input `folder`). First one: Dec 18.
