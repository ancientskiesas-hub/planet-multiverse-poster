"""Planet Multiverse card renderer (house style from Matthew's reference posts)."""
import base64, pathlib
from playwright.sync_api import sync_playwright

D = pathlib.Path(__file__).parent
OUT = D / "out"; OUT.mkdir(exist_ok=True)
b64 = lambda p, mime: f"data:{mime};base64," + base64.b64encode((D / p).read_bytes()).decode()
IMG = b64("mobius.jpg", "image/jpeg")
LOKI = b64("loki-mobius.jpg", "image/jpeg")
POSTER = b64("doomsday-poster.jpg", "image/jpeg")
TRIO = b64("loki-s2-trio.jpg", "image/jpeg")
LOGO = b64("pm-logo.png", "image/png")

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
.brand img{height:62px}
.brand span{font:700 30px 'Inter Display',Inter;letter-spacing:.2px;opacity:.85}
.pill{position:absolute;background:#2ee0c4;color:#062320;font:800 27px 'Inter Display',Inter;
 padding:12px 22px;border-radius:999px;text-transform:uppercase}
.panel{position:absolute;border:3px solid #2ee0c4;border-radius:34px;overflow:hidden;background:#000}
.panel img{width:100%%;height:100%%;object-fit:cover}
.h{position:absolute;font:800 76px/1.06 'Inter Display',Inter;letter-spacing:-1.5px}
.t{color:#2ee0c4}
.sub{position:absolute;font:500 34px/1.35 'Inter Display',Inter}
.foot{position:absolute;bottom:52px}
.foot i{display:block;width:96px;height:7px;background:#2ee0c4;border-radius:4px;margin-bottom:16px}
.foot span{font:500 26px 'Inter Display',Inter;opacity:.9}
.num{position:absolute;right:70px;top:80px;font:600 26px 'Inter Display',Inter;opacity:.85}
"""

def page(w, h, body):
    return f"<html><head><style>{CSS % (w, h)}</style></head><body>{body}</body></html>"

BRAND = lambda l, t, h=62: f'<div class="brand" style="left:{l}px;top:{t}px"><img src="{LOGO}" style="height:{h}px"><span>PLANET MULTIVERSE</span></div>'
FOOT = lambda l: f'<div class="foot" style="left:{l}px"><i></i><span>@PlntMultiverse</span></div>'

X_CARD = page(1600, 900, f"""
{BRAND(84, 82, 60)}
<div class="pill" style="left:84px;top:216px">MCU NEWS</div>
<div class="h" style="left:84px;top:312px;width:620px;font-size:66px">Mobius is in<br>Avengers:<br><span class="t">Doomsday</span></div>
<div class="sub" style="left:84px;top:560px;width:620px;font-size:30px">Owen Wilson confirms his return.<br>&ldquo;No one knew about this.&rdquo;</div>
{FOOT(84)}
<div class="panel" style="left:760px;top:68px;width:772px;height:452px"><img src="{IMG}" style="object-position:40% 22%"></div>
<div class="panel" style="left:760px;top:540px;width:772px;height:292px"><img src="{POSTER}" style="object-position:50% 40%"></div>
""")

def slide(n, pill, body):
    return page(1080, 1350, f"""{BRAND(70, 62)}<div class="num">{n}/4</div>
<div class="pill" style="left:70px;top:160px">{pill}</div>{body}{FOOT(70)}""")

PANEL = lambda pos, h=560, src=None: f'<div class="panel" style="left:60px;right:60px;top:240px;height:{h}px"><img src="{src or IMG}" style="object-position:{pos}"></div>'

S1 = slide(1, "MCU NEWS", f"""{PANEL("40% 20%")}
<div class="h" style="left:70px;right:70px;top:858px">Mobius is <span class="t">back</span></div>
<div class="sub" style="left:70px;right:70px;top:960px">Owen Wilson confirms he's in <i>Avengers: Doomsday</i>.<br>&ldquo;No one knew about this.&rdquo;</div>""")

S2 = slide(2, "BACKSTORY", f"""{PANEL("50% 30%", src=LOKI)}
<div class="h" style="left:70px;right:70px;top:858px">The TVA's <span class="t">best</span> agent</div>
<div class="sub" style="left:70px;right:70px;top:960px">Loki's partner and best friend, last seen in <i>Loki</i> season 2. He wasn't part of Marvel's big <i>Doomsday</i> cast reveal.</div>""")

S3 = slide(3, "THE UPDATE", f"""{PANEL("50% 15%", src=TRIO)}
<div class="h" style="left:70px;right:70px;top:858px">In theaters <span class="t">Dec 18</span></div>
<div class="sub" style="left:70px;right:70px;top:960px">Wilson told GQ he got to play off &ldquo;some of these other iconic Marvel characters.&rdquo;</div>""")

S4 = slide(4, "YOUR TURN", f"""{PANEL("50% 40%", 520, src=POSTER)}
<div class="h" style="left:70px;right:70px;top:820px">Who should Mobius <span class="t">meet?</span></div>
<div class="sub" style="left:70px;right:70px;top:915px">Drop your pick in the comments 👇</div>""")

with sync_playwright() as p:
    b = p.chromium.launch()
    for name, html, w, h in [("x-card", X_CARD, 1600, 900), ("ig-1", S1, 1080, 1350),
                             ("ig-2", S2, 1080, 1350), ("ig-3", S3, 1080, 1350), ("ig-4", S4, 1080, 1350)]:
        pg = b.new_page(viewport={"width": w, "height": h})
        pg.set_content(html); pg.wait_for_timeout(300)
        pg.screenshot(path=str(OUT / f"{name}.png"))
    b.close()
print("done")
