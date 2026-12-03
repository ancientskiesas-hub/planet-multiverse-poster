"""Build a Planet Multiverse "Video no voiceover" Short (1080x1920, ~15-20 s) from a story folder.

Usage:  python3 make_short.py shorts/pending/<slug>
Reads <slug>/short.json + images in that folder (or ../../posts/*/<slug> images via "img_dir").
Writes <slug>/short.mp4 and <slug>/preview-*.png (stills for checking).

short.json:
{
  "pill": "MCU NEWS",                       # or "LEAK" / "RUMOR"
  "beats": [
    {"type": "opener", "left": "a.jpg", "right": "b.jpg", "badge": "VS", "headline": "Mobius vs <t>Doom?</t>", "dur": 3.0},   # badge: "VS", "×", "NEW"...
    {"type": "text", "img": "a.jpg", "pos": "50% 30%", "headline": "Owen Wilson <t>confirmed</t> it", "dur": 3.2},
    {"type": "text", "img": "b.jpg", "headline": "...", "dur": 3.2, "keep_text": true},   # keep_text = same line stays, image crossfades
    {"type": "poll", "question": "Hype or <t>pass?</t>", "options": ["🔥 Hype", "😴 Pass"], "img": "c.jpg", "dur": 4.0}
  ],
  "follow_text": "Follow for more Marvel news",
  "music": "assets/music/bed.mp3"           # optional; otherwise a soft generated bed is used
}
Style: PM logo header, teal pill, rounded teal-bordered photo panel with slow zoom, big headline
with teal keywords, whoosh on every text change, pop on buttons, Follow card at 5 s with confetti
(never over the headline), two-button poll with bouncing arrow.
"""
import base64, json, math, mimetypes, pathlib, random, re, subprocess, sys, tempfile, wave

import numpy as np
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).parent
folder = pathlib.Path(sys.argv[1])
spec = json.loads((folder / "short.json").read_text())
img_dir = folder / spec["img_dir"] if spec.get("img_dir") else folder
FPS = 30
W, H = 1080, 1920


def data(p):
    p = pathlib.Path(p)
    mime = mimetypes.guess_type(p.name)[0] or "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()


fmt = lambda s: re.sub(r"<t>(.*?)</t>", r'<span class="t">\1</span>', s or "")
beats = spec["beats"]
t0 = 0.0
for b in beats:
    b["start"] = t0
    t0 += float(b.get("dur", 3.2))
TOTAL = t0
images = sorted({b[k] for b in beats for k in ("img", "left", "right") if b.get(k)})
IMG = {name: data(img_dir / name) for name in images}
LOGO = data(ROOT / "assets/pm-logo.png")

page_beats = [{k: (fmt(v) if k in ("headline", "question") else v) for k, v in b.items()} for b in beats]

