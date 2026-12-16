"""Clean up Matthew's raw voiceover for a voiced Planet Multiverse Short and print each line's timing.

Usage:  python3 tools/vo_prep.py <raw recording (m4a/mp3/wav/ogg)> shorts/pending/<slug>/vo.wav

What it does (his voiceover rules):
  * trims silence at the start and end, and shortens every pause longer than 0.3 s down to 0.3 s
  * evens out loudness (about -16 LUFS, peaks under -1.5 dB) so it sits clearly over the music bed
  * prints the spoken chunks with start/end times, so each beat's "dur" in short.json can match its line

It does NOT cut ad-libs or repeated lines. If he repeated a line, keep the best, most complete take by
listening and trimming by hand (ffmpeg -ss/-to) before running this; keep ad-libs unless his voice note says cut them.
"""
import re, subprocess, sys

if len(sys.argv) != 3:
    sys.exit(__doc__)
src, out = sys.argv[1], sys.argv[2]
PAUSE, THRESH = 0.3, "-42dB"

filt = (f"silenceremove=start_periods=1:start_threshold={THRESH}:start_silence=0.05,"
        f"silenceremove=stop_periods=-1:stop_duration={PAUSE}:stop_threshold={THRESH}:stop_silence={PAUSE / 2},"
        "areverse,silenceremove=start_periods=1:start_threshold=" + THRESH + ":start_silence=0.1,areverse,"
        "highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=11")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-af", filt, "-ar", "48000", "-ac", "1", out], check=True)

dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                           capture_output=True, text=True, check=True).stdout)
log = subprocess.run(["ffmpeg", "-i", out, "-af", f"silencedetect=noise={THRESH}:d=0.22", "-f", "null", "-"],
                     capture_output=True, text=True).stderr
starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", log)]
ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
chunks, t = [], 0.0
for s, e in zip(starts, ends + [dur] * (len(starts) - len(ends))):
    if s - t > 0.15:
        chunks.append((t, s))
    t = e
if dur - t > 0.15:
    chunks.append((t, dur))
print(f"wrote {out}: {dur:.2f} s, {len(chunks)} spoken chunks (pauses of {PAUSE} s or less between them)")
for i, (a, b) in enumerate(chunks, 1):
    print(f"  chunk {i}: {a:6.2f} -> {b:6.2f}  ({b - a:.2f} s)")
print("Set each beat's dur so its headline appears as its line starts (add vo_start, default 0.25 s, to the first beat).")
