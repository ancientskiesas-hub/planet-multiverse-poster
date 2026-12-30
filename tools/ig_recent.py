import os, requests
r = requests.get(f"https://graph.facebook.com/v21.0/{os.environ['IG_USER_ID']}/media",
                 params={"fields": "id,timestamp,media_type,caption,permalink", "limit": 15,
                         "access_token": os.environ["FB_PAGE_TOKEN"]}, timeout=60)
print(r.status_code)
for m in r.json().get("data", []):
    print(m["timestamp"], m["media_type"], m["id"], m.get("permalink"), "|", (m.get("caption") or "")[:70].replace("\n", " "))
if not r.ok: print(r.text[:500])

# Permission names on the Page token (comments under our own Facebook posts need pages_manage_engagement)
import os as _os, requests as _rq
_t = _os.environ["FB_PAGE_TOKEN"]
_r = _rq.get("https://graph.facebook.com/v21.0/debug_token", params={"input_token": _t, "access_token": _t}, timeout=30)
_s = (_r.json().get("data") or {}).get("scopes", []) if _r.ok else []
print("Facebook permissions:", ", ".join(sorted(_s)) or f"couldn't read ({_r.status_code})")
print("Can comment on own posts:", "yes" if "pages_manage_engagement" in _s else "NO, pages_manage_engagement is missing")
