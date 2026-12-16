"""Build a Planet Multiverse "Video no voiceover" Short (1080x1920, ~20-26 s) from a story folder.

House structure (matches Matthew's Deadpool & Wolverine swap Short):
  * full-frame background = the current image, heavily blurred and darkened, teal glow at the bottom
  * PM logo + PLANET MULTIVERSE top-left; a teal pill under it that changes per beat
  * teal-bordered rounded photo panel (portrait images shown whole on a blurred fill)
  * opener = two side-by-side panels with a round teal badge ("SWAP", "VS", "×"...)
  * big left-aligned headline under the panel, teal keywords; fades in with a soft pop
  * poll screen (image panel + question + two buttons + "Tell us in the comments" + bouncing arrow)
  * end card: big PM logo, "Follow for more Marvel news", a mouse pointer clicks Follow -> "Following",
    confetti, @PlntMultiverse
Audio: the PM news bed (100 BPM electric piano, ~-25 dB), soft low pops on text changes, light pops on buttons, a tap on Follow.

Usage:  python3 make_short.py shorts/pending/<slug>
short.json:
{
  "pill": "MARVEL RIVALS",                       # default pill (leaks: "LEAK" / "RUMOR")
  "beats": [
    {"type": "opener", "left": "a.jpg", "right": "b.jpg", "badge": "SWAP", "headline": "Wait... they <t>swapped</t> suits?!", "dur": 3.5},
    {"type": "text", "img": "a.jpg", "pill": "TIMES SQUARE", "headline": "Ryan Reynolds showed up as <t>Wolverine...</t>", "dur": 3.5},
    {"type": "text", "img": "b.jpg", "headline": "...", "keep_text": true, "dur": 2.5},   # same line stays, image crossfades
    {"type": "poll", "pill": "YOUR TURN", "question": "Who wore it <t>better?</t>", "options": ["RYAN AS WOLVERINE", "HUGH AS DEADPOOL"],
     "colors": ["#ffd54a", "#ff5a6a"], "img": "c.jpg", "dur": 4.0}
  ],
  "follow_text": "Follow for more Marvel news",
  "music": "assets/music/other.mp3",             # optional; default = the PM news bed (assets/music/pm_news_bed.py)
  "music_volume": 0.4,                           # optional
  "voiceover": "vo.wav",                         # optional: Matthew's recorded voice (run tools/vo_prep.py on his raw take first)
  "vo_start": 0.25                               # optional: seconds before the voice starts (default 0.25)
}
Voiced Shorts: set each beat's "dur" from the line timings vo_prep.py prints, so every headline lands with its line.
With a voiceover the music bed drops to about 0.2 (unless music_volume is set) and the pops are softer, so the voice leads.
Per beat: "sub" (optional smaller body line(s) under the headline, like the carousel's sub text; fades in 0.6 s after it),
"pos" (object-position for cover crops), "fit": "contain" | "cover" (default: auto by shape).
Writes <slug>/short.mp4 and <slug>/preview-1..4.png.
"""
import base64, json, math, mimetypes, os, pathlib, re, subprocess, sys, tempfile, wave

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).parent
folder = pathlib.Path(sys.argv[1])
spec = json.loads((folder / "short.json").read_text())
img_dir = folder / spec["img_dir"] if spec.get("img_dir") else folder
FPS, W, H = 30, 1080, 1920
END_DUR = 3.6
PANEL = (55, 370, W - 55, 1100)  # left, top, right, bottom
PANEL_ASPECT = (PANEL[2] - PANEL[0]) / (PANEL[3] - PANEL[1])


def data(p):
    p = pathlib.Path(p)
    mime = mimetypes.guess_type(p.name)[0] or "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()


fmt = lambda s: re.sub(r"<t>(.*?)</t>", r'<span class="t">\1</span>', s or "")
beats = [dict(b) for b in spec["beats"]]
t0 = 0.0
for b in beats:
    b["start"] = t0
    b["dur"] = float(b.get("dur", 3.5))
    t0 += b["dur"]
