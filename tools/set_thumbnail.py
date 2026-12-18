"""Set the custom thumbnail on an uploaded This Week at Marvel episode.

  python tools/set_thumbnail.py longform/<folder>

Reads <folder>/uploaded.json (video id) and <folder>/thumbnail.jpg (16:9, under 2 MB),
then calls YouTube's thumbnails.set. Writes <folder>/thumbnail-set.json.
Only run after Matthew says yes to that thumbnail.
"""
import json, os, pathlib, sys
import requests

folder = pathlib.Path(sys.argv[1])
vid = json.loads((folder / "uploaded.json").read_text())["youtube"]
img = folder / "thumbnail.jpg"
if img.stat().st_size >= 2 * 1024 * 1024:
    sys.exit("thumbnail.jpg must be under 2 MB")
tok = requests.post("https://oauth2.googleapis.com/token", data={
    "grant_type": "refresh_token", "refresh_token": os.environ["YT_REFRESH_TOKEN"],
    "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"]}, timeout=30)
if not tok.ok:
    sys.exit(f"YouTube token refresh failed: {tok.status_code} {tok.text[:300]}")
tok = tok.json()["access_token"]
r = requests.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}",
                  headers={"Authorization": f"Bearer {tok}", "Content-Type": "image/jpeg"},
                  data=img.read_bytes(), timeout=120)
if not r.ok:
    sys.exit(f"Thumbnail set failed: {r.status_code} {r.text[:500]}")
(folder / "thumbnail-set.json").write_text(json.dumps({"youtube": vid, "result": r.json()}, indent=2))
print("thumbnail set on", vid)