HTML = f"""<html><head><style>
*{{margin:0;box-sizing:border-box}}
body{{width:{W}px;height:{H}px;overflow:hidden;color:#fff;font-family:'Inter Display',Inter,sans-serif;position:relative;
 background:linear-gradient(115deg,transparent 30%,#ffffff10 38%,transparent 46%),linear-gradient(115deg,transparent 58%,#ffffff0c 64%,transparent 72%),
 radial-gradient(90% 60% at 100% 5%,#14757799,transparent 70%),radial-gradient(80% 50% at 0% 0%,#1b3f8acc,transparent 70%),
 radial-gradient(80% 50% at 100% 100%,#0f7a74cc,transparent 70%),linear-gradient(165deg,#16357a 0%,#0f4f6c 45%,#0c6468 100%)}}
.brand{{position:absolute;left:0;right:0;top:120px;display:flex;justify-content:center;align-items:center;gap:20px}}
.brand img{{height:78px}} .brand span{{font:700 36px 'Inter Display';opacity:.88}}
.pill{{position:absolute;left:50%;top:250px;transform:translateX(-50%);background:#2ee0c4;color:#062320;font:800 34px 'Inter Display';
 padding:14px 30px;border-radius:999px;text-transform:uppercase;white-space:nowrap}}
.panel{{position:absolute;z-index:1;isolation:isolate;left:70px;right:70px;top:350px;height:820px;border:4px solid #2ee0c4;border-radius:44px;overflow:hidden;background:#000}}
.layer{{position:absolute;inset:0;opacity:0}}
.layer img{{width:100%;height:100%;object-fit:cover;transform-origin:50% 40%}}
.split{{position:absolute;inset:0;display:flex;gap:6px;opacity:0}}
.split div{{flex:1;overflow:hidden}} .split img{{width:100%;height:100%;object-fit:cover}}
.vs{{position:absolute;z-index:5;left:50%;top:50%;width:150px;height:150px;margin:-75px 0 0 -75px;border-radius:50%;background:#2ee0c4;color:#062320;
 font:900 64px/150px 'Inter Display';text-align:center;box-shadow:0 10px 40px #0008;opacity:0}}
.head{{position:absolute;left:70px;right:70px;top:1230px;text-align:center;font:800 92px/1.05 'Inter Display';letter-spacing:-2px;opacity:0}}
.t{{color:#2ee0c4}}
.poll{{position:absolute;left:70px;right:70px;top:1230px;opacity:0;text-align:center}}
.poll .q{{font:800 84px/1.05 'Inter Display';letter-spacing:-2px}}
.poll .opts{{display:flex;gap:30px;margin-top:50px}}
.poll .opt{{flex:1;background:#ffffff18;border:4px solid #2ee0c4;border-radius:999px;padding:30px 0;font:800 46px 'Inter Display'}}
.arrow{{position:absolute;left:50%;top:1720px;margin-left:-30px;font:900 60px sans-serif;color:#2ee0c4;opacity:0}}
.follow{{position:absolute;left:50%;top:1640px;transform:translateX(-50%);display:flex;align-items:center;gap:22px;background:#06202fee;
 border:3px solid #2ee0c4;border-radius:999px;padding:16px 20px 16px 30px;opacity:0;white-space:nowrap}}
.follow span{{font:700 34px 'Inter Display'}}
.follow b{{background:#2ee0c4;color:#062320;font:800 32px 'Inter Display';padding:14px 30px;border-radius:999px}}
.cf{{position:absolute;width:16px;height:26px;border-radius:4px;opacity:0}}
</style></head><body>
<div class="brand"><img src="{LOGO}"><span>PLANET MULTIVERSE</span></div>
<div class="pill">{spec.get('pill', 'MARVEL NEWS')}</div>
<div class="panel" id="panel"></div>
<div class="vs" id="vs">VS</div>
<div class="head" id="head"></div>
<div class="poll" id="poll"><div class="q" id="q"></div><div class="opts" id="opts"></div></div>
<div class="arrow" id="arrow">▲</div>
<div class="follow" id="follow"><span>{spec.get('follow_text', 'Follow for more Marvel news')}</span><b id="fb">Follow</b></div>
<div id="conf"></div>
<script>
const B = {json.dumps(page_beats)}; const IMG = {json.dumps(IMG)}; const TOTAL = {TOTAL};
const panel = document.getElementById('panel'); const layers = [];
B.forEach((b, i) => {{
  let el;
  if (b.type === 'opener' && b.left && b.right) {{
    el = document.createElement('div'); el.className = 'split';
    el.innerHTML = `<div><img src="${{IMG[b.left]}}" style="object-position:${{b.left_pos||'50% 30%'}}"></div><div><img src="${{IMG[b.right]}}" style="object-position:${{b.right_pos||'50% 30%'}}"></div>`;
  }} else {{
    el = document.createElement('div'); el.className = 'layer';
    const src = IMG[b.img || b.left];
    el.innerHTML = b.fit === 'contain'
      ? `<img src="${{src}}" style="filter:blur(30px) brightness(.55);transform:scale(1.2)"><img src="${{src}}" style="position:absolute;inset:0;object-fit:contain">`
      : `<img src="${{src}}" style="object-position:${{b.pos||'50% 30%'}}">`;
  }}
  panel.appendChild(el); layers.push(el);
}});
const conf = document.getElementById('conf'); const pieces = [];
const colors = ['#2ee0c4','#ffffff','#ffd54a','#ff5d8f','#6aa8ff'];
for (let i = 0; i < 60; i++) {{ const d = document.createElement('div'); d.className = 'cf';
  d.style.background = colors[i % colors.length]; conf.appendChild(d);
  pieces.push({{d, a: Math.random()*Math.PI*2, v: 500+Math.random()*700, r: Math.random()*720}}); }}
const ease = x => 1 - Math.pow(1 - Math.min(Math.max(x,0),1), 3);
let lastHead = null;
window.render = function(t) {{
  let cur = 0; B.forEach((b, i) => {{ if (t >= b.start) cur = i; }});
  const b = B[cur], lt = t - b.start, dur = b.dur || 3.2;
  layers.forEach((el, i) => {{
    const bb = B[i], into = t - bb.start;
    let op = 0;
    if (i === cur) op = (i === 0) ? 1 : ease(into / 0.45);
    else if (i === cur - 1 && lt < 0.45) op = 1;
    el.style.opacity = op;
    const img = el.querySelectorAll('img');
    const z = 1.04 + 0.08 * Math.min(Math.max(into / (bb.dur||3.2), 0), 1.4);
    img.forEach(m => {{ if (!m.style.filter) m.style.transform = `scale(${{z}})`; }});
    el.style.zIndex = i === cur ? 2 : 1;
  }});
  const vs = document.getElementById('vs');
  if (b.type === 'opener' && b.left && b.right) {{ vs.textContent = b.badge || 'VS'; const k = ease((lt - 0.3) / 0.35);
    vs.style.opacity = k; vs.style.transform = `scale(${{0.4 + 0.6*k}}) rotate(${{(1-k)*-90}}deg)`; }} else vs.style.opacity = 0;
  const head = document.getElementById('head'), poll = document.getElementById('poll');
  if (b.type === 'poll') {{
    head.style.opacity = 0; poll.style.opacity = ease(lt / 0.4);
    document.getElementById('q').innerHTML = b.question;
    const opts = document.getElementById('opts');
    if (!opts.children.length) opts.innerHTML = b.options.map(o => `<div class="opt">${{o}}</div>`).join('');
    [...opts.children].forEach((o, i) => {{ const k = ease((lt - 0.35 - i*0.15) / 0.3);
      o.style.transform = `scale(${{0.6 + 0.4*k}})`; o.style.opacity = k; }});
    const ar = document.getElementById('arrow'); ar.style.opacity = lt > 0.9 ? 1 : 0;
    ar.style.transform = `translateY(${{Math.abs(Math.sin(lt*5))*-22}}px)`;
  }} else {{
    poll.style.opacity = 0; document.getElementById('arrow').style.opacity = 0;
    let headStart = b.start, h = b.headline;
    if (b.keep_text) {{ let j = cur; while (j > 0 && B[j].keep_text) j--; headStart = B[j].start; h = B[j].headline; }}
    const hl = t - headStart;
    head.innerHTML = h;
    const k = ease(hl / 0.35);
    head.style.opacity = k; head.style.transform = `translateY(${{(1-k)*60}}px) scale(${{0.94 + 0.06*k}})`;
  }}
  // Follow card: appears at 5 s, tapped at ~6.2 s with confetti, gone by ~8 s (sits below the headline)
  const f = document.getElementById('follow'), fb = document.getElementById('fb');
  const ft = t - 5.0;
  if (ft >= 0 && ft < 3.2 && b.type !== 'poll') {{
    const k = ease(ft / 0.35), out = ft > 2.8 ? 1 - (ft - 2.8)/0.4 : 1;
    f.style.opacity = Math.min(k, out); f.style.transform = `translateX(-50%) translateY(${{(1-k)*40}}px)`;
    const tapped = ft > 1.2; fb.textContent = tapped ? 'Following ✓' : 'Follow';
    fb.style.transform = (ft > 1.2 && ft < 1.35) ? 'scale(.88)' : 'scale(1)';
    const ct = ft - 1.2;
    pieces.forEach(p => {{ if (ct < 0 || ct > 1.6) {{ p.d.style.opacity = 0; return; }}
      const x = {W/2} + 150 + Math.cos(p.a) * p.v * ct, y = 1680 + Math.sin(p.a) * p.v * ct * 0.6 + 900 * ct * ct;
      p.d.style.opacity = 1 - ct/1.6; p.d.style.left = x + 'px'; p.d.style.top = y + 'px';
      p.d.style.transform = `rotate(${{p.r * ct}}deg)`; }});
  }} else {{ f.style.opacity = 0; pieces.forEach(p => p.d.style.opacity = 0); }}
}};
</script></body></html>"""