END_START = t0
VO = folder / spec["voiceover"] if spec.get("voiceover") else None
VO_START = float(spec.get("vo_start", 0.25))
if VO:
    import wave as _w
    try:
        with _w.open(str(VO)) as wf:
            vo_len = wf.getnframes() / wf.getframerate()
    except Exception:
        vo_len = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(VO)],
                                      capture_output=True, text=True, check=True).stdout)
    if VO_START + vo_len > END_START + 0.4:
        print(f"WARNING: voiceover ends at {VO_START + vo_len:.1f}s but the beats end at {END_START:.1f}s; lengthen the beats' dur", file=sys.stderr)
TOTAL = t0 + END_DUR

names = sorted({b[k] for b in beats for k in ("img", "left", "right") if b.get(k)})
IMG = {n: data(img_dir / n) for n in names}
ASPECT = {}
for n in names:
    with Image.open(img_dir / n) as im:
        ASPECT[n] = im.width / im.height
for b in beats:
    for k in ("headline", "question", "sub"):
        if k in b:
            b[k] = fmt(b[k])
    b.setdefault("pill", spec.get("pill", "MARVEL NEWS"))
    if b.get("img") and not b.get("fit"):
        b["fit"] = "contain" if ASPECT[b["img"]] < PANEL_ASPECT * 0.75 else "cover"
LOGO = data(ROOT / "assets/pm-logo.png")

