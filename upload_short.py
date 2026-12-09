"""Upload approved Planet Multiverse Shorts: YouTube Short + Instagram Reel + Facebook Page video.

Each folder in shorts/approved/<slug>/ holds short.mp4 and short.json, where short.json also has:
  "post_at": "2026-12-03T18:00:00Z",          # when to publish (this run waits up to 5.5 hours)
  "yt_title": "...", "yt_description": "...", "yt_tags": ["Marvel", ...],
  "reel_caption": "...",                         # Instagram + Facebook caption (hashtags OK)
The video is served to Instagram/Facebook from GitHub Pages: docs/shorts/<slug>.mp4.
Progress is saved in uploaded.json after each platform, so nothing ever uploads twice.
"""
import json, os, pathlib, subprocess, sys, time
from datetime import datetime, timezone

import requests

GRAPH = "https://graph.facebook.com/v21.0"
REPO = os.environ.get("GITHUB_REPOSITORY", "ancientskiesas-hub/planet-multiverse-poster")
OWNER, NAME = REPO.split("/")
ROOT = pathlib.Path("shorts/approved")


def check(r, what):
    if not r.ok:
        raise RuntimeError(f"{what} failed: {r.status_code} {r.text[:400]}")
    return r.json() if r.content else {}


def pages_url(slug):
    return f"https://{OWNER}.github.io/{NAME}/shorts/{slug}.mp4"


def wait_for_pages(url):
    for _ in range(40):  # GitHub Pages can take a minute or two to publish a new file
        r = requests.head(url, timeout=30, allow_redirects=True)
        if r.ok:
            return
        time.sleep(15)
    raise RuntimeError(f"video not reachable at {url} (is GitHub Pages on, serving /docs?)")


