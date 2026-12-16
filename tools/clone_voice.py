"""Narrate a Planet Multiverse script in Matthew's cloned voice (optional, off by default).

Normal daily Shorts never call this. It only runs when the "Clone voice" GitHub action is started by hand
(.github/workflows/clone-voice.yml). It uses Chatterbox (Resemble AI, MIT license, commercial use allowed),
on CPU, cloned from a clip of Matthew's own recording. Only ever use Matthew's own voice as the reference.

Usage:
  python tools/clone_voice.py <folder> [--engine standard|turbo|both] [--ref path.wav --ref-start S --ref-end E]

<folder> holds script.txt: one line per paragraph, blank lines between (same as his recording scripts).
Optional <folder>/compare.json: [{"text": "...", "real": "path/to/his.wav", "start": s, "end": e}, ...]
  -> also clones those exact lines and writes compare-<engine>.wav = his real take, a beep, then the clone,
     so he can hear them side by side.

Writes, per engine:
  vo-<engine>.wav     the narration: lines joined with 0.3 s pauses, every pause inside a line cut to 0.3 s,
                      loudness -16 LUFS (same as tools/vo_prep.py)
  lines-<engine>.json each line's start/end in vo-<engine>.wav, for the beats' "dur" in short.json
  clone-report.txt    build time, a word check (Whisper transcript vs script) and a voice-match score

Every clip Chatterbox makes carries Resemble's inaudible Perth watermark marking it as AI-made. Keep it.
"""
import argparse, json, pathlib, re, subprocess, sys, time

import numpy as np

SR = 24000
PAUSE = 0.3

ap = argparse.ArgumentParser()
ap.add_argument("folder")
ap.add_argument("--engine", default="standard", choices=["standard", "turbo", "both"])
ap.add_argument("--ref", default="shorts/approved/2026-12-17-doomsday-reviews-voiced/vo.wav",
                help="Matthew's own recording to clone from")
ap.add_argument("--ref-start", type=float, default=13.35)
ap.add_argument("--ref-end", type=float, default=31.4)
ap.add_argument("--exaggeration", type=float, default=0.5)
ap.add_argument("--cfg", type=float, default=0.5)
ap.add_argument("--tries", type=int, default=3, help="re-make a line whose words don't match the script")
args = ap.parse_args()

folder = pathlib.Path(args.folder)
lines = [re.sub(r"\s+", " ", p).strip() for p in (folder / "script.txt").read_text().split("\n\n") if p.strip()]
compare = json.loads((folder / "compare.json").read_text()) if (folder / "compare.json").exists() else []
work = folder / "clone-work"
work.mkdir(exist_ok=True)


def sh(*cmd):
    subprocess.run(cmd, check=True)