HTML = f"""<html><head><style>
*{{margin:0;box-sizing:border-box}}
body{{width:{W}px;height:{H}px;overflow:hidden;color:#fff;font-family:'Inter Display',Inter,sans-serif;position:relative;background:#06202f}}
.bg{{position:absolute;inset:-80px;opacity:0}}
.bg img{{width:100%;height:100%;object-fit:cover;filter:blur(46px) brightness(.42) saturate(1.1)}}
.grad{{position:absolute;inset:0;background:
  linear-gradient(115deg,transparent 52%,#ffffff0d 60%,transparent 68%),
  radial-gradient(80% 40% at 90% 100%,#139a8f88,transparent 70%),
  linear-gradient(180deg,#0a1a3a55 0%,#06202fbb 55%,#0a4f55ee 100%)}}
.plain{{position:absolute;inset:0;opacity:0;background:
  linear-gradient(115deg,transparent 40%,#ffffff10 50%,transparent 60%),
  radial-gradient(90% 50% at 100% 100%,#0f8a80cc,transparent 70%),
  linear-gradient(175deg,#173a85 0%,#0f3f6c 40%,#0a2e45 70%,#0b5d5d 100%)}}
.brand{{position:absolute;left:66px;top:140px;display:flex;align-items:center;gap:20px}}
.brand img{{height:72px}} .brand span{{font:700 34px 'Inter Display';opacity:.9}}
.pill{{position:absolute;left:66px;top:268px;background:#2ee0c4;color:#062320;font:800 33px 'Inter Display';
  padding:12px 22px;border-radius:999px;text-transform:uppercase;white-space:nowrap}}
.panel{{position:absolute;left:{PANEL[0]}px;top:{PANEL[1]}px;width:{PANEL[2]-PANEL[0]}px;height:{PANEL[3]-PANEL[1]}px;
  border:4px solid #2ee0c4;border-radius:40px;overflow:hidden;background:#000;opacity:0;isolation:isolate}}
.panel img{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;transform-origin:50% 40%}}
.panel .fill{{filter:blur(34px) brightness(.5);transform:scale(1.25)}}
.panel .whole{{object-fit:contain}}
.half{{position:absolute;top:{PANEL[1]}px;height:{PANEL[3]-PANEL[1]}px;border:4px solid #2ee0c4;border-radius:34px;overflow:hidden;opacity:0}}
.half img{{width:100%;height:100%;object-fit:cover}}
.badge{{position:absolute;width:150px;height:150px;border-radius:50%;background:#2ee0c4;color:#062320;border:5px solid #06202f;
  font:900 44px/140px 'Inter Display';text-align:center;opacity:0;z-index:5;
  left:{W/2-75}px;top:{(PANEL[1]+PANEL[3])/2-75}px}}
.head{{position:absolute;left:66px;right:66px;top:1150px;font:800 78px/1.08 'Inter Display';letter-spacing:-1.5px;opacity:0}}
.head.hassub{{font-size:68px}}
.head .sub{{font:500 42px/1.32 'Inter Display';letter-spacing:-0.3px;margin-top:30px;color:#e6f2f5}}
.t{{color:#2ee0c4}}
.poll{{position:absolute;left:66px;right:66px;top:1150px;opacity:0;text-align:center}}
.poll .q{{font:800 84px/1.05 'Inter Display';letter-spacing:-2px}}
.poll .opts{{display:flex;gap:30px;margin-top:46px}}
.poll .opt{{flex:1;border:4px solid #2ee0c4;border-radius:999px;padding:28px 10px;font:800 44px 'Inter Display';background:#ffffff18}}
.poll .tell{{font:600 34px 'Inter Display';margin-top:34px;opacity:.9}}
.arrow{{width:0;height:0;margin:18px auto 0;border-left:26px solid transparent;border-right:26px solid transparent;border-top:30px solid #2ee0c4}}
.end{{position:absolute;inset:0;opacity:0;text-align:center}}
.end .logo{{position:absolute;left:0;right:0;top:500px}} .end .logo img{{width:560px}}
.end .ft{{position:absolute;left:0;right:0;top:900px;font:800 56px 'Inter Display'}}
.end .btn{{position:absolute;left:50%;top:1010px;transform:translateX(-50%);background:#2ee0c4;color:#062320;
  font:800 46px 'Inter Display';padding:22px 70px;border-radius:999px;white-space:nowrap}}
.end .handle{{position:absolute;left:0;right:0;top:1170px;font:500 36px 'Inter Display';opacity:.85}}
.tap{{position:absolute;width:72px;height:96px;opacity:0;z-index:9;transform-origin:6px 6px;filter:drop-shadow(0 6px 10px #0009)}}
.tap svg{{width:100%;height:100%;display:block}}
.ring{{position:absolute;width:30px;height:30px;margin:-15px 0 0 -15px;border:5px solid #ffffff;border-radius:50%;opacity:0;z-index:9}}
.cf{{position:absolute;width:16px;height:26px;border-radius:4px;opacity:0;z-index:8}}
</style></head><body>
<div id="bgs"></div><div class="grad"></div><div class="plain" id="plain"></div>
<div class="brand" id="brand"><img src="{LOGO}"><span>PLANET MULTIVERSE</span></div>
<div class="pill" id="pill"></div>
<div id="panels"></div>
<div class="badge" id="badge"></div>
<div class="head" id="head"></div>
<div class="poll" id="poll"><div class="q" id="q"></div><div class="opts" id="opts"></div>
  <div class="tell" id="tell">Tell us in the comments<div class="arrow" id="arrow"></div></div></div>
<div class="end" id="end"><div class="logo"><img src="{LOGO}"></div>
  <div class="ft">{spec.get('follow_text', 'Follow for more Marvel news')}</div>
  <div class="btn" id="btn">Follow</div><div class="handle">@PlntMultiverse</div></div>
<div class="tap" id="tap"><svg viewBox="0 0 24 32"><path d="M2 2 L2 26 L8 20.5 L12.2 30 L16.4 28.2 L12.3 19 L20 19 Z" fill="#fff" stroke="#000" stroke-width="1.8" stroke-linejoin="round"/></svg></div><div class="ring" id="ring"></div><div id="conf"></div>
<script>
const B = {json.dumps(beats)}; const IMG = {json.dumps(IMG)}; const END = {END_START}; const P = {json.dumps(PANEL)};
const ease = x => 1 - Math.pow(1 - Math.min(Math.max(x, 0), 1), 3);
const bgs = document.getElementById('bgs'), panels = document.getElementById('panels');
const BG = [], PN = [];
B.forEach(b => {{
  const main = b.img || b.left;
  const bg = document.createElement('div'); bg.className = 'bg'; bg.innerHTML = `<img src="${{IMG[main]}}">`; bgs.appendChild(bg); BG.push(bg);
  let el;
  if (b.type === 'opener' && b.left && b.right) {{
    el = document.createElement('div'); const gap = 18, w = (P[2] - P[0] - gap) / 2;
    el.innerHTML = `<div class="half" style="left:${{P[0]}}px;width:${{w}}px"><img src="${{IMG[b.left]}}" style="object-position:${{b.left_pos || '50% 25%'}}"></div>`
                 + `<div class="half" style="left:${{P[0] + w + gap}}px;width:${{w}}px"><img src="${{IMG[b.right]}}" style="object-position:${{b.right_pos || '50% 25%'}}"></div>`;
    el.style.position = 'absolute'; el.style.inset = '0'; el.style.opacity = 0;
    el.querySelectorAll('.half').forEach(h => h.style.opacity = 1);
  }} else {{
    el = document.createElement('div'); el.className = 'panel';
    const src = IMG[b.img];
    el.innerHTML = b.fit === 'contain'
      ? `<img class="fill" src="${{src}}"><img class="whole zoom" src="${{src}}">`
      : `<img class="zoom" src="${{src}}" style="object-position:${{b.pos || '50% 30%'}}">`;
  }}
  panels.appendChild(el); PN.push(el);
}});
const conf = document.getElementById('conf'), pieces = [], colors = ['#2ee0c4', '#ffffff', '#ffd54a', '#ff5d8f', '#6aa8ff'];
for (let i = 0; i < 70; i++) {{ const d = document.createElement('div'); d.className = 'cf'; d.style.background = colors[i % 5];
  conf.appendChild(d); pieces.push({{d, a: -Math.PI * Math.random(), v: 500 + Math.random() * 800, r: Math.random() * 720}}); }}
window.render = function (t) {{
  const inEnd = t >= END;
  let cur = 0; B.forEach((b, i) => {{ if (t >= b.start) cur = i; }});
  const b = B[cur], lt = t - b.start;
  // backgrounds + panels crossfade
  B.forEach((bb, i) => {{
    let op = 0;
    if (!inEnd) {{ if (i === cur) op = i === 0 ? ease(t / 0.3) : ease(lt / 0.5); else if (i === cur - 1 && lt < 0.5) op = 1; }}
    BG[i].style.opacity = op; PN[i].style.opacity = op; PN[i].style.zIndex = i === cur ? 2 : 1;
    const into = t - bb.start, z = 1.03 + 0.07 * Math.min(Math.max(into / bb.dur, 0), 1.3);
    PN[i].querySelectorAll('.zoom').forEach(m => m.style.transform = `scale(${{z}})`);
  }});
  const plain = document.getElementById('plain'), endK = ease((t - END) / 0.5);
  plain.style.opacity = inEnd ? endK : (b.type === 'poll' ? 0.55 * ease(lt / 0.5) : 0);
  document.getElementById('brand').style.opacity = inEnd ? 1 - endK : 1;
  const pill = document.getElementById('pill');
  pill.textContent = b.pill; pill.style.opacity = inEnd ? 1 - endK : 1;
  const badge = document.getElementById('badge');
  if (!inEnd && b.type === 'opener' && b.left && b.right) {{
    const k = ease((lt - 0.35) / 0.35); badge.textContent = b.badge || 'VS'; badge.style.fontSize = (badge.textContent.length <= 1 ? 84 : badge.textContent.length <= 2 ? 52 : 40) + 'px';
    badge.style.opacity = k; badge.style.transform = `scale(${{0.3 + 0.7 * k}}) rotate(${{(1 - k) * -120}}deg)`;
  }} else badge.style.opacity = 0;
  // headline / poll
  const head = document.getElementById('head'), poll = document.getElementById('poll');
  if (inEnd) {{ head.style.opacity = 0; poll.style.opacity = 1 - endK; }}
  else if (b.type === 'poll') {{
    head.style.opacity = 0; poll.style.opacity = ease(lt / 0.4);
    document.getElementById('q').innerHTML = b.question;
    const opts = document.getElementById('opts'), cols = b.colors || ['#2ee0c4', '#2ee0c4'];
    if (!opts.children.length) opts.innerHTML = b.options.map((o, i) => `<div class="opt" style="border-color:${{cols[i]}};color:${{cols[i] === '#2ee0c4' ? '#fff' : cols[i]}}">${{o}}</div>`).join('');
    [...opts.children].forEach((o, i) => {{ const k = ease((lt - 0.45 - i * 0.35) / 0.3); o.style.opacity = k; o.style.transform = `scale(${{0.85 + 0.15 * k}})`; }});
    const tk = ease((lt - 1.4) / 0.4); document.getElementById('tell').style.opacity = tk;
    document.getElementById('arrow').style.transform = `translateY(${{Math.abs(Math.sin(lt * 4)) * 14}}px)`;
  }} else {{
    poll.style.opacity = 0;
    let hs = b.start, h = b.headline, sb = b.sub;
    if (b.keep_text) {{ let j = cur; while (j > 0 && B[j].keep_text) j--; hs = B[j].start; h = B[j].headline; sb = B[j].sub; }}
    head.innerHTML = h + (sb ? `<div class="sub">${{sb}}</div>` : ''); head.classList.toggle('hassub', !!sb);
    const k = ease((t - hs) / 0.45);
    head.style.opacity = k; head.style.transform = `translateY(${{(1 - k) * 26}}px)`;
    const se = head.querySelector('.sub'); if (se) {{ const sk = ease((t - hs - 0.6) / 0.45); se.style.opacity = sk; se.style.transform = `translateY(${{(1 - sk) * 18}}px)`; }}
  }}
  // end card: Follow -> pointer click -> Following + confetti
  const end = document.getElementById('end'), btn = document.getElementById('btn'), tap = document.getElementById('tap');
  end.style.opacity = inEnd ? endK : 0;
  const et = t - END, tapAt = 1.3;
  if (inEnd) {{
    const tapped = et > tapAt;
    btn.textContent = tapped ? 'Following' : 'Follow';
    btn.style.background = tapped ? '#0b1e2c' : '#2ee0c4'; btn.style.color = tapped ? '#fff' : '#062320';
    btn.style.transform = `translateX(-50%) scale(${{et > tapAt - 0.05 && et < tapAt + 0.12 ? 0.92 : 1}})`;
    const tk = et > 0.7 && et < tapAt + 0.5 ? Math.min(1, (et - 0.7) / 0.2) * (et > tapAt + 0.3 ? 1 - (et - tapAt - 0.3) / 0.2 : 1) : 0;
    tap.style.opacity = tk; const tx = {W/2 + 50} + (1 - ease((et - 0.7) / 0.5)) * 160, ty = 1066 + (1 - ease((et - 0.7) / 0.5)) * 200;
    tap.style.left = (tx - 6) + 'px'; tap.style.top = (ty - 6) + 'px'; tap.style.transform = `scale(${{et > tapAt - 0.05 && et < tapAt + 0.12 ? 0.85 : 1}})`;
    const ct = et - tapAt, ring = document.getElementById('ring'), rk = ct > 0 && ct < 0.4 ? ct / 0.4 : -1;
    ring.style.left = tx + 'px'; ring.style.top = ty + 'px'; ring.style.opacity = rk < 0 ? 0 : 0.9 * (1 - rk);
    ring.style.transform = `scale(${{1 + Math.max(rk, 0) * 2.2}})`;
    pieces.forEach(p => {{ if (ct < 0 || ct > 2.0) {{ p.d.style.opacity = 0; return; }}
      const x = {W/2} + Math.cos(p.a) * p.v * ct, y = 1050 + Math.sin(p.a) * p.v * ct + 900 * ct * ct;
      p.d.style.opacity = 1 - ct / 2.0; p.d.style.left = x + 'px'; p.d.style.top = y + 'px'; p.d.style.transform = `rotate(${{p.r * ct}}deg)`; }});
  }} else {{ tap.style.opacity = 0; document.getElementById('ring').style.opacity = 0; pieces.forEach(p => p.d.style.opacity = 0); }}
}};
</script></body></html>"""


