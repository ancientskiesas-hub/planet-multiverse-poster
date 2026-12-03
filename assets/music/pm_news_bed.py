"""Planet Multiverse news music bed (original, made from scratch: no copyright claims).

Smooth electric-piano chords at 100 BPM (Fmaj7 - G6 - Em7 - Am7), soft bass, light drums,
gentle arp from bar 2, ends on a resolved chord with a 1.5 s fade. Same track Matthew approved
for the Black Knight / Doomsday-spoil Shorts (Nov 30, 2026).

Usage: python3 pm_news_bed.py <seconds> <out.wav>
"""
import sys, wave
import numpy as np

SR = 48000; BPM = 100; BEAT = 60 / BPM; BAR = 4 * BEAT


def make(DUR, out):
    N = int(SR * (DUR + 1))
    L = np.zeros(N); R = np.zeros(N)
    rng = np.random.default_rng(4)

    def midi(m): return 440 * 2 ** ((m - 69) / 12)

    def add(sig, t, pan=0.0, gain=1.0):
        i = int(t * SR); j = min(N, i + len(sig))
        if i >= N: return
        s = sig[:j - i] * gain
        L[i:j] += s * np.sqrt((1 - pan) / 2); R[i:j] += s * np.sqrt((1 + pan) / 2)

    def env(n, a=0.005, d=0.4):
        t = np.arange(n) / SR
        return np.minimum(1, t / a) * np.exp(-t / d)

    def ep(m, length=1.2, d=0.9):
        n = int(length * SR); t = np.arange(n) / SR; f = midi(m)
        s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / 0.25) + 0.12 * np.sin(2 * np.pi * 3 * f * t) * np.exp(-t / 0.1)
        s *= 1 + 0.08 * np.sin(2 * np.pi * 5 * t)
        return s * env(n, 0.008, d)

    def pluck(m, length=0.5):
        n = int(length * SR); t = np.arange(n) / SR; f = midi(m)
        s = 2 * np.abs(2 * ((f * t) % 1) - 1) - 1
        return s * env(n, 0.003, 0.12)

    def bass(m, length):
        n = int(length * SR); t = np.arange(n) / SR; f = midi(m)
        s = np.tanh(1.6 * np.sin(2 * np.pi * f * t))
        return s * np.minimum(1, t / 0.01) * np.minimum(1, (length - t) / 0.05)

    def kick():
        n = int(0.35 * SR); t = np.arange(n) / SR
        f = 45 + 75 * np.exp(-t / 0.04)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.12)

    def noise_hit(length, d, hp=True):
        n = int(length * SR); x = rng.standard_normal(n)
        if hp: x = np.diff(np.concatenate([[0], x]))
        return x * env(n, 0.001, d)

    CH = [([53, 57, 60, 64], 41), ([55, 59, 62, 64], 43), ([52, 55, 59, 62], 40), ([57, 60, 64, 67], 45)]
    nbars = int(np.ceil(DUR / BAR))
    for b in range(nbars):
        t0 = b * BAR
        notes, root = CH[b % 4]
        last = b == nbars - 1
        if last: notes, root = CH[0]
        for off, g in [(0, 0.16), (1.5 * BEAT, 0.11)]:
            for k, m in enumerate(notes):
                add(ep(m + 12, 2.2 if last else 1.4, 1.6 if last else 0.8), t0 + off + k * 0.012, pan=(k - 1.5) * 0.25, gain=g)
        if last: continue
        add(bass(root, BEAT * 1.4), t0, gain=0.22)
        add(bass(root, BEAT * 0.9), t0 + 2.5 * BEAT, gain=0.18)
        add(bass(root + 7, BEAT * 0.5), t0 + 3.5 * BEAT, gain=0.14)
        add(kick(), t0, gain=0.5); add(kick(), t0 + 2 * BEAT, gain=0.45)
        for s in (1, 3): add(noise_hit(0.25, 0.06), t0 + s * BEAT, gain=0.06)
        for e in range(8): add(noise_hit(0.06, 0.012), t0 + e * BEAT / 2, pan=0.3, gain=0.05 if e % 2 else 0.03)
        if b >= 1:
            arp = [notes[0] + 24, notes[2] + 12, notes[1] + 24, notes[3] + 12]
            for e in range(8):
                add(pluck(arp[e % 4]), t0 + e * BEAT / 2, pan=-0.4 if e % 2 else 0.4, gain=0.05)

    mix = np.stack([L, R], 1)[: int(DUR * SR)]
    for dl, g in [(0.031, 0.25), (0.047, 0.18), (0.071, 0.12)]:
        k = int(dl * SR); mix[k:] += g * mix[:-k][:, ::-1]
    mix /= np.abs(mix).max() / 0.85
    fade = int(1.5 * SR); mix[-fade:] *= np.linspace(1, 0, fade)[:, None]
    fi = int(0.05 * SR); mix[:fi] *= np.linspace(0, 1, fi)[:, None]
    w = wave.open(str(out), "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((mix * 32767).astype(np.int16).tobytes()); w.close()


if __name__ == "__main__":
    make(float(sys.argv[1]), sys.argv[2])