def load(path, start=None, end=None):
    cmd = ["ffmpeg", "-v", "error"]
    if start is not None:
        cmd += ["-ss", str(start), "-to", str(end)]
    cmd += ["-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, dtype=np.float32).copy()


def save(path, wav):
    import soundfile as sf
    sf.write(str(path), wav, SR)


def tidy(wav):
    """Trim silence at both ends and cut every pause inside the line down to 0.3 s."""
    tmp_in, tmp_out = work / "_in.wav", work / "_out.wav"
    save(tmp_in, wav)
    th = "-42dB"
    filt = (f"silenceremove=start_periods=1:start_threshold={th}:start_silence=0.03,"
            f"silenceremove=stop_periods=-1:stop_duration={PAUSE}:stop_threshold={th}:stop_silence={PAUSE / 2},"
            f"areverse,silenceremove=start_periods=1:start_threshold={th}:start_silence=0.08,areverse")
    sh("ffmpeg", "-y", "-v", "error", "-i", str(tmp_in), "-af", filt, str(tmp_out))
    return load(tmp_out)


def loudnorm(src, dst, sr=48000):
    sh("ffmpeg", "-y", "-v", "error", "-i", str(src), "-af", "highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=11",
       "-ar", str(sr), "-ac", "1", str(dst))


ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
ABBR = {"dr": "doctor", "jr": "junior", "sr": "senior", "mr": "mister", "vs": "versus"}


def say(n):
    """Spell a whole number the way he'd read it (2005 -> two thousand five), so Whisper's digits match the script."""
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])
    if n < 1000:
        return ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + say(n % 100))
    return say(n // 1000) + " thousand" + ("" if n % 1000 == 0 else " " + say(n % 1000))


def words(s):
    s = s.lower().replace("%", " percent").replace("-", " ").replace(",", "")
    out = []
    for w in re.findall(r"[a-z0-9']+", s):
        if w.isdigit() and len(w) <= 6:
            out += say(int(w)).split()
        else:
            out.append(ABBR.get(w, w))
    return out


def wer(ref, hyp):
    r, h = words(ref), words(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
    return d[len(h)] / max(1, len(r))


print("Loading Whisper (word check)...", flush=True)
from faster_whisper import WhisperModel
asr = WhisperModel("small.en", device="cpu", compute_type="int8")


def transcribe(wav):
    save(work / "_asr.wav", wav)
    segs, _ = asr.transcribe(str(work / "_asr.wav"), beam_size=5)
    return " ".join(s.text.strip() for s in segs)


ref_clip = work / "ref.wav"
save(ref_clip, load(args.ref, args.ref_start, args.ref_end))
report = [f"Reference: {args.ref} {args.ref_start}-{args.ref_end} s (Matthew's own recording)", ""]

import torch
torch.set_num_threads(max(1, torch.get_num_threads()))
engines = ["standard", "turbo"] if args.engine == "both" else [args.engine]

for eng in engines:
    t0 = time.time()
    if eng == "turbo":
        from chatterbox.tts_turbo import ChatterboxTurboTTS as M
    else:
        from chatterbox.tts import ChatterboxTTS as M
    model = M.from_pretrained(device="cpu")
    model.prepare_conditionals(str(ref_clip), exaggeration=args.exaggeration)
    load_s = time.time() - t0
    print(f"[{eng}] model ready in {load_s:.0f} s", flush=True)

    def make(text):
        best = None
        for k in range(args.tries):
            t = time.time()
            if eng == "turbo":
                out = model.generate(text)
            else:
                out = model.generate(text, exaggeration=args.exaggeration, cfg_weight=args.cfg)
            wav = tidy(out.squeeze(0).numpy().astype(np.float32))
            heard = transcribe(wav)
            score = wer(text, heard)
            print(f"[{eng}] try {k + 1}: {time.time() - t:.0f} s for {len(wav) / SR:.1f} s audio, word miss {score:.0%}: {heard}",
                  flush=True)
            if best is None or score < best[1]:
                best = (wav, score, heard)
            if score <= 0.1:
                break
        return best

    gen_t = time.time()
    parts, timings, t = [], [], 0.0
    gap = np.zeros(int(PAUSE * SR), dtype=np.float32)
    for i, text in enumerate(lines, 1):
        wav, score, heard = make(text)
        if parts:
            parts.append(gap)
            t += PAUSE
        timings.append({"line": i, "text": text, "start": round(t, 2), "end": round(t + len(wav) / SR, 2),
                        "heard": heard, "word_miss": round(score, 2)})
        parts.append(wav)
        t += len(wav) / SR
    raw = work / f"vo-{eng}-raw.wav"
    save(raw, np.concatenate(parts))
    loudnorm(raw, folder / f"vo-{eng}.wav")
    (folder / f"lines-{eng}.json").write_text(json.dumps(timings, indent=1))
    gen_s = time.time() - gen_t

    # voice match: how close the clone sounds to him, next to how close his own voice is to itself
    ve = model.ve
    def emb(w):
        import librosa
        w16 = librosa.resample(w, orig_sr=SR, target_sr=16000)
        e = ve.embeds_from_wavs([w16], sample_rate=16000)
        return e.mean(0) / np.linalg.norm(e.mean(0))
    e_ref = emb(load(ref_clip))
    e_clone = emb(np.concatenate(parts))
    e_self = emb(load(args.ref, 0, args.ref_start - 0.3))

    report += [f"== {eng} ==",
               f"model load (incl. download): {load_s:.0f} s; narration: {gen_s:.0f} s for {t:.1f} s of audio",
               f"voice match vs his reference: clone {float(e_ref @ e_clone):.3f}; his own other lines {float(e_ref @ e_self):.3f} (1.0 = same)"]
    for x in timings:
        report.append(f"  line {x['line']} {x['start']:.2f}-{x['end']:.2f} miss {x['word_miss']:.0%}: {x['heard']}")

    if compare:
        beep = (0.15 * np.sin(2 * np.pi * 880 * np.arange(int(0.12 * SR)) / SR)).astype(np.float32)
        sil = np.zeros(int(0.6 * SR), dtype=np.float32)
        real = np.concatenate([np.concatenate([load(c["real"], c["start"], c["end"]), gap]) for c in compare])
        fake = np.concatenate([np.concatenate([make(c["text"])[0], gap]) for c in compare])
        real, fake = real / (np.abs(real).max() + 1e-6) * 0.8, fake / (np.abs(fake).max() + 1e-6) * 0.8
        save(work / "_cmp.wav", np.concatenate([real, sil, beep, sil, fake]))
        loudnorm(work / "_cmp.wav", folder / f"compare-{eng}.wav")
        report.append(f"compare-{eng}.wav: his real take, a beep, then the clone saying the same words")
    report.append(f"total for {eng}: {time.time() - t0:.0f} s")
    report.append("")
    del model

(folder / "clone-report.txt").write_text("\n".join(report) + "\n")
print("\n".join(report))
