"""Telegram approvals for Planet Multiverse (runs on GitHub Actions).

  python tools/telegram.py offer posts/pending/<slug>    send a story's cards + captions with Post / Skip buttons
  python tools/telegram.py offer shorts/pending/<slug>   send a rendered Short with Post / Skip buttons
  python tools/telegram.py notify "text"                 send Matthew a plain message
  python tools/telegram.py poll                          handle button taps, auto-post anything unanswered
                                                         for 30+ minutes, and offer freshly rendered Shorts

Secrets: TELEGRAM_BOT_TOKEN (from @BotFather) and TELEGRAM_CHAT_ID (Matthew's chat id).
Only button taps from TELEGRAM_CHAT_ID are obeyed.
poll prints DISPATCH_POST / DISPATCH_SHORT lines so the workflow knows which uploader to start.
"""
import datetime as dt
import json
import os
import pathlib
import shutil
import sys
from zoneinfo import ZoneInfo

import requests

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT = os.environ.get("TELEGRAM_CHAT_ID", "")
API = f"https://api.telegram.org/bot{TOKEN}"
CENTRAL = ZoneInfo("America/Chicago")
AUTO_AFTER = dt.timedelta(minutes=30)
NEWS_GAP = dt.timedelta(minutes=10)
SHORT_GAP = dt.timedelta(minutes=90)
STATE = pathlib.Path("posts/telegram_state.json")
COVERED = pathlib.Path("posts/covered.json")


def now():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def iso(t):
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(s):
    return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)


def tg(method, files=None, **data):
    r = requests.post(f"{API}/{method}", data=data, files=files, timeout=120)
    j = r.json()
    if not j.get("ok"):
        raise RuntimeError(f"Telegram {method} failed: {j}")
    return j["result"]


def load(p, default):
    p = pathlib.Path(p)
    return json.loads(p.read_text()) if p.exists() else default


def save(p, data):
    pathlib.Path(p).write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")


def buttons(kind, slug):
    return json.dumps({"inline_keyboard": [[
        {"text": "✅ Post", "callback_data": f"{kind}post:{slug}"[:64]},
        {"text": "⏭ Skip", "callback_data": f"{kind}skip:{slug}"[:64]},
    ]]})


def central(t):
    return t.astimezone(CENTRAL).strftime("%-I:%M %p")


# ---------- offering ----------

def offer_story(folder):
    folder = pathlib.Path(folder)
    slug = folder.name
    post = json.loads((folder / "post.json").read_text())
    imgs = [post["x_image"]] + post.get("ig_images", [])
    media, files = [], {}
    for i, name in enumerate(imgs):
        key = f"f{i}"
        files[key] = open(folder / name, "rb")
        media.append({"type": "photo", "media": f"attach://{key}"})
    media[0]["caption"] = "X / Facebook card, then the Instagram slides"
    tg("sendMediaGroup", files=files, chat_id=CHAT, media=json.dumps(media))
    deadline = central(now() + AUTO_AFTER)
    text = (f"📰 {slug}\n\nX:\n{post['x_text']}\n\n— Facebook / Instagram —\n{post['ig_caption']}"
            f"\n\nNo answer by {deadline} Central → it posts automatically.")
    tg("sendMessage", chat_id=CHAT, text=text[:4096], reply_markup=buttons("n", slug))
    covered = load(COVERED, [])
    for c in covered:
        if c["slug"] == slug:
            c["offered"] = iso(now())
    save(COVERED, covered)


def offer_short(folder):
    folder = pathlib.Path(folder)
    slug = folder.name
    s = json.loads((folder / "short.json").read_text())
    report = folder / "clone-report.txt"
    match = ""
    if report.exists():
        for line in report.read_text().splitlines():
            if "voice match" in line:
                match = "\n🎙 " + line.strip()
    deadline = central(now() + AUTO_AFTER)
    cap = (f"🎬 Short for the {s.get('slot', '?')} slot\n{s.get('yt_title', slug)}{match}\n\n"
           f"No answer by {deadline} Central → it uploads automatically.")
    video = folder / "short.mp4"
    if video.stat().st_size < 49_000_000:
        tg("sendVideo", files={"video": open(video, "rb")}, chat_id=CHAT, caption=cap[:1024],
           supports_streaming="true", reply_markup=buttons("s", slug))
    else:
        tg("sendMessage", chat_id=CHAT, text=cap + "\n(video too big for Telegram, see GitHub)",
           reply_markup=buttons("s", slug))
    tg("sendMessage", chat_id=CHAT, text=f"Reel caption:\n{s.get('reel_caption', '')}"[:4096])
    s["offered"] = iso(now())
    save(folder / "short.json", s)


# ---------- approving ----------

def last_news_post_at():
    times = []
    for p in pathlib.Path("posts/approved").glob("*/post.json"):
        at = json.loads(p.read_text()).get("post_at")
        if at:
            times.append(parse(at))
    return max(times) if times else None


