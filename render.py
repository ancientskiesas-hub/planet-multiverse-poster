"""Render a Planet Multiverse post package in the house style (full-photo style, Matthew, Dec 10, 2026).

Usage:  python3 render.py posts/pending/<slug>
Reads <slug>/design.json and the images in that folder; writes x-card.png and ig-1..N.png.

Look: the photo fills the whole post, dark fade at the bottom, big bold all-caps headline (Anton) on the
picture with teal keywords, PM logo badge top-right, small topic pill top-left (red for LEAK/RUMOR),
"SWIPE >" tag on slide 1. X card (16:9, X + Facebook) has its headline centered.

design.json:
{
  "x": {"pill": "SOUNDTRACK", "headline": "Silvestri's <t>Doomsday</t> score is out early",
        "img": "a.jpg", "pos": "50% 30%"},
  "slides": [ {"pill": "SOUNDTRACK", "headline": "The <t>Doomsday</t> score is out",
               "sub": "optional one short line", "img": "b.jpg", "pos": "50% 30%"},
              ... 2 to 4 slides (don't pad) ... ]
}
<t>word</t> = teal highlight. Keep headlines short and punchy (about 4-10 words); details go in the caption.
"pos" = focal point (x% y%) for the crop. "fit": "contain" shows the whole image on a blurred copy of
itself (posters, covers, tall art). "size" overrides the headline font size. "swipe": false hides the tag.
Old designs with x.panels still work (first panel is used).

IMAGE QUALITY GATE (Matthew, Dec 10: "some images just seem pixelated"): a full-photo slide needs a big
source. If an image would be blown up more than 1.35x, render.py stops with LOW-RES and names the image.
Fix it by fetching a bigger version (drop ?w=/resize params, use the original upload, official stills),
picking another image, or using "fit": "contain" for that slide. "lowres_ok": true overrides (avoid).
"""
import base64, io, json, pathlib, re, sys
from PIL import Image, ImageFilter
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).parent
folder = pathlib.Path(sys.argv[1])
spec = json.loads((folder / "design.json").read_text())
MAX_UPSCALE = 1.35
ANTON = ROOT / "assets/fonts/Anton-Regular.ttf"


def b64(raw, mime):
    return f"data:{mime};base64," + base64.b64encode(raw).decode()


LOGO = b64((ROOT / "assets/pm-logo.png").read_bytes(), "image/png")
FONT = b64(ANTON.read_bytes(), "font/ttf")
fmt = lambda s: re.sub(r"<t>(.*?)</t>", r'<span class="t">\1</span>', s or "")
problems = []


def pct(pos):
    try:
        x, y = (float(v.strip("%")) / 100 for v in pos.split())
        return x, y
    except Exception:
        return .5, .5