def render_frames(tmp):
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(viewport={"width": W, "height": H})
        pg.set_content(HTML)
        pg.wait_for_timeout(600)
        n = int(math.ceil(TOTAL * FPS))
        for i in range(n):
            pg.evaluate(f"render({i / FPS})")
            pg.screenshot(path=str(tmp / f"f{i:05d}.png"))
        poll = next((b for b in beats if b["type"] == "poll"), beats[-1])
        shots = [("preview-1", 1.8), ("preview-2", beats[min(1, len(beats) - 1)]["start"] + 1.5),
                 ("preview-3", poll["start"] + poll["dur"] - 0.3), ("preview-4", END_START + 2.2)]
        for name, t in shots:
            pg.evaluate(f"render({t})")
            pg.screenshot(path=str(folder / f"{name}.png"))
        br.close()
    return n


SR = 44100


def env(n, a=0.01, r=0.3):
    e = np.ones(n)
    ai, ri = min(int(a * SR), n), min(int(r * SR), n)
    e[:ai] = np.linspace(0, 1, ai)
    if ri:
        e[-ri:] *= np.linspace(1, 0, ri)
    return e


def make_audio(path):
    n = int((TOTAL + 0.3) * SR)
    out = np.zeros(n)
    def thump(at, gain=0.22):  # soft text-change pop: rounded low "bloop" (~70-110 Hz), ~120 ms
        s = int(at * SR); m = min(int(0.14 * SR), n - s)
        if m <= 0:
            return
        tt = np.arange(m) / SR
        out[s:s + m] += gain * np.sin(2 * np.pi * (110 - 40 * tt / 0.14) * tt) * np.sin(np.pi * np.minimum(tt / 0.012, 1) / 2) * np.exp(-tt * 22)

    def bleep(at, f=600, gain=0.12):  # light button pop
        s = int(at * SR); m = min(int(0.09 * SR), n - s)
        if m <= 0:
            return
        tt = np.arange(m) / SR
        out[s:s + m] += gain * np.sin(2 * np.pi * f * tt) * np.minimum(tt / 0.004, 1) * np.exp(-tt * 45)

    for b in beats:
        if b["type"] == "poll":
            thump(b["start"])
            for i in range(len(b.get("options", []))):
                bleep(b["start"] + 0.45 + i * 0.35, 600 + 60 * i)
        elif not b.get("keep_text"):
            thump(b["start"] + 0.02)
            if b.get("sub"):
                thump(b["start"] + 0.62, 0.12)
        if b["type"] == "opener":
            bleep(b["start"] + 0.4, 700, 0.1)
    thump(END_START)
    bleep(END_START + 1.3, 950, 0.16)
    if VO:
        out *= 0.6  # softer pops under a voice
    out = np.clip(out, -1, 1) * env(n, 0.05, 0.8)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((out * 32767 * 0.9).astype(np.int16).tobytes())


