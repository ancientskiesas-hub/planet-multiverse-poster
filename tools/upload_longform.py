"""Upload a This Week at Marvel episode to the Planet Multiverse YouTube channel only (no Facebook/Instagram).

  python tools/upload_longform.py longform/<folder>

Reads <folder>/episode.mp4 and <folder>/youtube.json:
  {"publish_at": "2026-12-17T01:00:00Z", "title": "...", "description": "...", "tags": [...]}
Uploads as private with YouTube's own scheduled publish time (publishAt), so YouTube makes it public then.
Writes <folder>/uploaded.json with the video id; if that file exists, nothing uploads again.
Only run after Matthew says yes to posting that episode.
"""
import json, os, pathlib, sys
import requests

folder = pathlib.Path(sys.argv[1])
done_f = folder / "uploaded.json"
if done_f.exists():
    print(f"Already uploaded: {done_f.read_text()}")
    sys.exit(0)
spec = json.loads((folder / "youtube.json").read_text())

tok = requests.post("https://oauth2.googleapis.com/token", data={
    "grant_type": "refresh_token", "refresh_token": os.environ["YT_REFRESH_TOKEN"],
    "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"]}, timeout=30)
if not tok.ok:
    sys.exit(f"YouTube token refresh failed (run Connect YouTube): {tok.status_code} {tok.text[:300]}")
tok = tok.json()["access_token"]

status = {"privacyStatus": "private", "selfDeclaredMadeForKids": False}
if spec.get("publish_at"):
    status["publishAt"] = spec["publish_at"]
meta = {"snippet": {"title": spec["title"][:100], "description": spec["description"][:5000],
                    "tags": spec.get("tags", []), "categoryId": "24"}, "status": status}
init = requests.post(
    "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
    headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
             "X-Upload-Content-Type": "video/mp4"}, data=json.dumps(meta), timeout=60)
if not init.ok:
    sys.exit(f"YouTube upload start failed: {init.status_code} {init.text[:400]}")
with open(folder / "episode.mp4", "rb") as f:
    up = requests.put(init.headers["Location"], data=f, headers={"Content-Type": "video/mp4"}, timeout=1800)
if not up.ok:
    sys.exit(f"YouTube upload failed: {up.status_code} {up.text[:400]}")
v = up.json()
st = v.get("status", {})
result = {"youtube": v["id"], "url": f"https://youtu.be/{v['id']}", "privacyStatus": st.get("privacyStatus"),
          "publishAt": st.get("publishAt"), "uploadStatus": st.get("uploadStatus")}
done_f.write_text(json.dumps(result, indent=2))
print(json.dumps(result, indent=2))
