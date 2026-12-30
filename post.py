"""Planet Multiverse auto-poster.

Posts every approved story folder in posts/approved/ that hasn't been posted yet
to the Facebook Page, Instagram (carousel) and X, then writes posted.json in the
folder so it is never posted twice.

Each story folder holds the images plus a post.json like:
{
  "x_text": "...",
  "fb_text": "...",
  "ig_caption": "...",
  "x_image": "card.png",
  "fb_image": "card.png",
  "ig_images": ["slide1.png", "slide2.png", "slide3.png", "slide4.png"],
  "x_thread": [{"text": "why it matters"}, {"text": "comparison + question?", "image": "ig-2.png"}],  # optional
  "fb_comments": ["extra fact", "question?"]                                                        # optional
}
Any platform whose fields are missing is skipped.
"""
import json
import os
import pathlib
import random
import subprocess
import sys
import time

import requests

GRAPH = "https://graph.facebook.com/v21.0"
REPO = os.environ["GITHUB_REPOSITORY"]          # e.g. matty/planet-multiverse-poster
SHA = os.environ.get("GITHUB_SHA", "main")
ROOT = pathlib.Path("posts/approved")


def raw_url(path: pathlib.Path) -> str:
    return f"https://raw.githubusercontent.com/{REPO}/{SHA}/{path.as_posix()}"


def check(resp, what):
    if not resp.ok:
        raise RuntimeError(f"{what} failed: {resp.status_code} {resp.text[:500]}")
    return resp.json()


# ---------- Facebook Page ----------
def post_facebook(folder, spec):
    token, page = os.environ["FB_PAGE_TOKEN"], os.environ["FB_PAGE_ID"]
    data = check(requests.post(f"{GRAPH}/{page}/photos", data={
        "url": raw_url(folder / spec["fb_image"]),
        "caption": spec["fb_text"],
        "access_token": token,
    }, timeout=60), "Facebook post")
    return data.get("post_id") or data.get("id")


# ---------- Instagram carousel ----------
def wait_ready(container_id, token, tries=20, pause=8):
    for _ in range(tries):
        s = check(requests.get(f"{GRAPH}/{container_id}", params={
            "fields": "status_code", "access_token": token}, timeout=30), "IG status")
        if s.get("status_code") == "FINISHED":
            return
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram rejected media {container_id} ({s.get('status_code')})")
        time.sleep(pause)
    raise RuntimeError("Instagram media took too long to process")


def ig_already_posted(spec, token, ig):
    """Return the media id if a post with this caption is already on the account (last ~25 posts)."""
    key = (spec.get("ig_caption") or "").strip()[:80]
    if not key:
        return None
    r = requests.get(f"{GRAPH}/{ig}/media", params={"fields": "id,caption,media_type", "limit": 25,
                                                   "access_token": token}, timeout=60)
    if not r.ok:
        raise RuntimeError(f"IG duplicate check failed: {r.status_code} {r.text[:300]}")
    for m in r.json().get("data", []):
        # Only compare against feed posts: a Short's Reel can share the story's caption opening.
        if m.get("media_type") == "VIDEO":
            continue
        if (m.get("caption") or "").strip()[:80] == key:
            return m["id"]
    return None


