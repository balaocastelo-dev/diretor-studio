"""Trilha instrumental alegre, sintetizada (livre de direitos), no clima de animação familiar."""
import wave

import numpy as np

SR = 48000
BPM = 112.0
BEAT = 60.0 / BPM
BAR = BEAT * 4

# Progressão C - G - Am - F
CHORDS = [
    [261.63, 329.63, 392.00, 523.25],
    [196.00, 246.94, 293.66, 392.00],
    [220.00, 261.63, 329.63, 440.00],
    [174.61, 220.00, 261.63, 349.23],
]
BASS = [130.81, 98.00, 110.00, 87.31]
MELODY = [
    (0.0, 523.25, 0.4), (0.5, 659.25, 0.4), (1.0, 783.99, 0.6), (2.0, 659.25, 0.4), (2.5, 587.33, 0.4), (3.0, 523.25, 0.7),
    (0.0, 587.33, 0.4), (0.5, 783.99, 0.4), (1.0, 880.00, 0.6), (2.0, 783.99, 0.4), (2.5, 659.25, 0.4), (3.0, 587.33, 0.7),
    (0.0, 523.25, 0.4), (0.5, 659.25, 0.4), (1.0, 880.00, 0.6), (2.0, 783.99, 0.4), (2.5, 659.25, 0.4), (3.0, 523.25, 0.7),
    (0.0, 440.00, 0.4), (0.5, 523.25, 0.4), (1.0, 659.25, 0.6), (2.0, 587.33, 0.4), (2.5, 523.25, 0.4), (3.0, 523.25, 0.8),
]


def sintetizar(dur, saida):
    dur = max(2.0, float(dur))
    n = int(SR * dur)
    t = np.arange(n) / SR
    L = np.zeros(n)
    R = np.zeros(n)
    for b in range(int(np.ceil(dur / BAR))):
        ci = b % 4
        t0 = b * BAR
        i0, i1 = int(t0 * SR), min(n, int((t0 + BAR) * SR))
        if i0 >= n:
            break
        lt = np.arange(i1 - i0) / SR
        env = np.clip(np.minimum(lt / 0.12, 1.0) * np.minimum((BAR - lt) / 0.18, 1.0), 0, 1)
        pad = sum(0.11 * np.sin(2 * np.pi * f * lt) + 0.03 * np.sin(2 * np.pi * f * 2 * lt) for f in CHORDS[ci])
        L[i0:i1] += pad * env * 0.55
        R[i0:i1] += pad * env * 0.55
        for off in (0.0, 2.0):
            bi0 = int((t0 + off * BEAT) * SR)
            bi1 = min(n, int((t0 + off * BEAT + BEAT * 1.6) * SR))
            if bi0 >= n:
                continue
            blt = np.arange(bi1 - bi0) / SR
            benv = np.exp(-blt * 3.8) * np.minimum(blt / 0.01, 1.0)
            sig = (0.28 * np.sin(2 * np.pi * BASS[ci] * blt) + 0.08 * np.sin(4 * np.pi * BASS[ci] * blt)) * benv
            L[bi0:bi1] += sig
            R[bi0:bi1] += sig
        brilho = 0.45 if b == 0 else (0.75 if b == 1 else 1.0)
        for off, freq, db in MELODY[ci * 6:(ci + 1) * 6]:
            ni0 = int((t0 + off * BEAT) * SR)
            ni1 = min(n, int((t0 + off * BEAT + db * BEAT) * SR))
            if ni0 >= n:
                continue
            nlt = np.arange(ni1 - ni0) / SR
            nenv = np.exp(-nlt * 7.5) * np.minimum(nlt / 0.005, 1.0)
            sig = (0.22 * np.sin(2 * np.pi * freq * nlt) + 0.07 * np.sin(6 * np.pi * freq * nlt) * np.exp(-nlt * 18)) * nenv * brilho
            pan = 0.42 if int(off * 2) % 2 == 0 else 0.58
            L[ni0:ni1] += sig * (1 - pan) * 1.4
            R[ni0:ni1] += sig * pan * 1.4
        if b >= 1:
            rng = np.random.default_rng(100 + b)
            for off in (0.5, 1.5, 2.5, 3.5):
                si0 = int((t0 + off * BEAT) * SR)
                si1 = min(n, int((t0 + off * BEAT + 0.055) * SR))
                if si0 >= n:
                    continue
                noise = rng.normal(0, 0.035, si1 - si0) * np.exp(-np.arange(si1 - si0) / SR * 65.0)
                L[si0:si1] += noise
                R[si0:si1] += noise
    env_all = np.clip(np.minimum(t / 0.5, 1.0) * np.minimum((dur - t) / 1.2, 1.0), 0, 1)
    L = np.clip(L * env_all * 0.85, -0.95, 0.95)
    R = np.clip(R * env_all * 0.85, -0.95, 0.95)
    out = np.empty(n * 2, dtype=np.int16)
    out[0::2] = (L * 32767).astype(np.int16)
    out[1::2] = (R * 32767).astype(np.int16)
    with wave.open(saida, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(out.tobytes())
    return saida
