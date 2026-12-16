"""Word-level transcript of a voiceover recording, so repeated takes can be found
by reading the words (like the Ancient Skies voice cleanup).

    python tools/transcribe.py shorts/pending/<slug>/raw

For every .mp3/.wav in the folder it writes <name>.vosk.txt and <name>.whisper.txt
(each word with its start time) plus matching .json files. Vosk writes what was
actually said, restarts included; Whisper is easier to read but can tidy them away,
so check repeats against the Vosk lines.
"""
import json, os, subprocess, sys, wave

folder = sys.argv[1]
files = sorted(f for f in os.listdir(folder) if f.lower().endswith((".mp3", ".wav")))

def to_wav(src, dst):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-ac", "1", "-ar", "16000", dst], check=True)

def lines(words):
    out, cur, last = [], [], None
    for w in words:
        if last is not None and w["start"] - last > 0.6 and cur:
            out.append(cur); cur = []
        cur.append(w); last = w["end"]
    if cur: out.append(cur)
    return "\n".join(f"[{c[0]['start']:6.2f}-{c[-1]['end']:6.2f}] " + " ".join(x["word"] for x in c) for c in out)

from vosk import Model, KaldiRecognizer, SetLogLevel
SetLogLevel(-1)
vm = Model(os.environ.get("VOSK_MODEL", "vosk-model"))
from faster_whisper import WhisperModel
wm = WhisperModel(os.environ.get("WHISPER_MODEL", "medium.en"), device="cpu", compute_type="int8")

for f in files:
    name = os.path.splitext(f)[0]
    wav = f"/tmp/{name}.wav"
    to_wav(os.path.join(folder, f), wav)
    wf = wave.open(wav); r = KaldiRecognizer(vm, 16000); r.SetWords(True)
    vw = []
    while True:
        d = wf.readframes(4000)
        if not d: break
        if r.AcceptWaveform(d): vw += json.loads(r.Result()).get("result", [])
    vw += json.loads(r.FinalResult()).get("result", [])
    vw = [{"word": w["word"], "start": round(w["start"], 2), "end": round(w["end"], 2)} for w in vw]
    import numpy as np
    w2 = wave.open(wav); pcm = np.frombuffer(w2.readframes(w2.getnframes()), np.int16).astype(np.float32) / 32768
    segs, _ = wm.transcribe(pcm, word_timestamps=True, condition_on_previous_text=False, vad_filter=False, language="en")
    ww = [{"word": w.word.strip(), "start": round(w.start, 2), "end": round(w.end, 2)} for s in segs for w in s.words]
    for tag, words in (("vosk", vw), ("whisper", ww)):
        json.dump(words, open(os.path.join(folder, f"{name}.{tag}.json"), "w"), indent=0)
        open(os.path.join(folder, f"{name}.{tag}.txt"), "w").write(lines(words) + "\n")
    print("==", f); print(lines(vw)); print("-- whisper"); print(lines(ww))