def post_instagram(folder, spec):
    """Upload once, then on later retries only re-try the final publish.

    The ready-to-publish carousel id is kept in ig_container.json (Instagram keeps it for
    24 hours), so a retry after a block costs 1-2 API calls instead of ~20-40.
    """
    token, ig = os.environ["FB_PAGE_TOKEN"], os.environ["IG_USER_ID"]
    # Instagram sometimes answers a publish with an error ("action is blocked") but
    # publishes anyway, so always check the account first: never post the same caption twice.
    existing = ig_already_posted(spec, token, ig)
    if existing:
        print(f"{folder.name}: already on Instagram ({existing}), not posting again")
        (folder / "ig_container.json").unlink(missing_ok=True)
        return existing
    saved = folder / "ig_container.json"
    creation = None
    if saved.exists():
        info = json.loads(saved.read_text())
        if time.time() - info.get("created", 0) < 23 * 3600:
            creation = info["id"]
            print(f"{folder.name}: reusing uploaded Instagram carousel {creation}")
    if not creation:
        images = spec["ig_images"]
        if len(images) == 1:
            c = check(requests.post(f"{GRAPH}/{ig}/media", data={
                "image_url": raw_url(folder / images[0]),
                "caption": spec["ig_caption"], "access_token": token}, timeout=60), "IG media")
            creation = c["id"]
        else:
            children = []
            for img in images:
                c = check(requests.post(f"{GRAPH}/{ig}/media", data={
                    "image_url": raw_url(folder / img),
                    "is_carousel_item": "true", "access_token": token}, timeout=60), "IG slide")
                children.append(c["id"])
            for cid in children:  # check readiness after all uploads (fewer calls)
                wait_ready(cid, token)
            c = check(requests.post(f"{GRAPH}/{ig}/media", data={
                "media_type": "CAROUSEL", "children": ",".join(children),
                "caption": spec["ig_caption"], "access_token": token}, timeout=60), "IG carousel")
            creation = c["id"]
        wait_ready(creation, token)
        saved.write_text(json.dumps({"id": creation, "created": time.time()}))
    try:
        p = check(requests.post(f"{GRAPH}/{ig}/media_publish", data={
            "creation_id": creation, "access_token": token}, timeout=60), "IG publish")
    except RuntimeError as e:
        time.sleep(20)  # the error can be a false alarm: see if it went up anyway
        existing = ig_already_posted(spec, token, ig)
        if existing:
            print(f"{folder.name}: Instagram reported an error but the post is live ({existing})")
            saved.unlink(missing_ok=True)
            return existing
        if "EXPIRED" in str(e) or "does not exist" in str(e):
            saved.unlink(missing_ok=True)  # container gone: next try re-uploads
        raise
    saved.unlink(missing_ok=True)
    return p["id"]


# ---------- X (OAuth 2.0 user token, refreshed each run) ----------
# X apps made after Dec 1, 2026 can't use OAuth 1.0a. OAuth 2.0 access tokens
# last ~2 hours and each refresh token works only once, so every run swaps the
# refresh token for a fresh pair and immediately saves the new refresh token
# back into the repo's X_REFRESH_TOKEN secret (needs GH_PAT).
_x_token = None


def x_access_token():
    global _x_token
    if _x_token:
        return _x_token
    r = check(requests.post(
        "https://api.x.com/2/oauth2/token",
        auth=(os.environ["X_CLIENT_ID"], os.environ["X_CLIENT_SECRET"]),
        data={"grant_type": "refresh_token",
              "refresh_token": os.environ["X_REFRESH_TOKEN"],
              "client_id": os.environ["X_CLIENT_ID"]},
        timeout=60), "X token refresh")
    new_refresh = r.get("refresh_token")
    if new_refresh:
        print(f"::add-mask::{new_refresh}")
        subprocess.run(["gh", "secret", "set", "X_REFRESH_TOKEN", "--repo", REPO],
                       input=new_refresh, text=True, check=True,
                       env={**os.environ, "GH_TOKEN": os.environ["GH_PAT"]})
        os.environ["X_REFRESH_TOKEN"] = new_refresh
    print(f"X token scopes: {r.get('scope')}")
    _x_token = r["access_token"]
    print(f"::add-mask::{_x_token}")
    return _x_token


class Bearer(requests.auth.AuthBase):
    def __call__(self, req):
        req.headers["Authorization"] = f"Bearer {x_access_token()}"
        return req


def x_media(path):
    with open(path, "rb") as f:
        up = check(requests.post("https://api.x.com/2/media/upload", auth=Bearer(), files={"media": f},
                                 data={"media_category": "tweet_image"}, timeout=120), "X media upload")
    return (up.get("data") or {}).get("id") or up.get("media_id_string")


def x_tweet(text, image=None, reply_to=None):
    body = {"text": text}
    if image:
        body["media"] = {"media_ids": [x_media(image)]}
    if reply_to:
        body["reply"] = {"in_reply_to_tweet_id": reply_to}
    return check(requests.post("https://api.x.com/2/tweets", auth=Bearer(), json=body, timeout=60), "X post")["data"]["id"]


def post_x(folder, spec):
    return x_tweet(spec["x_text"], folder / spec["x_image"] if spec.get("x_image") else None)