def render_frames(tmp):
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": W, "height": H})
        pg.set_content(HTML)
        pg.wait_for_timeout(500)
        n = int(math.ceil(TOTAL * FPS))
        for i in range(n):
            pg.evaluate(f"render({i / FPS})")
            pg.screenshot(path=str(tmp / f"f{i:05d}.png"))
        for name, t in (("preview-1", 1.5), ("preview-2", 6.5), ("preview-3", TOTAL - 1.0)):
            pg.evaluate(f"render({t})")
            pg.screenshot(path=str(folder / f"{name}.png"))
        b.close()
    return n


SR = 44100


def env(n, a=0.01, r=0.3):
    e = np.ones(n)
    ai, ri = int(a * SR), int(r * SR)
    e[:ai] = np.linspace(0, 1, ai)
    if ri: e[-ri:] *= np.linspace(1, 0, ri)
    return e


def make_audio(path):
    n = int((TOTAL + 0.5) * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    music = spec.get("music")
    if not music:  # soft, calm news bed: pad chords + light pulse
        chords = [[220.0, 277.18, 329.63], [196.0, 246.94, 293.66], [174.61, 220.0, 261.63], [196.0, 246.94, 329.63]]
        bar = 2.0
        for ci in range(int(TOTAL / bar) + 2):
            s = int(ci * bar * SR)
            if s >= n: break
            m = min(n - s, int(bar * SR))
            tt = np.arange(m) / SR
            pad = sum(np.sin(2*np.pi*f*tt) + 0.3*np.sin(2*np.pi*2*f*tt) for f in chords[ci % 4])
            out[s:s+m] += 0.05 * pad * env(m, 0.4, 0.6)
        for k in range(int(TOTAL * 2) + 1):  # gentle kick on each beat (120 bpm)
            s = int(k * 0.5 * SR); m = min(int(0.18 * SR), n - s)
            if m <= 0: break
            tt = np.arange(m) / SR
            out[s:s+m] += 0.16 * np.sin(2*np.pi*(55 + 70*np.exp(-tt*30))*tt) * np.exp(-tt*18)
    rng = np.random.default_rng(7)

    def whoosh(at):
        s = int(at * SR); m = min(int(0.45 * SR), n - s)
        if m <= 0: return
        noise = rng.standard_normal(m)
        k = np.ones(40) / 40
        sm = np.convolve(noise, k, mode="same")
        shape = np.sin(np.linspace(0, np.pi, m)) ** 2
        out[s:s+m] += 0.35 * sm * shape

    def pop(at):
        s = int(at * SR); m = min(int(0.12 * SR), n - s)
        if m <= 0: return
        tt = np.arange(m) / SR
        out[s:s+m] += 0.3 * np.sin(2*np.pi*(900 - 3000*tt)*tt) * np.exp(-tt*40)

    prev = None
    for b in beats:
        if b["type"] == "poll":
            whoosh(b["start"]); pop(b["start"] + 0.4); pop(b["start"] + 0.55)
        elif not b.get("keep_text"):
            whoosh(b["start"])
    pop(5.0); pop(6.2)  # follow card in, tap
    out = np.clip(out, -1, 1)
    out *= env(n, 0.05, 0.8)
    pcm = (out * 32767 * 0.8).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return music


with tempfile.TemporaryDirectory() as td:
    tmp = pathlib.Path(td)
    n = render_frames(tmp)
    wav = tmp / "fx.wav"
    music = make_audio(wav)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(tmp / "f%05d.png"), "-i", str(wav)]
    if music:  # real track: bed at ~-14 dB under the whooshes, matching his calm news mix
        cmd += ["-i", str(ROOT / music), "-filter_complex",
                f"[2:a]volume=0.35,atrim=0:{TOTAL},afade=t=out:st={TOTAL-0.8}:d=0.8[m];[1:a][m]amix=inputs=2:normalize=0[a]",
                "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(folder / "short.mp4")]
    subprocess.run(cmd, check=True)
print(f"built {folder / 'short.mp4'} ({TOTAL:.1f}s, {n} frames)")
