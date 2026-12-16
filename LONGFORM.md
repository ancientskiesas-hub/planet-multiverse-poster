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
- `detail`: photo on the right with a slow zoom, Anton header top-left, source line, and one panel on the left:
  `stat` [value, label], `quotes` [[quote, who]...], `bars` [[label, %]...], `facts` [[label, value]...],
  `names` [...], or `note` [label, text].
- `outro`: the question + comment/subscribe pills. `end`: "See you next week" with room for YouTube end screen
  elements (`tail` seconds after the voice ends).
- Always: PM logo badge top-right, captions centered at the bottom (one line, never cut off), progress rail.
- Images: `pos` = focal point, `fit: contain` for small or tall pictures (never blown up more than 1.35x).
