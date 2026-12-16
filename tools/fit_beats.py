"""Time a Short's beats to its cloned (or recorded) voiceover lines.

Usage:  python tools/fit_beats.py <folder> [--lines lines-standard.json]

short.json beats mark where a script line starts with "line": N (1-based, the
paragraph number in script.txt). That beat then starts exactly when line N is
heard. Beats without "line" (an image swap in the middle of a line) share the
gap evenly with the anchored beat before them. The first beat starts at 0, and
the last beat runs until the voice ends plus "tail" seconds (default 0.8).

It also sets "voiceover": "vo-standard.wav" (or the --lines engine) when missing.
"""
import argparse, json, sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("folder")
ap.add_argument("--lines", default="lines-standard.json")
ap.add_argument("--tail", type=float, default=0.8)
a = ap.parse_args()

folder = Path(a.folder)
spec_p = folder / "short.json"
spec = json.loads(spec_p.read_text())
lines = json.loads((folder / a.lines).read_text())
starts = {l["line"]: l["start"] for l in lines}
voice_end = max(l["end"] for l in lines)
vo_start = float(spec.get("vo_start", 0.25))
beats = spec["beats"]

# Start time of every anchored beat.
anchors = {}
for i, b in enumerate(beats):
    if "line" in b:
        n = int(b["line"])
        if n not in starts:
            sys.exit(f"beat {i + 1} points at line {n}, but the voiceover has lines {sorted(starts)}")
        anchors[i] = 0.0 if i == 0 else vo_start + starts[n]
anchors[0] = 0.0
end_t = vo_start + voice_end + a.tail
idx = sorted(anchors)
if any(anchors[x] >= anchors[y] for x, y in zip(idx, idx[1:])) or anchors[idx[-1]] >= end_t:
    sys.exit("beats' lines must go up in order")

for k, i in enumerate(idx):
    nxt = idx[k + 1] if k + 1 < len(idx) else len(beats)
    t_next = anchors[nxt] if nxt < len(beats) else end_t
    group = list(range(i, nxt))
    share = (t_next - anchors[i]) / len(group)
    for j in group:
        beats[j]["dur"] = round(share, 2)

short = [j + 1 for j, b in enumerate(beats) if b["dur"] < 1.2]
if short:
    print(f"note: beats {short} are under 1.2 s; consider merging them", file=sys.stderr)
if not spec.get("voiceover"):
    spec["voiceover"] = a.lines.replace("lines-", "vo-").replace(".json", ".wav")
spec_p.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n")
print("durations:", [b["dur"] for b in beats], f"total {sum(b['dur'] for b in beats):.2f}s")