# ---------- Follow-ups under our own posts (Matthew, Dec 30, 2026) ----------
# The main post is already up and saved in posted.json before these run, so a failure here
# is only recorded ("x_thread_error" / "fb_comment_error") and never re-posts anything.
def follow_x(folder, spec, done):
    prev, ids = done["x"], []
    try:
        for part in spec["x_thread"][:4]:
            time.sleep(random.uniform(20, 40))
            img = folder / part["image"] if part.get("image") else None
            prev = x_tweet(part["text"], img if img and img.exists() else None, prev)
            ids.append(prev)
    except Exception as e:
        done["x_thread_error"] = str(e)[:300]
        print(f"{folder.name}: X thread stopped - {e}", file=sys.stderr)
    done["x_thread"] = ids


def follow_facebook(folder, spec, done):
    ids = []
    try:
        for text in spec["fb_comments"][:3]:
            time.sleep(random.uniform(20, 40))
            c = check(requests.post(f"{GRAPH}/{done['facebook']}/comments", data={
                "message": text, "access_token": os.environ["FB_PAGE_TOKEN"]}, timeout=60), "Facebook comment")
            ids.append(c["id"])
    except Exception as e:
        done["fb_comment_error"] = str(e)[:300]
        print(f"{folder.name}: Facebook comment failed - {e}", file=sys.stderr)
    done["fb_comments"] = ids


FOLLOWUPS = [("x", "x_thread", follow_x), ("facebook", "fb_comments", follow_facebook)]


PLATFORMS = [
    ("facebook", "fb_text", post_facebook),
    ("instagram", "ig_caption", post_instagram),
    ("x", "x_text", post_x),
]


def main():
    failures = 0
    def _when(p):
        try:
            return json.loads((p / "post.json").read_text()).get("post_at") or ""
        except Exception:
            return ""
    for folder in sorted((p for p in ROOT.glob("*") if p.is_dir()), key=lambda p: (_when(p), p.name)):
        spec_file = folder / "post.json"
        if not spec_file.exists():
            continue
        done_file = folder / "posted.json"
        done = json.loads(done_file.read_text()) if done_file.exists() else {}
        spec = json.loads(spec_file.read_text())
        # Optional "post_at": ISO UTC time — wait until then (lets approved posts go out spaced apart)
        if spec.get("post_at"):
            from datetime import datetime, timezone
            when = datetime.fromisoformat(spec["post_at"].replace("Z", "+00:00"))
            wait = (when - datetime.now(timezone.utc)).total_seconds()
            if wait > 0 and all(spec.get(k) is None or n in done for n, k, _ in PLATFORMS):
                continue
            if wait > 75 * 60:
                print(f"{folder.name}: scheduled for {spec['post_at']}, too far ahead; a later run will post it")
                continue
            if wait > 0:  # this run stays open and posts it right on time
                print(f"{folder.name}: waiting {int(wait)}s until {spec['post_at']}")
                time.sleep(wait)
        for name, key, fn in PLATFORMS:
            if not spec.get(key) or name in done:
                continue
            try:
                done[name] = fn(folder, spec)
                print(f"{folder.name}: posted to {name} ({done[name]})")
            except Exception as e:  # keep going so one platform can't block the others
                failures += 1
                print(f"{folder.name}: {name} FAILED - {e}", file=sys.stderr)
        done_file.write_text(json.dumps(done, indent=2))
        save_progress(folder.name)
        for name, key, fn in FOLLOWUPS:
            if spec.get(key) and done.get(name) and key not in done:
                fn(folder, spec, done)
                done_file.write_text(json.dumps(done, indent=2))
                save_progress(folder.name)
    sys.exit(1 if failures else 0)


def save_progress(label):
    """Commit posted.json right after each story, so a cancelled or later run never re-posts it."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    sh = lambda *a: subprocess.run(list(a), capture_output=True, text=True)
    sh("git", "config", "user.name", "pm-poster")
    sh("git", "config", "user.email", "pm-poster@users.noreply.github.com")
    sh("git", "add", "-A", "posts/approved")
    if sh("git", "diff", "--cached", "--quiet").returncode == 0:
        return
    sh("git", "commit", "-m", f"Mark posted: {label}")
    for _ in range(6):
        sh("git", "pull", "--rebase", "-q", "origin", "main")
        if sh("git", "push", "-q", "origin", "HEAD:main").returncode == 0:
            return
        time.sleep(5)
    print(f"WARNING: couldn't save posted.json for {label}", file=sys.stderr)


if __name__ == "__main__":
    main()
