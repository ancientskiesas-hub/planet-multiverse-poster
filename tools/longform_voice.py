"""Split a long-form script into parts for the voice clone, and join the parts back together.

The cloned voice runs on CPU at roughly 16x real time, so a 4 to 8 minute script is cut into parts that the
"This Week at Marvel" action narrates side by side (tools/clone_voice.py, unchanged, on each part).

  python tools/longform_voice.py split <folder> <part> <parts>
      writes <folder>/parts/p<part>/script.txt with its share of the lines (prints "empty" if it has none)
  python tools/longform_voice.py merge <folder>
      joins parts/p*/vo-standard.wav with 0.3 s pauses into <folder>/vo.wav, writes <folder>/lines.json
      (line numbers and times for the whole script) and <folder>/clone-report.txt
"""
import json, pathlib, re, sys, wave

PAUSE = 0.3


def script_lines(folder):
    return [re.sub(r"\s+", " ", p).strip() for p in (folder / "script.txt").read_text().split("\n\n") if p.strip()]


def split(folder, part, parts):
    lines = script_lines(folder)
    per = -(-len(lines) // parts)
    mine = lines[(part - 1) * per: part * per]
    if not mine:
        print("empty"); return
    out = folder / "parts" / f"p{part}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "script.txt").write_text("\n\n".join(mine) + "\n")
    (out / "first-line.txt").write_text(str((part - 1) * per + 1))
    print(f"part {part}: lines {(part - 1) * per + 1}-{(part - 1) * per + len(mine)}")


def merge(folder):
    parts = sorted((p for p in (folder / "parts").glob("p*") if (p / "vo-standard.wav").exists()),
                   key=lambda p: int(p.name[1:]))
    total_lines = len(script_lines(folder))
    frames, lines, report, t, params = [], [], [], 0.0, None
    misses = []
    for p in parts:
        first = int((p / "first-line.txt").read_text())
        with wave.open(str(p / "vo-standard.wav")) as w:
            if params is None:
                params = w.getparams()
            assert w.getframerate() == params.framerate and w.getsampwidth() == params.sampwidth
            data = w.readframes(w.getnframes())
            dur = w.getnframes() / w.getframerate()
        if frames:
            frames.append(b"\0" * (int(PAUSE * params.framerate) * params.sampwidth * params.nchannels))
            t += PAUSE
        for x in json.loads((p / "lines-standard.json").read_text()):
            y = dict(x, line=first + x["line"] - 1, start=round(t + x["start"], 2), end=round(t + x["end"], 2))
            lines.append(y)
            if x.get("word_miss", 0) > .1:
                misses.append(f"  line {y['line']} miss {x['word_miss']:.0%}: heard \"{x['heard']}\"")
        frames.append(data)
        t += dur
        report.append(f"--- {p.name} (from line {first}) ---")
        report.append((p / "clone-report.txt").read_text().strip())
    got = sorted(x["line"] for x in lines)
    if got != list(range(1, total_lines + 1)):
        sys.exit(f"missing lines: have {got}, script has {total_lines}")
    with wave.open(str(folder / "vo.wav"), "wb") as w:
        w.setparams(params)
        w.writeframes(b"".join(frames))
    (folder / "lines.json").write_text(json.dumps(lines, indent=1))
    head = [f"Narration: {t:.1f} s, {len(lines)} lines in {len(parts)} parts",
            "Lines where Whisper heard something different (check by ear):" if misses else "Every line passed the word check.",
            *misses, ""]
    (folder / "clone-report.txt").write_text("\n".join(head + report) + "\n")
    print("\n".join(head))


if __name__ == "__main__":
    cmd, folder = sys.argv[1], pathlib.Path(sys.argv[2])
    if cmd == "split":
        split(folder, int(sys.argv[3]), int(sys.argv[4]))
    elif cmd == "merge":
        merge(folder)
    else:
        sys.exit(__doc__)
