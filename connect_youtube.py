"""One-time 'Connect YouTube' flow: gets a YouTube upload refresh token for the Planet Multiverse channel.

Opens a GitHub issue with a sign-in link. After approving with Google you land on a small
"Almost done" page; copy the address and paste it as a comment on the issue. This script swaps
the code, saves the refresh token into the YT_REFRESH_TOKEN secret, confirms which channel it
can upload to, deletes the comment and closes the issue.
"""
import json, os, secrets, subprocess, sys, time, urllib.parse

import requests

REPO = os.environ["GITHUB_REPOSITORY"]
OWNER = REPO.split("/")[0]
REDIRECT = os.environ.get("YT_REDIRECT") or f"https://{OWNER}.github.io/{REPO.split('/')[1]}/connected.html"
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
CID, CSEC = os.environ["YT_CLIENT_ID"], os.environ["YT_CLIENT_SECRET"]


def gh(*args, token=None, inp=None):
    env = {**os.environ, "GH_TOKEN": token or os.environ["GITHUB_TOKEN"]}
    r = subprocess.run(["gh", *args], env=env, input=inp, text=True, capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr)
    return r.stdout


state = secrets.token_urlsafe(16)
url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
    "client_id": CID, "redirect_uri": REDIRECT, "response_type": "code", "scope": SCOPES,
    "access_type": "offline", "prompt": "select_account consent", "state": state})

body = f"""**Connect YouTube to the Planet Multiverse poster**

1. Open this link: [Sign in with Google]({url})
2. Pick the account that manages **Planet Multiverse**. If it asks which channel, choose **Planet Multiverse**. If Google says the app isn't verified, tap **Advanced**, then **Go to Planet Multiverse Poster**. Then allow access.
3. You'll land on an "Almost done" page. Tap **Copy**, come back here, and paste it as a comment.

The sign-in code lasts a few minutes. This issue waits 20 minutes, then closes itself.
"""
issue = json.loads(gh("api", f"repos/{REPO}/issues", "-f", "title=Connect YouTube", "-f", f"body={body}"))
num = issue["number"]
print(f"Issue opened: {issue['html_url']}")
print(f"Redirect URI in use: {REDIRECT}")

deadline = time.time() + 20 * 60
seen = set()
while time.time() < deadline:
    for c in json.loads(gh("api", f"repos/{REPO}/issues/{num}/comments?per_page=100")):
        if c["id"] in seen:
            continue
        seen.add(c["id"])
        if c["user"]["login"].lower() != OWNER.lower() and c.get("author_association") not in ("OWNER", "MEMBER", "COLLABORATOR"):
            continue
        q = urllib.parse.parse_qs(urllib.parse.urlparse(c["body"].strip()).query)
        code, st = q.get("code", [None])[0], q.get("state", [None])[0]
        gh("api", "-X", "DELETE", f"repos/{REPO}/issues/comments/{c['id']}")
        if not code:
            continue
        if st != state:
            gh("api", f"repos/{REPO}/issues/{num}/comments", "-f", "body=That link was from an older attempt. Please use the sign-in link in this issue.")
            continue
        r = requests.post("https://oauth2.googleapis.com/token", data={
            "grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT,
            "client_id": CID, "client_secret": CSEC}, timeout=30)
        if not r.ok or "refresh_token" not in r.json():
            msg = f"Google didn't accept that ({r.status_code}). Click the sign-in link again and paste the new address."
            print(msg, r.text[:300])
            gh("api", f"repos/{REPO}/issues/{num}/comments", "-f", f"body={msg}")
            continue
        tok = r.json()
        print(f"::add-mask::{tok['refresh_token']}")
        print(f"::add-mask::{tok['access_token']}")
        ch = requests.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "snippet", "mine": "true"},
                          headers={"Authorization": f"Bearer {tok['access_token']}"}, timeout=30).json()
        names = [i["snippet"]["title"] for i in ch.get("items", [])]
        gh("secret", "set", "YT_REFRESH_TOKEN", "--repo", REPO, token=os.environ["GH_PAT"], inp=tok["refresh_token"])
        done = f"✅ Connected! Uploads will go to: **{', '.join(names) or 'unknown channel'}**"
        if names and not any("multiverse" in n.lower() for n in names):
            done += "\n\n⚠️ That isn't Planet Multiverse. Run **Connect YouTube** again and pick the Planet Multiverse channel."
        print(done)
        gh("api", f"repos/{REPO}/issues/{num}/comments", "-f", f"body={done}")
        gh("api", "-X", "PATCH", f"repos/{REPO}/issues/{num}", "-f", "state=closed")
        sys.exit(0)
    time.sleep(2)

gh("api", f"repos/{REPO}/issues/{num}/comments", "-f", "body=Timed out — run **Connect YouTube** again when ready.")
gh("api", "-X", "PATCH", f"repos/{REPO}/issues/{num}", "-f", "state=closed")
sys.exit(1)