# ---------- YouTube ----------
def yt_token():
    r = check(requests.post("https://oauth2.googleapis.com/token", data={
        "grant_type": "refresh_token", "refresh_token": os.environ["YT_REFRESH_TOKEN"],
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"]}, timeout=30),
        "YouTube token refresh (if expired, run the Connect YouTube action)")
    return r["access_token"]


def post_youtube(folder, spec):
    tok = yt_token()
    title = spec["yt_title"][:100]
    meta = {"snippet": {"title": title, "description": spec.get("yt_description", ""),
                        "tags": spec.get("yt_tags", []), "categoryId": "24"},  # Entertainment
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
    init = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4"}, data=json.dumps(meta), timeout=60)
    check(init, "YouTube upload start")
    with open(folder / "short.mp4", "rb") as f:
        up = requests.put(init.headers["Location"], data=f, headers={"Content-Type": "video/mp4"}, timeout=600)
    v = check(up, "YouTube upload")
    status = v.get("status", {}).get("privacyStatus")
    print(f"{folder.name}: YouTube video {v['id']} is {status}"
          + (" (Google keeps uploads from unaudited apps private: switch it to Public in YouTube Studio)" if status == "private" else ""))
    return v["id"]


# ---------- Instagram Reel ----------
def ig_existing(caption, token, ig):
    key = caption.strip()[:80]
    # Only Reels (VIDEO) count: a news carousel with the same caption opening is not this Short (Dec 9, 2026).
    r = requests.get(f"{GRAPH}/{ig}/media", params={"fields": "id,caption,media_type", "limit": 25, "access_token": token}, timeout=60)
    for m in (r.json().get("data", []) if r.ok else []):
        if m.get("media_type") == "VIDEO" and (m.get("caption") or "").strip()[:80] == key:
            return m["id"]
    return None


def post_instagram(folder, spec):
    token, ig = os.environ["FB_PAGE_TOKEN"], os.environ["IG_USER_ID"]
    cap = spec["reel_caption"]
    if (e := ig_existing(cap, token, ig)):
        print(f"{folder.name}: Reel already on Instagram ({e})")
        return e
    url = pages_url(folder.name)
    wait_for_pages(url)
    c = check(requests.post(f"{GRAPH}/{ig}/media", data={
        "media_type": "REELS", "video_url": url, "caption": cap, "share_to_feed": "true",
        "access_token": token}, timeout=60), "IG reel container")
    for _ in range(60):  # video processing can take a few minutes
        s = check(requests.get(f"{GRAPH}/{c['id']}", params={"fields": "status_code,status", "access_token": token},
                               timeout=30), "IG reel status")
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram couldn't process the video: {s}")
        time.sleep(10)
    try:
        p = check(requests.post(f"{GRAPH}/{ig}/media_publish", data={"creation_id": c["id"], "access_token": token},
                                timeout=60), "IG reel publish")
        return p["id"]
    except RuntimeError:
        time.sleep(20)  # Instagram can report an error yet publish
        if (e := ig_existing(cap, token, ig)):
            return e
        raise


# ---------- Facebook Page video ----------
def post_facebook(folder, spec):
    token, page = os.environ["FB_PAGE_TOKEN"], os.environ["FB_PAGE_ID"]
    url = pages_url(folder.name)
    wait_for_pages(url)
    v = check(requests.post(f"{GRAPH}/{page}/videos", data={
        "file_url": url, "description": spec["reel_caption"], "title": spec["yt_title"][:100],
        "access_token": token}, timeout=300), "Facebook video")
    return v.get("id")


PLATFORMS = [("youtube", post_youtube), ("facebook", post_facebook), ("instagram", post_instagram)]


def save(label):
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    sh = lambda *a: subprocess.run(list(a), capture_output=True, text=True)
    sh("git", "config", "user.name", "pm-poster"); sh("git", "config", "user.email", "pm-poster@users.noreply.github.com")
    sh("git", "add", "-A", "shorts/approved")
    if sh("git", "diff", "--cached", "--quiet").returncode == 0:
        return
    sh("git", "commit", "-m", f"Short uploaded: {label}")
    for _ in range(6):
        sh("git", "pull", "--rebase", "-q", "origin", "main")
        if sh("git", "push", "-q", "origin", "HEAD:main").returncode == 0:
            return
        time.sleep(5)


def main():
    failures = 0
    if os.environ.get("GITHUB_ACTIONS"):
        # A queued run checks out the commit that triggered it, which can predate an earlier run's
        # uploaded.json. Pull the latest main first so a Short is never uploaded twice (Dec 4, 2026).
        subprocess.run(["git", "pull", "-q", "--rebase", "origin", "main"], capture_output=True)
    folders = [p for p in ROOT.glob("*") if (p / "short.json").exists() and (p / "short.mp4").exists()]
    folders.sort(key=lambda p: json.loads((p / "short.json").read_text()).get("post_at", ""))
    for folder in folders:
        spec = json.loads((folder / "short.json").read_text())
        done_f = folder / "uploaded.json"
        done = json.loads(done_f.read_text()) if done_f.exists() else {}
        if all(n in done for n, _ in PLATFORMS):
            continue
        if spec.get("post_at"):
            wait = (datetime.fromisoformat(spec["post_at"].replace("Z", "+00:00")) - datetime.now(timezone.utc)).total_seconds()
            if wait > 330 * 60:
                print(f"{folder.name}: scheduled for {spec['post_at']}; a later run will upload it")
                continue
            if wait > 0:
                print(f"{folder.name}: waiting {int(wait)}s until {spec['post_at']}")
                time.sleep(wait)
                if os.environ.get("GITHUB_ACTIONS"):  # another run may have uploaded it meanwhile
                    subprocess.run(["git", "pull", "-q", "--rebase", "origin", "main"], capture_output=True)
                    done = json.loads(done_f.read_text()) if done_f.exists() else {}
        for name, fn in PLATFORMS:
            if name in done:
                continue
            try:
                done[name] = fn(folder, spec)
                print(f"{folder.name}: uploaded to {name} ({done[name]})")
            except Exception as e:
                failures += 1
                print(f"{folder.name}: {name} FAILED - {e}", file=sys.stderr)
            done_f.write_text(json.dumps(done, indent=2))
            save(f"{folder.name} {name}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
