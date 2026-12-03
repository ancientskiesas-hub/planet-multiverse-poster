"""One-time 'Connect X' flow: gets an X OAuth 2.0 refresh token with posting + image scopes.

Opens a GitHub issue with a sign-in link. After approving on X you land on the repo page;
paste that full address as a comment on the issue. This script (already waiting) swaps the
code within a second or two — X codes expire after 30 seconds — saves the new refresh token
into the X_REFRESH_TOKEN secret, deletes the comment and closes the issue.
"""
import base64, hashlib, json, os, secrets, subprocess, sys, time, urllib.parse

import requests

REPO = os.environ["GITHUB_REPOSITORY"]
OWNER = REPO.split("/")[0]
REDIRECT = f"https://github.com/{REPO}"
SCOPES = "tweet.read tweet.write users.read media.write offline.access"
CID, CSEC = os.environ["X_CLIENT_ID"], os.environ["X_CLIENT_SECRET"]


def gh(*args, token=None, inp=None):
    env = {**os.environ, "GH_TOKEN": token or os.environ["GITHUB_TOKEN"]}
    r = subprocess.run(["gh", *args], env=env, input=inp, text=True, capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr)
    return r.stdout


verifier = secrets.token_urlsafe(64)
challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
state = secrets.token_urlsafe(16)
url = "https://x.com/i/oauth2/authorize?" + urllib.parse.urlencode({
    "response_type": "code", "client_id": CID, "redirect_uri": REDIRECT, "scope": SCOPES,
    "state": state, "code_challenge": challenge, "code_challenge_method": "S256"})

body = f"""**Connect X to the Planet Multiverse poster**

1. Open this link (signed in as @PlntMultiverse) and click **Authorize app**: [Sign in with X]({url})
2. You'll land on this repo's main page. Straight away, copy the **whole address** from the browser bar.
3. Paste it as a comment here and click **Comment** — you have about 30 seconds.

This issue waits for 15 minutes, then closes itself.
"""
issue = json.loads(gh("api", f"repos/{REPO}/issues", "-f", "title=Connect X", "-f", f"body={body}"))
num = issue["number"]
print(f"Issue opened: {issue['html_url']}")

deadline = time.time() + 15 * 60
seen = set()
while time.time() < deadline:
    comments = json.loads(gh("api", f"repos/{REPO}/issues/{num}/comments?per_page=100"))
    for c in comments:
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
        r = requests.post("https://api.x.com/2/oauth2/token", auth=(CID, CSEC), data={
            "grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT,
            "code_verifier": verifier, "client_id": CID}, timeout=30)
        if not r.ok:
            msg = f"X didn't accept that code ({r.status_code}). It may have expired — click the sign-in link again and paste faster."
            print(msg, r.text[:300])
            gh("api", f"repos/{REPO}/issues/{num}/comments", "-f", f"body={msg}")
            continue
        tok = r.json()
        print(f"::add-mask::{tok['refresh_token']}")
        print(f"::add-mask::{tok['access_token']}")
        gh("secret", "set", "X_REFRESH_TOKEN", "--repo", REPO, token=os.environ["GH_PAT"], inp=tok["refresh_token"])
        done = f"✅ Connected! X permissions: `{tok.get('scope')}`"
        print(done)
        gh("api", f"repos/{REPO}/issues/{num}/comments", "-f", f"body={done}")
        gh("api", "-X", "PATCH", f"repos/{REPO}/issues/{num}", "-f", "state=closed")
        sys.exit(0)
    time.sleep(1.5)

gh("api", f"repos/{REPO}/issues/{num}/comments", "-f", "body=Timed out — run **Connect X** again when ready.")
gh("api", "-X", "PATCH", f"repos/{REPO}/issues/{num}", "-f", "state=closed")
sys.exit(1)