def approve_story(slug, auto):
    src = pathlib.Path("posts/pending") / slug
    if not src.exists():
        return None
    dst = pathlib.Path("posts/approved") / slug
    shutil.move(str(src), str(dst))
    t = now() + dt.timedelta(minutes=1)
    last = last_news_post_at()
    if last and t < last + NEWS_GAP:
        t = last + NEWS_GAP
    post = json.loads((dst / "post.json").read_text())
    post["post_at"] = iso(t)
    save(dst / "post.json", post)
    covered = load(COVERED, [])
    for c in covered:
        if c["slug"] == slug:
            c["status"] = "approved"
            c["auto_approved" if auto else "approved"] = iso(now())
    save(COVERED, covered)
    return t


def skip_story(slug):
    src = pathlib.Path("posts/pending") / slug
    if src.exists():
        shutil.rmtree(src)
    covered = load(COVERED, [])
    for c in covered:
        if c["slug"] == slug:
            c["status"] = "skipped"
    save(COVERED, covered)


def slot_time(slot):
    if not slot or ":" not in slot:
        return None
    h, m = (int(x) for x in slot.split(":"))
    local = dt.datetime.now(CENTRAL).replace(hour=h, minute=m, second=0, microsecond=0)
    return local.astimezone(dt.timezone.utc)


def approve_short(slug, auto):
    src = pathlib.Path("shorts/pending") / slug
    if not src.exists():
        return None
    s = json.loads((src / "short.json").read_text())
    t = slot_time(s.get("slot"))
    if not t or t < now() + dt.timedelta(minutes=5):
        t = now() + dt.timedelta(minutes=5)
    lasts = []
    for p in pathlib.Path("shorts/approved").glob("*/short.json"):
        at = json.loads(p.read_text()).get("post_at")
        if at:
            lasts.append(parse(at))
    if lasts and t < max(lasts) + SHORT_GAP:
        t = max(lasts) + SHORT_GAP
    s["post_at"] = iso(t)
    if auto:
        s["auto_approved"] = iso(now())
    save(src / "short.json", s)
    dst = pathlib.Path("shorts/approved") / slug
    shutil.move(str(src), str(dst))
    pathlib.Path("docs/shorts").mkdir(parents=True, exist_ok=True)
    shutil.copy(dst / "short.mp4", f"docs/shorts/{slug}.mp4")
    return t


def poll():
    state = load(STATE, {"offset": 0})
    dispatch = set()
    updates = tg("getUpdates", offset=state["offset"], timeout=0,
                 allowed_updates=json.dumps(["callback_query"]))
    for u in updates:
        state["offset"] = u["update_id"] + 1
        q = u.get("callback_query")
        if not q or str(q["from"]["id"]) != str(CHAT):
            continue
        action, _, slug = q.get("data", "").partition(":")
        reply = "Already handled."
        if action == "npost":
            t = approve_story(slug, auto=False)
            if t:
                reply = f"✅ {slug} posts at {central(t)} Central."
                dispatch.add("POST")
        elif action == "nskip":
            skip_story(slug)
            reply = f"⏭ Skipped {slug}."
        elif action == "spost":
            t = approve_short(slug, auto=False)
            if t:
                reply = f"✅ Short {slug} uploads at {central(t)} Central."
                dispatch.add("SHORT")
        elif action == "sskip":
            if (pathlib.Path("shorts/pending") / slug).exists():
                shutil.rmtree(pathlib.Path("shorts/pending") / slug)
            reply = f"⏭ Skipped Short {slug}."
        tg("answerCallbackQuery", callback_query_id=q["id"], text=reply[:200])
        tg("sendMessage", chat_id=CHAT, text=reply)
    save(STATE, state)

    # auto-post stories unanswered for 30+ minutes
    covered = {c["slug"]: c for c in load(COVERED, [])}
    for folder in sorted(pathlib.Path("posts/pending").glob("*/")):
        c = covered.get(folder.name, {})
        if c.get("status") == "offered" and c.get("offered") and now() - parse(c["offered"]) >= AUTO_AFTER:
            t = approve_story(folder.name, auto=True)
            if t:
                tg("sendMessage", chat_id=CHAT, text=f"⏰ No answer, so {folder.name} posts automatically at {central(t)} Central.")
                dispatch.add("POST")

    # Shorts: auto-post unanswered ones, offer freshly rendered ones
    for folder in sorted(pathlib.Path("shorts/pending").glob("*/")):
        sj = folder / "short.json"
        if not sj.exists():
            continue
        s = json.loads(sj.read_text())
        if s.get("offered"):
            if now() - parse(s["offered"]) >= AUTO_AFTER:
                t = approve_short(folder.name, auto=True)
                if t:
                    tg("sendMessage", chat_id=CHAT, text=f"⏰ No answer, so the Short {folder.name} uploads automatically at {central(t)} Central.")
                    dispatch.add("SHORT")
        elif s.get("auto_offer") and (folder / "short.mp4").exists():
            offer_short(folder)

    for d in sorted(dispatch):
        print(f"DISPATCH_{d}")


def main():
    if not TOKEN or not CHAT:
        sys.exit("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set")
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "offer":
        folder = sys.argv[2].rstrip("/")
        if folder.startswith("shorts/"):
            offer_short(folder)
        else:
            offer_story(folder)
    elif cmd == "notify":
        tg("sendMessage", chat_id=CHAT, text=" ".join(sys.argv[2:])[:4096])
    elif cmd == "poll":
        poll()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
