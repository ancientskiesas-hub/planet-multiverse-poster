"""CLASSIC style (framed panels, retired Dec 10, 2026; kept for reference). Use render.py for new posts.

Usage:  python3 render.py posts/pending/<slug>
Reads <slug>/design.json and the images in that folder; writes x-card.png and ig-1..4.png.

design.json:
{
  "x": {"pill": "MCU NEWS", "headline": "Mobius is in<br>Avengers:<br><t>Doomsday</t>",
        "sub": "Owen Wilson confirms his return.", "panels": [{"img": "a.jpg", "pos": "40% 22%"},
                                                              {"img": "b.jpg", "pos": "50% 40%"}]},
  "slides": [ {"pill": "MCU NEWS", "headline": "Mobius is <t>back</t>", "sub": "...", "img": "a.jpg", "pos": "40% 20%"},
              ... 2 to 4 slides (don't pad) ... ]
}
<t>word</t> = teal highlight. Leaks/rumors: use pill "LEAK" or "RUMOR" on every card.
"pos" is CSS object-position (x% y%) to keep faces in frame. Use a different image per slide.
"""
import base64, json, mimetypes, pathlib, re, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).parent
folder = pathlib.Path(sys.argv[1])
spec = json.loads((folder / "design.json").read_text())


def data(p):
    p = pathlib.Path(p)
    mime = mimetypes.guess_type(p.name)[0] or "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()


LOGO = data(ROOT / "assets/pm-logo.png")
img = lambda name: data(folder / name)
fmt = lambda s: re.sub(r"<t>(.*?)</t>", r'<span class="t">\1</span>', s or "")

CSS = """
*{margin:0;box-sizing:border-box}
body{width:%dpx;height:%dpx;overflow:hidden;color:#fff;font-family:'Inter Display',Inter,sans-serif;position:relative;
 background:
  linear-gradient(115deg,transparent 30%%,#ffffff10 38%%,transparent 46%%),
  linear-gradient(115deg,transparent 55%%,#ffffff0c 62%%,transparent 70%%),
  linear-gradient(115deg,transparent 8%%,#ffffff08 14%%,transparent 20%%),
  radial-gradient(90%% 70%% at 100%% 10%%,#14757799,transparent 70%%),
  radial-gradient(80%% 60%% at 0%% 0%%,#1b3f8acc,transparent 70%%),
  radial-gradient(80%% 60%% at 100%% 100%%,#0f7a74cc,transparent 70%%),
  linear-gradient(160deg,#16357a 0%%,#0f4f6c 45%%,#0c6468 100%%)}
.brand{position:absolute;display:flex;align-items:center;gap:18px}
.brand span{font:700 30px 'Inter Display',Inter;letter-spacing:.2px;opacity:.85}
.pill{position:absolute;background:#2ee0c4;color:#062320;font:800 27px 'Inter Display',Inter;padding:12px 22px;border-radius:999px;text-transform:uppercase}
.panel{position:absolute;border:3px solid #2ee0c4;border-radius:34px;overflow:hidden;background:#000}
.panel img{width:100%%;height:100%%;object-fit:cover}
.panel .bg{position:absolute;inset:-40px;width:calc(100%% + 80px);height:calc(100%% + 80px);filter:blur(28px) brightness(.6)}
.panel .fit{position:absolute;inset:0;object-fit:contain}
.h{position:absolute;font:800 76px/1.06 'Inter Display',Inter;letter-spacing:-1.5px}
.t{color:#2ee0c4}
.sub{position:absolute;font:500 34px/1.35 'Inter Display',Inter}
.foot{position:absolute;bottom:52px}
.foot i{display:block;width:96px;height:7px;background:#2ee0c4;border-radius:4px;margin-bottom:16px}
.foot span{font:500 26px 'Inter Display',Inter;opacity:.9}
.num{position:absolute;right:70px;top:80px;font:600 26px 'Inter Display',Inter;opacity:.85}
"""

page = lambda w, h, body: f"<html><head><style>{CSS % (w, h)}</style></head><body>{body}</body></html>"
BRAND = lambda l, t, h=62: f'<div class="brand" style="left:{l}px;top:{t}px"><img src="{LOGO}" style="height:{h}px"><span>PLANET MULTIVERSE</span></div>'
FOOT = lambda l: f'<div class="foot" style="left:{l}px"><i></i><span>@PlntMultiverse</span></div>'


def panel(style, p):
    src = img(p["img"])
    if p.get("fit", "contain") == "contain":  # default: whole image visible on a blurred fill (Matthew: "always do that so the photo fits")
        inner = f'<img class="bg" src="{src}"><img class="fit" src="{src}">'
    else:
        inner = f'<img src="{src}" style="object-position:{p.get("pos", "50% 30%")}">'
    return f'<div class="panel" style="{style}">{inner}</div>'


x = spec["x"]
panels = x["panels"]
if len(panels) >= 2:
    right = panel("left:760px;top:68px;width:772px;height:452px", panels[0]) + \
            panel("left:760px;top:540px;width:772px;height:292px", panels[1])
else:
    right = panel("left:760px;top:68px;width:772px;height:764px", panels[0])
X_CARD = page(1600, 900, f"""{BRAND(84, 82, 60)}
<div class="pill" style="left:84px;top:216px">{x['pill']}</div>
<div class="h" style="left:84px;top:312px;width:620px;font-size:{x.get('size', 66)}px">{fmt(x['headline'])}</div>
<div class="sub" style="left:84px;top:{x.get('sub_top', 560)}px;width:620px;font-size:30px">{fmt(x.get('sub'))}</div>
{FOOT(84)}{right}""")

pages = [("x-card", X_CARD, 1600, 900)]
for i, s in enumerate(spec["slides"], 1):
    body = f"""{BRAND(70, 62)}<div class="num">{i}/{len(spec['slides'])}</div>
<div class="pill" style="left:70px;top:160px">{s['pill']}</div>
{panel('left:60px;right:60px;top:240px;height:560px', s)}
<div class="h" style="left:70px;right:70px;top:858px;font-size:{s.get('size', 76)}px">{fmt(s['headline'])}</div>
<div class="sub" style="left:70px;right:70px;top:{s.get('sub_top', 960)}px">{fmt(s.get('sub'))}</div>{FOOT(70)}"""
    pages.append((f"ig-{i}", page(1080, 1350, body), 1080, 1350))

with sync_playwright() as p:
    b = p.chromium.launch()
    for name, html, w, h in pages:
        pg = b.new_page(viewport={"width": w, "height": h})
        pg.set_content(html)
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(folder / f"{name}.png"))
    b.close()
print("rendered", ", ".join(n for n, *_ in pages))
