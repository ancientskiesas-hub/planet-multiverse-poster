# Running the pipeline on GitHub (no Claude app sessions)

Since Dec 20, 2026 (Matthew's choice), the hourly news run and the two daily Shorts runs can run entirely on
GitHub Actions: the **Claude news run** workflow starts Claude Code with an Anthropic API key, and
Matthew approves through a Telegram bot instead of the Claude app. Everything in `PIPELINE.md` still
applies (sources cross-checked, no deaths, LEAK/RUMOR labels, house style, carousel rules, no hashtags
or links on X, Shorts narrated in his cloned voice). Only the plumbing below is different.

Nothing runs until the repo variable `PM_AUTOMATION` is set to `on` (Settings → Secrets and variables →
Actions → Variables). Set it to `off` to stop everything instantly.

## When you are Claude running inside the "Claude news run" workflow

You are on a GitHub runner, checked out on `main`, with `gh` authenticated as the workflow
(`GH_TOKEN` is set). No one is watching; Matthew only sees what you send through Telegram.

1. `git pull`. Read `PIPELINE.md`. Look at `posts/covered.json` and `posts/pending/`.
   Don't auto-approve anything yourself: the **Telegram approvals** workflow does that every 5 minutes.
2. **Scan and build stories** exactly as PIPELINE.md says (1–3 strong stories, or one fun post on a slow
   hour, or nothing). Differences:
   - **Images:** download them yourself with
     `curl -sSL -m 60 --max-filesize 20000000 -A "Mozilla/5.0" -o <file> <url>` straight into the
     story folder (no `fetch/` file needed). Look at every image with the Read tool before using it.
   - **Render:** `python3 render.py posts/pending/<slug>`, then look at x-card.png and every ig-N.png.
   - Add the story to covered.json (`"status": "offered"`), commit as `"Claude" <noreply@anthropic.com>`,
     and `git pull --rebase && git push`.
   - **Offer it:** `python3 tools/telegram.py offer posts/pending/<slug>` (one call per story). This sends
     Matthew the card, the slides and the captions with Post / Skip buttons and records the `"offered"`
     time in covered.json. Commit and push covered.json again afterwards.
   - If there is nothing worth offering, end quietly. Don't message him.
3. **Shorts runs** (the run whose Central time is 10:xx builds the 12:00 PM slot; 13:xx builds the 3:30 PM
   slot): build the Short as PIPELINE.md "Every Short is narrated in Matthew's cloned voice" says, and in
   `short.json` also set `"slot": "12:00"` or `"slot": "15:30"` and `"auto_offer": true`. Push, then start
   Clone voice with render on:
   `gh api -X POST repos/ancientskiesas-hub/planet-multiverse-poster/actions/workflows/clone-voice.yml/dispatches -f ref=main -f inputs[folder]=shorts/pending/<slug> -f inputs[render]=yes`.
   You don't wait for it: when the render lands, **Telegram approvals** sends the Short to Matthew
   by itself and auto-uploads it 30 minutes later if he doesn't answer.
4. Pushes made from this workflow don't start other workflows on their own. Nothing here needs them
   to: Post approved stories and Telegram approvals both run on 5-minute timers, and Telegram approvals
   starts the uploaders right after an approval.
5. If something fails (a render error, a site you can't reach, git push refused), send one line with
   `python3 tools/telegram.py notify "<what failed>"` and stop.

## One-time setup (Matthew)

1. **Anthropic API key:** console.anthropic.com → API keys → create one. Add it as the repo secret
   `ANTHROPIC_API_KEY`. Set a monthly spend limit there.
2. **Telegram bot:** in Telegram, message @BotFather → `/newbot` → copy the token. Add it as the repo
   secret `TELEGRAM_BOT_TOKEN`. Open your new bot and send it `/start`.
3. Run the **Connect Telegram** action once. It saves your chat id as `TELEGRAM_CHAT_ID` and sends you
   a "connected" message.
4. Add the repo variable `PM_AUTOMATION` = `on`.
5. Turn off the hourly Claude scheduled tasks so the two systems don't both post.

## Weekly check

A weekly Claude scheduled task reads the Action runs and logs (news runs, Telegram approvals, Post
approved stories, Upload approved Shorts, Clone voice, Render Short) and tells Matthew only if something
is failing, stuck or posting twice.
