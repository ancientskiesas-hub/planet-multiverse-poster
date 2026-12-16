"""Planet Multiverse long-form video builder ("This Week at Marvel"), 1920x1080, 30 fps.

The long-form cousin of the X card: same house style (full photo, dark fade, big Anton all-caps headline with
teal keywords, PM logo badge top-right, topic pill top-left), reworked for a 4 to 8 minute video narrated in
Matthew's cloned voice. Images only, no movie clips (see LONGFORM.md). Pure Python (Pillow + numpy) piping
frames to ffmpeg, so it runs anywhere without a browser.

Usage:
  python make_longform.py <folder> [--stills] [--out episode.mp4]

<folder> holds:
  episode.json   {"show", "dates", "tail", "beats": [...]} (see LONGFORM.md for the beat types)
  images/        the pictures the beats name
  script.txt     one paragraph per line (the narration)
  vo.wav + lines.json   the cloned narration and each line's start/end (from the This Week at Marvel action)

--stills renders one still per beat into <folder>/previews/ (and a contact sheet), timing the beats from the
script's word count when there is no lines.json yet. Without --stills it renders the full video.
"""
import argparse, json, math, pathlib, re, subprocess, sys, tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent
W, H, FPS = 1920, 1080, 30
TEAL, RED, NAVY = (46, 224, 196), (255, 59, 92), (5, 7, 13)
F = 1.08            # background is made 8 % bigger than the frame, for the slow zoom
MAX_UP = 1.35       # same image quality gate as the Shorts: never blow a picture up more than 1.35x
LEAD = 0.6          # seconds of picture before the voice starts
XFADE = 0.45        # crossfade between beats
TEXT_IN = 0.4       # text fade/slide in

FONT_DIR = pathlib.Path("/usr/share/fonts/opentype/inter")
_fonts = {}


def font(name, size):
    key = (name, size)
    if key not in _fonts:
        path = {"anton": ROOT / "assets/fonts/Anton-Regular.ttf",
                "xb": FONT_DIR / "InterDisplay-ExtraBold.otf",
                "b": FONT_DIR / "InterDisplay-Bold.otf",
                "sb": FONT_DIR / "Inter-SemiBold.otf"}[name]
        _fonts[key] = ImageFont.truetype(str(path), size)
    return _fonts[key]


# ---------- text helpers ----------

def tokens(s, upper=True):
    """'Doomsday's <t>world premiere</t>' -> words, each a list of (text, teal) runs (punctuation stays glued)"""
    words, teal, glue = [], False, False
    for part in re.split(r"(</?t>)", s):
        if part in ("<t>", "</t>"):
            teal = part == "<t>"; continue
        if upper: part = part.upper()
        for k, piece in enumerate(re.split(r"(\s+)", part)):
            if not piece: continue
            if piece.isspace():
                glue = False; continue
            if words and glue:
                words[-1].append((piece, teal))
            else:
                words.append([(piece, teal)])
            glue = True
        glue = bool(part) and not part[-1].isspace()
    return words


def wlen(word, f):
    return sum(f.getlength(t) for t, _ in word)


def wrap(toks, f, maxw):
    lines, cur = [], []
    space = f.getlength(" ")
    for tok in toks:
        trial = cur + [tok]
        wdt = sum(wlen(w, f) for w in trial) + space * (len(trial) - 1)
        if cur and wdt > maxw:
            lines.append(cur); cur = [tok]
        else:
            cur = trial
    if cur: lines.append(cur)
    return lines


def line_w(line, f):
    return sum(wlen(w, f) for w in line) + f.getlength(" ") * (len(line) - 1)


def fit_rich(s, fname, size, maxw, max_lines, min_size=40, upper=True):
    toks = tokens(s, upper)
    while size > min_size:
        f = font(fname, size)
        lines = wrap(toks, f, maxw)
        if len(lines) <= max_lines and all(line_w(l, f) <= maxw for l in lines):
            return f, lines
        size -= 4
    f = font(fname, size)
    return f, wrap(toks, f, maxw)