def prepared(s, w, h, label):
    """Crop/scale the image in Python (Lanczos + light sharpening) so the browser never upscales it."""
    im = Image.open(folder / s["img"]).convert("RGB")
    iw, ih = im.size
    if s.get("fit") == "contain":
        # whole image in the upper part of the post, so the headline sits below it on the dark fill
        bw, bh, top = (w, round(h * .62), round(h * .085)) if h > w else (round(w * .62), h, 0)
        scale = min(bw / iw, bh / ih)
        if scale > MAX_UPSCALE and not s.get("lowres_ok"):
            problems.append(f"{label}: {s['img']} is {iw}x{ih}, would be blown up {scale:.2f}x")
        fg = im.resize((max(1, round(iw * scale)), max(1, round(ih * scale))), Image.LANCZOS)
        bg = im.resize((w // 8, h // 8)).filter(ImageFilter.GaussianBlur(4)).resize((w, h), Image.LANCZOS)
        bg = Image.eval(bg, lambda v: int(v * .55))
        bg.paste(fg, ((w - fg.width) // 2, top + (bh - fg.height) // 2))
        out = bg
        scale_used = scale
    else:
        scale = max(w / iw, h / ih)
        if scale > MAX_UPSCALE and not s.get("lowres_ok"):
            problems.append(f"{label}: {s['img']} is {iw}x{ih}, would be blown up {scale:.2f}x")
        cw, ch = w / scale, h / scale
        fx, fy = pct(s.get("pos", "50% 35%"))
        left, top = (iw - cw) * fx, (ih - ch) * fy
        out = im.crop((round(left), round(top), round(left + cw), round(top + ch))).resize((w, h), Image.LANCZOS)
        scale_used = scale
    if scale_used > 1.05:
        out = out.filter(ImageFilter.UnsharpMask(radius=1.4, percent=70, threshold=2))
    buf = io.BytesIO()
    out.save(buf, "JPEG", quality=93)
    return b64(buf.getvalue(), "image/jpeg")


CSS = """
@font-face{font-family:Anton;src:url(%s)}
*{margin:0;box-sizing:border-box}
body{width:%dpx;height:%dpx;overflow:hidden;position:relative;background:#05070d;color:#fff;font-family:'Inter Display',Inter,sans-serif}
.photo{position:absolute;inset:0;width:100%%;height:100%%}
.shade{position:absolute;inset:0;background:linear-gradient(180deg,#05070d66 0%%,transparent 16%%,transparent 42%%,#05070dcc 66%%,#05070d 100%%)}
.logo{position:absolute;top:34px;right:34px;display:flex;align-items:center;gap:12px;background:#05070d8c;padding:10px 18px 10px 12px;border-radius:999px;border:2px solid #2ee0c4aa}
.logo img{height:46px}
.logo span{font:800 22px 'Inter Display',Inter;letter-spacing:1px}
.pill{position:absolute;top:40px;left:40px;background:#2ee0c4;color:#062320;font:800 24px 'Inter Display',Inter;padding:10px 20px;border-radius:999px;text-transform:uppercase}
.pill.leak{background:#ff3b5c;color:#fff}
.txt{position:absolute;left:%dpx;right:%dpx;bottom:%dpx;text-align:center}
.swipe{display:inline-block;background:#2ee0c4;color:#062320;font:400 40px Anton;padding:4px 18px 6px;margin-bottom:22px;transform:skew(-8deg);letter-spacing:1px}
.h{font:400 %dpx/1.02 Anton;text-transform:uppercase;letter-spacing:.5px;text-shadow:0 4px 24px #000a}
.t{color:#2ee0c4}
.sub{margin-top:18px;font:600 30px/1.3 'Inter Display',Inter;opacity:.92}
"""


def page(w, h, s, label, size, side, bottom, swipe):
    p = (s.get("pill") or "").strip()
    pill = f'<div class="pill{" leak" if p.upper() in ("LEAK", "RUMOR") else ""}">{p}</div>' if p else ""
    sw = '<div class="swipe">SWIPE &#8250;</div><br>' if swipe else ""
    sub = f'<div class="sub">{fmt(s["sub"])}</div>' if s.get("sub") else ""
    return f"""<html><head><style>{CSS % (FONT, w, h, side, side, bottom, s.get('size', size))}</style></head><body>
<img class="photo" src="{prepared(s, w, h, label)}"><div class="shade"></div>{pill}
<div class="logo"><img src="{LOGO}"><span>PLANET MULTIVERSE</span></div>
<div class="txt">{sw}<div class="h">{fmt(s['headline'])}</div>{sub}</div></body></html>"""


x = dict(spec["x"])
if "img" not in x and x.get("panels"):
    x.update({k: v for k, v in x["panels"][0].items() if k in ("img", "pos", "fit", "lowres_ok")})
n = len(spec["slides"])
pages = [("x-card", 1600, 900, page(1600, 900, x, "x-card", 88, 120, 60, False))]
for i, s in enumerate(spec["slides"], 1):
    pages.append((f"ig-{i}", 1080, 1350, page(1080, 1350, s, f"slide {i}", 96, 56, 70, s.get("swipe", i == 1 and n > 1))))

if problems:
    print("LOW-RES: these images would look pixelated. Get a bigger version, pick another image, or use \"fit\": \"contain\".")
    print("\n".join("  " + p for p in problems))
    sys.exit(2)

with sync_playwright() as pw:
    b = pw.chromium.launch()
    for name, w, h, html in pages:
        pg = b.new_page(viewport={"width": w, "height": h})
        pg.set_content(html)
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(folder / f"{name}.png"))
    b.close()
print("rendered", ", ".join(n for n, *_ in pages))
