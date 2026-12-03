import os, requests
r = requests.get(f"https://graph.facebook.com/v21.0/{os.environ['IG_USER_ID']}/media",
                 params={"fields": "id,timestamp,media_type,caption,permalink", "limit": 15,
                         "access_token": os.environ["FB_PAGE_TOKEN"]}, timeout=60)
print(r.status_code)
for m in r.json().get("data", []):
    print(m["timestamp"], m["media_type"], m["id"], m.get("permalink"), "|", (m.get("caption") or "")[:70].replace("\n", " "))
if not r.ok: print(r.text[:500])