def draw_rich(layer, lines, f, x, y, align="center", lh=1.02, color=(255, 255, 255), shadow=True):
    """Draw wrapped rich lines with their top at y. x is the center (align=center) or left edge. Returns bottom y."""
    asc, desc = f.getmetrics()
    step = round(f.size * lh)
    if shadow:
        sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
    d = ImageDraw.Draw(layer)
    space = f.getlength(" ")
    yy = y
    for line in lines:
        lw = line_w(line, f)
        xx = x - lw / 2 if align == "center" else x
        for word in line:
            for w, teal in word:
                if shadow:
                    sd.text((xx, yy + 5), w, font=f, fill=(0, 0, 0, 190))
                xx += f.getlength(w)
            xx += space
        yy += step
    if shadow:
        sh = sh.filter(ImageFilter.GaussianBlur(max(6, f.size // 7)))
        layer.alpha_composite(sh)
    yy = y
    for line in lines:
        lw = line_w(line, f)
        xx = x - lw / 2 if align == "center" else x
        for word in line:
            for w, teal in word:
                d.text((xx, yy), w, font=f, fill=TEAL + (255,) if teal else color + (255,))
                xx += f.getlength(w)
            xx += space
        yy += step
    return y + step * (len(lines) - 1) + asc + desc


def plain_wrap(text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if cur and f.getlength(t) > maxw:
            lines.append(cur); cur = w
        else:
            cur = t
    if cur: lines.append(cur)
    return lines


def pill(layer, x, y, text, f, bg, fg, pad=(22, 11), outline=None, right=False):
    d = ImageDraw.Draw(layer)
    tw = f.getlength(text)
    asc, desc = f.getmetrics()
    w, h = tw + pad[0] * 2, asc + desc + pad[1] * 2 - 6
    if right: x = x - w
    d.rounded_rectangle((x, y, x + w, y + h), radius=h / 2, fill=bg, outline=outline, width=2 if outline else 0)
    d.text((x + pad[0], y + pad[1] - 3), text, font=f, fill=fg)
    return x + w, y + h


def panel(layer, box, alpha=200, radius=26):
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle(box, radius=radius, fill=NAVY + (alpha,))


# ---------- backgrounds ----------

def load_img(folder, name):
    im = Image.open(folder / "images" / name)
    return im.convert("RGB")


def focal(pos):
    try:
        a, b = [float(v.strip("%")) / 100 for v in (pos or "50% 50%").split()]
        return a, b
    except Exception:
        return .5, .5


def cover(im, w, h, pos="50% 50%"):
    iw, ih = im.size
    s = max(w / iw, h / ih)
    im = im.resize((max(w, round(iw * s)), max(h, round(ih * s))), Image.LANCZOS)
    fx, fy = focal(pos)
    x = round((im.width - w) * fx); y = round((im.height - h) * fy)
    return im.crop((x, y, x + w, y + h))


def make_bg(folder, beat, blur=False):
    bw, bh = round(W * F), round(H * F)
    im = load_img(folder, beat["img"])
    if blur:
        bg = cover(im, bw // 4, bh // 4, beat.get("pos")).filter(ImageFilter.GaussianBlur(10)).resize((bw, bh), Image.BILINEAR)
        return Image.blend(bg, Image.new("RGB", (bw, bh), NAVY), .45)
    iw, ih = im.size
    need = max(bw / iw, bh / ih)
    if beat.get("fit") == "contain" or need > MAX_UP * F:
        # whole picture on a blurred, darkened copy of itself (no blown-up pixels)
        bg = cover(im, bw // 4, bh // 4).filter(ImageFilter.GaussianBlur(12)).resize((bw, bh), Image.BILINEAR)
        bg = Image.blend(bg, Image.new("RGB", (bw, bh), NAVY), .5)
        s = min(bw * .9 / iw, bh * .86 / ih, MAX_UP)
        fg = im.resize((round(iw * s), round(ih * s)), Image.LANCZOS)
        mask = Image.new("L", fg.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, fg.width - 1, fg.height - 1), radius=22, fill=255)
        top = round(bh * .06) if beat["type"] in ("story", "hook") else (bh - fg.height) // 2
        x = (bw - fg.width) // 2 if beat["type"] != "detail" else bw - fg.width - round(bw * .05)
        sh = Image.new("L", (bw, bh), 0)
        ImageDraw.Draw(sh).rounded_rectangle((x, top + 14, x + fg.width, top + fg.height + 14), radius=22, fill=170)
        bg.paste(Image.new("RGB", (bw, bh), (0, 0, 0)), (0, 0), sh.filter(ImageFilter.GaussianBlur(20)))
        bg.paste(fg, (x, top), mask)
        return bg
    return cover(im, bw, bh, beat.get("pos"))


def gradient(stops, horizontal=False):
    """stops: [(pos 0..1, alpha 0..255), ...] -> RGBA navy layer"""
    n = W if horizontal else H
    xs = np.linspace(0, 1, n)
    a = np.interp(xs, [p for p, _ in stops], [v for _, v in stops]).astype(np.uint8)
    arr = np.zeros((H, W, 4), np.uint8)
    arr[..., :3] = NAVY
    arr[..., 3] = a[None, :] if horizontal else a[:, None]
    return Image.fromarray(arr, "RGBA")


SHADE_CARD = gradient([(0, 110), (.16, 0), (.4, 0), (.62, 170), (.8, 235), (1, 255)])
SHADE_TOP = gradient([(0, 120), (.18, 0), (.7, 0), (.86, 150), (1, 220)])
SHADE_LEFT = gradient([(0, 235), (.38, 200), (.62, 40), (.8, 0), (1, 0)], horizontal=True)
SHADE_FLAT = Image.new("RGBA", (W, H), NAVY + (120,))


# ---------- layers per beat ----------

def logo_badge(layer):
    logo = Image.open(ROOT / "assets/pm-logo.png").convert("RGBA")
    lh = 52
    logo = logo.resize((round(logo.width * lh / logo.height), lh), Image.LANCZOS)
    f = font("xb", 25)
    tw = f.getlength("PLANET MULTIVERSE")
    w = 14 + logo.width + 12 + tw + 22
    h = lh + 22
    x, y = W - 40 - w, 40
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle((x, y, x + w, y + h), radius=h / 2, fill=NAVY + (150,), outline=TEAL + (175,), width=2)
    layer.alpha_composite(logo, (round(x + 14), y + 11))
    d.text((x + 14 + logo.width + 12, y + (h - 25) / 2 - 4), "PLANET MULTIVERSE", font=f, fill=(255, 255, 255))


def topic_pill(layer, text, tag=None):
    f = font("xb", 29)
    red = text.upper() in ("LEAK", "RUMOR")
    x2, _ = pill(layer, 40, 48, text.upper(), f, RED if red else TEAL, (255, 255, 255) if red else (6, 35, 32))
    if tag:
        pill(layer, x2 + 12, 48, tag, f, NAVY + (150,), (255, 255, 255), outline=(255, 255, 255, 150))


def detail_header(layer, beat):
    f, lines = fit_rich(beat["header"], "anton", 78, 1080, 1, 50)
    draw_rich(layer, lines, f, 64, 46, align="left")
    if beat.get("source"):
        ImageDraw.Draw(layer).text((66, 46 + f.size + 22), "SOURCE: " + beat["source"].upper(),
                                   font=font("sb", 24), fill=(255, 255, 255, 190))


def text_layer(beat, ctx):
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    t = beat["type"]
    if t in ("story", "hook"):
        n = beat.get("n")
        tag = f"STORY {n:02d}" if n else None
        topic_pill(L, beat["pill"], None if t == "hook" else tag)
        size = 124 if t == "hook" else 112
        f, lines = fit_rich(beat["headline"], "anton", size, 1640, 2, 60)
        step = round(f.size * 1.02)
        a, de = f.getmetrics()
        top = 872 - (step * (len(lines) - 1) + a + de)
        draw_rich(L, lines, f, W / 2, top)
    elif t == "title":
        logo = Image.open(ROOT / "assets/pm-logo.png").convert("RGBA")
        logo = logo.resize((round(logo.width * 150 / logo.height), 150), Image.LANCZOS)
        L.alpha_composite(logo, ((W - logo.width) // 2, 190))
        f, lines = fit_rich(ctx["show"], "anton", 176, 1700, 1, 80)
        draw_rich(L, lines, f, W / 2, 380)
        fs = font("xb", 34)
        dt = ctx["dates"].upper()
        pill(L, (W - fs.getlength(dt) - 44) / 2, 640, dt, fs, TEAL, (6, 35, 32))
        sub = "PLANET MULTIVERSE"
        fx = font("xb", 34)
        d.text(((W - fx.getlength(sub) - 9 * len(sub)) / 2, 700), "", font=fx)
        x = (W - (fx.getlength(sub) + 8 * (len(sub) - 1))) / 2
        for ch in sub:
            d.text((x, 730), ch, font=fx, fill=(255, 255, 255, 230)); x += fx.getlength(ch) + 8
    elif t == "rundown":
        pass  # drawn per item, see rundown_items
    elif t == "detail":
        detail_header(L, beat)
        content(L, beat)
    elif t == "outro":
        f, lines = fit_rich(beat["question"], "anton", 128, 1500, 2, 70)
        step = round(f.size * 1.02)
        a, de = f.getmetrics()
        bottom = draw_rich(L, lines, f, W / 2, 300)
        fs = font("xb", 36)
        a1, a2 = "TELL ME IN THE COMMENTS", "SUBSCRIBE"
        w1 = fs.getlength(a1) + 48; w2 = fs.getlength(a2) + 48
        x = (W - (w1 + 20 + w2)) / 2
        pill(L, x, bottom + 60, a1, fs, TEAL, (6, 35, 32), pad=(24, 14))
        pill(L, x + w1 + 20, bottom + 60, a2, fs, RED, (255, 255, 255), pad=(24, 14))
    elif t == "end":
        f, lines = fit_rich("See you <t>next week</t>", "anton", 150, 1600, 1, 80)
        draw_rich(L, lines, f, W / 2, 150)
        fx = font("xb", 34)
        s = ctx["show_plain"].upper() + "  ·  PLANET MULTIVERSE"
        d.text(((W - fx.getlength(s)) / 2, 340), s, font=fx, fill=(255, 255, 255, 220))
    return L


def content(L, beat):
    d = ImageDraw.Draw(L)
    x0, cy = 64, 560
    if "stat" in beat:
        val, label = beat["stat"]
        f = font("anton", 260 if len(val) <= 6 else 200)
        fl = font("xb", 46)
        lab = plain_wrap(label, fl, 760)
        a, de = f.getmetrics()
        h = a + de + 18 + len(lab) * 58
        top = cy - h / 2
        sh = Image.new("RGBA", L.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((x0, top + 6), val, font=f, fill=(0, 0, 0, 200))
        L.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
        d.text((x0, top), val, font=f, fill=TEAL)
        y = top + a + de + 8
        for ln in lab:
            d.text((x0 + 6, y), ln, font=fl, fill=(255, 255, 255)); y += 58
    elif "quotes" in beat:
        fq, fa = font("b", 48), font("sb", 28)
        cards = []
        for q, who in beat["quotes"]:
            ql = plain_wrap("“" + q + "”", fq, 820)
            cards.append((ql, who, 44 + len(ql) * 60 + 14 + 36 + 36))
        total = sum(c[2] for c in cards) + 28 * (len(cards) - 1)
        y = cy - total / 2
        for ql, who, h in cards:
            panel(L, (x0, y, x0 + 900, y + h), 205)
            d.rectangle((x0, y + 22, x0 + 8, y + h - 22), fill=TEAL)
            yy = y + 40
            for ln in ql:
                d.text((x0 + 44, yy), ln, font=fq, fill=(255, 255, 255)); yy += 60
            d.text((x0 + 44, yy + 16), who.upper(), font=fa, fill=TEAL)
            y += h + 28
    elif "bars" in beat:
        fl, fv = font("b", 34), font("anton", 50)
        rows = beat["bars"]
        rh = 92
        h = 50 + rh * len(rows)
        top = cy - h / 2 + 30
        panel(L, (x0, top, x0 + 1000, top + h), 205)
        for i, (lab, v) in enumerate(rows):
            y = top + 30 + i * rh
            last = i == len(rows) - 1
            d.text((x0 + 36, y), lab.upper(), font=fl, fill=(255, 255, 255))
            bx, by, bw = x0 + 36, y + 46, 780
            d.rounded_rectangle((bx, by, bx + bw, by + 16), radius=8, fill=(255, 255, 255, 40))
            d.rounded_rectangle((bx, by, bx + bw * v / 100, by + 16), radius=8, fill=RED if last else TEAL)
            d.text((x0 + 850, y + 6), f"{v}%", font=fv, fill=RED if last else TEAL)
    elif "facts" in beat:
        fk, fv = font("xb", 26), font("b", 50)
        rows = beat["facts"]
        rh = 116
        h = 40 + rh * len(rows)
        top = cy - h / 2 + 30
        panel(L, (x0, top, x0 + 880, top + h), 205)
        for i, (k, v) in enumerate(rows):
            y = top + 30 + i * rh
            d.text((x0 + 40, y), k.upper(), font=fk, fill=TEAL)
            d.text((x0 + 40, y + 36), v, font=fv, fill=(255, 255, 255))
            if i < len(rows) - 1:
                d.line((x0 + 40, y + rh - 8, x0 + 840, y + rh - 8), fill=(255, 255, 255, 40), width=2)
    elif "names" in beat:
        fn = font("xb", 52)
        rows = beat["names"]
        rh = 78
        h = 50 + rh * len(rows)
        top = cy - h / 2 + 30
        panel(L, (x0, top, x0 + 760, top + h), 205)
        for i, nm in enumerate(rows):
            y = top + 28 + i * rh
            d.ellipse((x0 + 40, y + 24, x0 + 58, y + 42), fill=TEAL)
            d.text((x0 + 82, y), nm.upper(), font=fn, fill=(255, 255, 255))
    elif "note" in beat:
        label, text = beat["note"]
        fk, fv = font("xb", 28), font("b", 52)
        ls = plain_wrap(text, fv, 800)
        h = 40 + 40 + len(ls) * 66 + 30
        top = cy - h / 2 + 30
        panel(L, (x0, top, x0 + 900, top + h), 205)
        d.rectangle((x0, top + 22, x0 + 8, top + h - 22), fill=TEAL)
        d.text((x0 + 44, top + 36), label.upper(), font=fk, fill=TEAL)
        y = top + 84
        for ln in ls:
            d.text((x0 + 44, y), ln, font=fv, fill=(255, 255, 255)); y += 66


def rundown_items(beat):
    """One layer per item, so they can appear one after another."""
    head = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    f, lines = fit_rich("This <t>week</t>", "anton", 104, 900, 1)
    draw_rich(head, lines, f, 120, 120, align="left")
    items = []
    fn, ft = font("anton", 70), font("xb", 46)
    for i, txt in enumerate(beat["items"]):
        L = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(L)
        col, row = divmod(i, 4)
        x, y = 120 + col * 860, 320 + row * 150
        panel(L, (x - 24, y - 14, x + 780, y + 104), 175, 22)
        d.text((x, y - 2), f"{i + 1:02d}", font=fn, fill=TEAL)
        lines = plain_wrap(txt.upper(), ft, 600)
        ty = y + 28 - (len(lines) - 1) * 26
        for ln in lines:
            d.text((x + 120, ty), ln, font=ft, fill=(255, 255, 255)); ty += 52
        items.append(L)
    return head, items


# ---------- captions ----------

def caption_chunks(text, maxc=44, maxw=8):
    words = text.split()
    chunks, cur = [], []
    for w in words:
        t = " ".join(cur + [w])
        if cur and (len(t) > maxc or len(cur) >= maxw):
            chunks.append(cur); cur = [w]
        else:
            cur.append(w)
    if cur: chunks.append(cur)
    # don't leave a lonely last word: move one over
    if len(chunks) > 1 and len(chunks[-1]) == 1 and len(chunks[-2]) > 2:
        chunks[-1].insert(0, chunks[-2].pop())
    return [" ".join(c) for c in chunks]


def caption_img(text):
    f = font("b", 42)
    tw = f.getlength(text)
    a, de = f.getmetrics()
    w, h = round(tw + 52), a + de + 22
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=16, fill=NAVY + (190,))
    d.text((26, 9), text, font=f, fill=(255, 255, 255))
    return im


def build_captions(lines, fixes=()):
    """fixes: [[spoken, shown], ...] so captions read "94%" where the voice says "ninety four percent"."""
    caps = []
    for ln in lines:
        text = ln["text"]
        for a, b in fixes:
            text = re.sub(r"\b" + re.escape(a) + r"\b", b, text)
        chunks = caption_chunks(text)
        total = sum(len(c) for c in chunks)
        t = ln["start"]
        dur = ln["end"] - ln["start"]
        for c in chunks:
            d = dur * len(c) / total
            caps.append((LEAD + t, LEAD + t + d, c))
            t += d
    return caps


# ---------- timeline ----------

def read_lines(folder):
    script = [re.sub(r"\s+", " ", p).strip() for p in (folder / "script.txt").read_text().split("\n\n") if p.strip()]
    lj = folder / "lines.json"
    if lj.exists():
        return json.loads(lj.read_text()), True
    out, t = [], 0.0
    for i, s in enumerate(script, 1):
        d = len(s.split()) / 2.55
        out.append({"line": i, "text": s, "start": round(t, 2), "end": round(t + d, 2)}); t += d + .3
    return out, False


def timeline(ep, lines):
    by = {l["line"]: l for l in lines}
    audio_end = lines[-1]["end"]
    beats = ep["beats"]
    total = LEAD + audio_end + ep.get("tail", 6)
    for i, b in enumerate(beats):
        b["t0"] = 0.0 if i == 0 else LEAD + by[b["line"]]["start"] - .15
    for i, b in enumerate(beats):
        b["t1"] = beats[i + 1]["t0"] if i + 1 < len(beats) else total
    return total, audio_end


# ---------- frames ----------

class Beat:
    def __init__(self, folder, b, idx, ctx):
        self.b, self.idx = b, idx
        t = b["type"]
        blur = t in ("title", "rundown", "outro", "end")
        self.bg = make_bg(folder, b, blur=blur)
        shade = {"story": SHADE_CARD, "hook": SHADE_CARD, "detail": None}.get(t, SHADE_FLAT)
        base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        if t == "detail":
            base.alpha_composite(SHADE_LEFT); base.alpha_composite(SHADE_TOP)
        else:
            base.alpha_composite(shade)
            if blur: base.alpha_composite(SHADE_TOP)
        if t not in ("title", "end"):
            logo_badge(base)
        self.base = base
        self.text = text_layer(b, ctx)
        self.items = None
        if t == "rundown":
            head, self.items = rundown_items(b)
            self.text.alpha_composite(head)
        self.full = base.copy(); self.full.alpha_composite(self.text)
        self.zoom_in = idx % 2 == 0
        self.drift = (-1 if idx % 3 == 0 else 1) * .25

    def bg_frame(self, t):
        b = self.b
        dur = max(.1, b["t1"] - b["t0"])
        p = min(1.0, max(0.0, (t - b["t0"]) / (dur + XFADE)))
        p = p * p * (3 - 2 * p) * .5 + p * .5
        k = 1 + (F - 1) * (p if self.zoom_in else 1 - p)
        bw, bh = self.bg.size
        cw, ch = bw / k, bh / k
        cx = bw / 2 + (bw - cw) / 2 * self.drift * (p - .5) * 2
        cy = bh / 2
        box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
        return self.bg.resize((W, H), Image.BILINEAR, box=box).convert("RGBA")

    def frame(self, t):
        fr = self.bg_frame(t)
        lt = t - self.b["t0"]
        if self.items is not None:
            fr.alpha_composite(self.base)
            fr.alpha_composite(fade(self.text, lt))
            span = (self.b["t1"] - self.b["t0"]) * .8
            for i, it in enumerate(self.items):
                at = .5 + span * i / len(self.items)
                if lt > at:
                    fr.alpha_composite(fade(it, lt - at, slide=0))
            return fr
        if lt >= TEXT_IN:
            fr.alpha_composite(self.full)
        else:
            fr.alpha_composite(self.base)
            fr.alpha_composite(fade(self.text, lt))
        return fr


def fade(layer, lt, slide=22):
    if lt >= TEXT_IN: return layer
    p = max(0.0, lt / TEXT_IN)
    p = 1 - (1 - p) ** 3
    a = layer.getchannel("A").point(lambda v: int(v * p))
    out = layer.copy(); out.putalpha(a)
    if slide:
        dy = round((1 - p) * slide)
        moved = Image.new("RGBA", layer.size, (0, 0, 0, 0)); moved.paste(out, (0, dy)); out = moved
    return out


def rail(fr, t, total, marks):
    d = ImageDraw.Draw(fr)
    y = H - 7
    d.rectangle((0, y, W, H), fill=(255, 255, 255, 40))
    d.rectangle((0, y, W * min(1, t / total), H), fill=TEAL)
    for m in marks:
        x = W * m / total
        d.rectangle((x - 2, y - 5, x + 2, H), fill=(255, 255, 255, 200))


def render_frame(beats, objs, caps, capimgs, t, total, marks):
    i = max(j for j, b in enumerate(beats) if b["t0"] <= t or j == 0)
    fr = objs[i].frame(t)
    if i > 0 and t - beats[i]["t0"] < XFADE:
        prev = objs[i - 1].frame(t)
        a = (t - beats[i]["t0"]) / XFADE
        fr = Image.blend(prev, fr, a * a * (3 - 2 * a))
    for k, (c0, c1, txt) in enumerate(caps):
        if c0 <= t < c1:
            im = capimgs[k]
            fr.alpha_composite(im, ((W - im.width) // 2, H - 52 - im.height))
            break
    rail(fr, t, total, marks)
    return fr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--stills", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--start", type=float, default=0, help="render only from this second (testing)")
    ap.add_argument("--dur", type=float, default=0, help="render only this many seconds (testing)")
    args = ap.parse_args()
    folder = pathlib.Path(args.folder)
    ep = json.loads((folder / "episode.json").read_text())
    lines, real = read_lines(folder)
    total, audio_end = timeline(ep, lines)
    ctx = {"show": ep.get("show", "This Week at <t>Marvel</t>"), "dates": ep.get("dates", ""),
           "show_plain": re.sub(r"</?t>", "", ep.get("show", "This Week at Marvel"))}
    beats = ep["beats"]
    objs = [Beat(folder, b, i, ctx) for i, b in enumerate(beats)]
    marks = [b["t0"] for b in beats if b["type"] == "story"]
    caps = build_captions(lines, ep.get("caption_fixes", []))
    capimgs = [caption_img(c[2]) for c in caps]
    print(f"{len(beats)} beats, {total:.1f} s, voice {'timed' if real else 'estimated'}", flush=True)

    if args.stills:
        out = folder / "previews"; out.mkdir(exist_ok=True)
        thumbs = []
        for i, b in enumerate(beats):
            t = min(b["t1"] - .1, b["t0"] + max(1.6, (b["t1"] - b["t0"]) * .6))
            fr = render_frame(beats, objs, caps, capimgs, t, total, marks).convert("RGB")
            fr.save(out / f"beat-{i + 1:02d}.jpg", quality=88)
            thumbs.append(fr.resize((480, 270), Image.LANCZOS))
        cols = 4
        sheet = Image.new("RGB", (cols * 480, math.ceil(len(thumbs) / cols) * 270), NAVY)
        for i, th in enumerate(thumbs):
            sheet.paste(th, ((i % cols) * 480, (i // cols) * 270))
        sheet.save(out / "contact-sheet.jpg", quality=85)
        print("stills in", out)
        return

    vo = folder / "vo.wav"
    if not vo.exists():
        sys.exit("no vo.wav yet: run the This Week at Marvel action (or use --stills)")
    out = pathlib.Path(args.out) if args.out else folder / "episode.mp4"
    t_from = args.start
    t_to = min(total, t_from + args.dur) if args.dur else total
    n = round((t_to - t_from) * FPS)
    tmp = pathlib.Path(tempfile.mkdtemp())
    bed = tmp / "bed.wav"
    subprocess.run([sys.executable, str(ROOT / "assets/music/pm_news_bed.py"), f"{total + 1:.1f}", str(bed)], check=True,
                   stdout=subprocess.DEVNULL)
    tail_at = LEAD + audio_end + .4
    music = (f"[1:a]atrim=0:{total:.2f},volume='if(gt(t,{tail_at:.2f}),0.55,0.13)':eval=frame,"
             f"afade=t=out:st={total - 2.5:.2f}:d=2.5[m]")
    voice = f"[0:a]adelay={int(LEAD * 1000)}|{int(LEAD * 1000)},apad=whole_dur={total:.2f}[v]"
    mix = tmp / "mix.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(vo), "-i", str(bed), "-filter_complex",
                    f"{voice};{music};[v][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]",
                    "-map", "[a]", "-ar", "48000", "-ac", "2", str(mix)], check=True)
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-ss", f"{t_from:.3f}", "-t", f"{t_to - t_from:.3f}", "-i", str(mix),
                            "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                            "-shortest", str(out)], stdin=subprocess.PIPE)
    for k in range(n):
        t = t_from + k / FPS
        enc.stdin.write(render_frame(beats, objs, caps, capimgs, t, total, marks).convert("RGB").tobytes())
        if k % (FPS * 15) == 0:
            print(f"  {t:6.1f} / {t_to:.1f} s", flush=True)
    enc.stdin.close()
    if enc.wait():
        sys.exit("ffmpeg failed")
    (folder / "episode-info.json").write_text(json.dumps({
        "seconds": round(total, 1), "beats": [{k: b[k] for k in ("line", "type", "t0", "t1")} for b in beats],
        "chapters": [[round(b["t0"]), re.sub(r"</?t>", "", b["headline"])] for b in beats if b["type"] == "story"]},
        indent=1))
    print("wrote", out)


if __name__ == "__main__":
    main()