with tempfile.TemporaryDirectory() as td:
    tmp = pathlib.Path(td)
    audio_only = os.environ.get("AUDIO_ONLY") and (folder / "short.mp4").exists()
    if audio_only:  # keep the rendered picture, just remake the sound
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(folder / "short.mp4"), "-map", "0:v", "-c", "copy",
                        str(tmp / "v.mp4")], check=True)
        n = int(math.ceil(TOTAL * FPS)); vin = ["-i", str(tmp / "v.mp4")]
    else:
        n = render_frames(tmp); vin = ["-framerate", str(FPS), "-i", str(tmp / "f%05d.png")]
    fx = tmp / "fx.wav"; make_audio(fx)
    if spec.get("music"):
        bed = ROOT / spec["music"]
    else:
        sys.path.insert(0, str(ROOT / "assets/music")); import pm_news_bed
        bed = tmp / "bed.wav"; pm_news_bed.make(TOTAL, bed)
    vol = spec.get("music_volume", 0.2 if VO else 0.4)  # ~-25 dB under the pops, matching the Deadpool & Wolverine swap Short
    fc = (f"[2:a]volume={vol},atrim=0:{TOTAL}[m];[1:a]aformat=channel_layouts=stereo,aresample=48000[f];")
    ain = ["-i", str(fx), "-i", str(bed)]
    if VO:
        ain += ["-i", str(VO)]
        d = int(VO_START * 1000)
        fc += (f"[3:a]aformat=channel_layouts=stereo,aresample=48000,volume={spec.get('vo_volume', 1.0)},adelay={d}|{d}[v];"
               f"[f][m][v]amix=inputs=3:duration=longest:normalize=0,alimiter=limit=0.95[a]")
    else:
        fc += "[f][m]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.95[a]"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", *vin, *ain, "-filter_complex", fc, "-map", "0:v", "-map", "[a]"]
    cmd += (["-c:v", "copy"] if audio_only else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS)])
    cmd += ["-c:a", "aac", "-b:a", "192k", "-t", f"{TOTAL:.2f}", "-movflags", "+faststart", str(tmp / "out.mp4")]
    subprocess.run(cmd, check=True)
    (tmp / "out.mp4").replace(folder / "short.mp4")
print(f"built {folder / 'short.mp4'} ({TOTAL:.1f}s, {n} frames)")
