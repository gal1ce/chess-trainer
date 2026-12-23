"""Mix the sound packs from recorded hits (Kenney "Impact Sounds" and "Interface Sounds", CC0) and struck or synthetic notes.

A piece set down is a short dry knock with a little click on top; a capture is the heavier hit of the piece
that lands followed by the one it knocks aside. The answers (right, wrong, hint, done) are notes of a
marimba, so they belong to the same wood instead of sounding like a computer.
Every pack has the same events and the same melodies; what differs is the material. All are brought to the loudness of the
wood pack, event by event, so changing the pack never changes the volume.
Run: python3 tools/sounds.py IMPACT_DIR INTERFACE_DIR  -> frontend/public/sounds/<pack>/*.ogg (needs numpy and ffmpeg;
the folders are the unpacked Kenney packs with Audio/ in them)
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent.parent / "frontend/public/sounds"
SR = 44100
PACK = Path(sys.argv[1]) / "Audio"
IFC = Path(sys.argv[2]) / "Audio"


def load(name, pack=PACK):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(pack / f"{name}.ogg"), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(float)


def band(x, lo=0, hi=SR):
    """gentle filter in the frequency domain (12 dB an octave outside the band)"""
    n = len(x) + 4096
    f = np.fft.rfftfreq(n, 1 / SR)
    g = np.ones_like(f)
    if lo:
        g *= (f / lo) ** 2 / np.sqrt(1 + (f / lo) ** 4)
    if hi < SR:
        g *= 1 / np.sqrt(1 + (f / hi) ** 4)
    return np.fft.irfft(np.fft.rfft(x, n) * g, n)[:len(x)]


def pitch(x, r):
    n = int(len(x) / r)
    return np.interp(np.arange(n) * r, np.arange(len(x)), x)


def fade(x, ms, tail=30):
    """let it ring for ms, then close it over tail ms"""
    n, t = int(ms * SR / 1000), int(tail * SR / 1000)
    y = np.zeros(n + t)
    y[:min(len(x), n + t)] = x[:n + t]
    y[n:] *= np.cos(np.linspace(0, np.pi / 2, t)) ** 2
    return y


def mix(*parts):
    """parts are (signal, start in ms, gain)"""
    n = max(int(at * SR / 1000) + len(x) for x, at, _ in parts)
    y = np.zeros(n)
    for x, at, g in parts:
        i = int(at * SR / 1000)
        y[i:i + len(x)] += x * g
    return y


def norm(x):
    return x / np.abs(x).max()


def marimba(f, ms=420, soft=0.5):
    """a rosewood bar: the note, its fourth harmonic and a tenth that dies at once, struck with a soft mallet"""
    t = np.arange(int(ms * SR / 1000)) / SR
    y = sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t / d) for k, a, d in
            [(1, 1, 0.13), (3.98, 0.2 * soft, 0.035), (9.9, 0.07 * soft, 0.012), (0.5, 0.08, 0.05)])
    y *= 1 - np.exp(-t / 0.0014)
    return fade(y, ms - 60, 60)


def knock(i, r=1.0, click=0.5, ms=105):
    """a piece set down on the board"""
    body = band(norm(pitch(load(f"impactWood_light_{i:03}"), r)), 130, 3200)
    top = band(norm(load(f"impactGeneric_light_{i:03}")), 900, 6500)
    return norm(mix((norm(body), 0, 1), (fade(norm(top), 14, 14), 0, click)))[:int((ms + 40) * SR / 1000)] * 1.0


def thud(i, r=1.0):
    return fade(band(norm(pitch(load(f"impactWood_medium_{i:03}"), r)), 110, 2600), 120, 45)


def tone(f, ms, partials, attack=1.4):
    """a struck note: partials are (multiple of f, strength, seconds until it has died away to a third)"""
    t = np.arange(int(ms * SR / 1000)) / SR
    y = sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t / d) for k, a, d in partials)
    return fade(y * (1 - np.exp(-t / (attack / 1000))), ms - 60, 60)


def kalimba(f, ms, soft=0.5):
    return tone(f, ms, [(1, 1, 0.16), (2, 0.12, 0.07), (5.4, 0.03, 0.01)], 5)


def vibes(f, ms, soft=0.5):
    return tone(f, ms, [(1, 1, 0.3), (4, 0.16, 0.12), (9.2, 0.05, 0.02)], 1.2)


def bell(f, ms, soft=0.5):
    return tone(f * 2, ms, [(1, 1, 0.22), (2.76, 0.3, 0.1), (5.4, 0.12, 0.04)], 0.8)


def pluck(f, ms, soft=0.5):
    return tone(f, ms, [(k, 1 / k ** 1.6, 0.12 / k ** 0.5) for k in range(1, 9)], 0.8)


def chip(f, ms, soft=0.5, to=None):
    """a pulse wave of an old game machine; its pitch can slide"""
    n = int(ms * SR / 1000)
    ph = np.cumsum(np.geomspace(f, to or f, n)) / SR
    y = np.where(ph % 1 < 0.25, 1.0, -1.0) * np.exp(-np.arange(n) / SR / 0.09)
    return band(fade(y, ms - 20, 20), 120, 5200)


def noise(ms, lo, hi, seed):
    n = int(ms * SR / 1000)
    return norm(band(np.random.default_rng(seed).standard_normal(n) * np.exp(-np.arange(n) / SR / (ms / 3000)), lo, hi))


def hit(name, r=1.0, lo=100, hi=6000, ms=110, tail=45):
    return norm(fade(band(norm(pitch(load(name), r)), lo, hi), ms, tail))


def key(i, r=1.0):
    return norm(fade(band(norm(pitch(load(f"switch_{i:03}", IFC), r)), 120, 7000), 80, 40))


def loudness(x):
    """level of the loudest 40 ms; the ear hears little below 250 Hz"""
    y = band(np.concatenate([x, np.zeros(2000)]), 250, 9000)
    w = int(0.04 * SR)
    return np.sqrt(np.max(np.convolve(y ** 2, np.ones(w) / w, "valid")))


# what a pack is made of: a piece set down, a piece taken, and the notes it answers with
PACKS = {
    "wood": (lambda i: fade(knock(i, 1.06 + 0.02 * (i % 2)), 100, 40),
             lambda i: mix((thud(i, 1.12), 0, 1), (knock(i, 1.3, 0.55), 26, 0.55)), marimba),
    "felt": (lambda i: hit(f"impactSoft_medium_{i:03}", 1.25, 90, 1500, 90, 60),
             lambda i: mix((hit(f"impactSoft_heavy_{i:03}", 1.3, 80, 1300, 110, 60), 0, 1), (hit(f"impactSoft_medium_{i:03}", 1.6, 120, 2200, 70), 40, 0.6)), kalimba),
    "stone": (lambda i: hit(f"impactPlate_light_{i:03}", 0.86, 260, 5200, 70, 60),
              lambda i: mix((hit(f"impactMining_{i:03}", 1.35, 160, 4200, 110, 60), 0, 1), (hit(f"impactPlate_light_{i:03}", 1.05, 400, 6500, 60), 30, 0.5)), vibes),
    "glass": (lambda i: hit(f"impactGlass_light_{i:03}", 1.0, 500, 8000, 90, 70),
              lambda i: mix((hit(f"impactGlass_medium_{i:03}", 1.05, 300, 7500, 130, 80), 0, 1), (hit(f"impactGlass_light_{i:03}", 1.25, 700, 9000, 80), 34, 0.5)), bell),
    "keys": (lambda i: key(i + 1), lambda i: mix((key(i + 1, 0.8), 0, 1), (key(i + 2, 1.15), 46, 0.8)), pluck),
    "arcade": (lambda i: chip((196, 208, 185, 220)[i], 70, to=150),
               lambda i: mix((chip(392 - 20 * i, 120, to=98), 0, 1), (noise(90, 500, 6000, i), 0, 0.7)), chip),
}


def events(move, capture, note):
    N = {k: 440 * 2 ** (n / 12) for k, n in dict(A3=-12, C4=-9, E4=-5, G4=-2, A4=0, C5=3, D5=5, E5=7, G5=10, C6=15, D6=17, E6=19, G6=22).items()}
    out = {f"move{i}": (move(i), 0.72) for i in range(4)} | {f"capture{i}": (capture(i), 0.86) for i in range(3)}
    return out | {
        "castle": (mix((move(0), 0, 1), (move(2), 120, 0.85)), 0.74),
        "check": (mix((move(1), 0, 1), (note(N["E5"], 260), 12, 0.42)), 0.78),
        "promote": (mix((move(3), 0, 1), (note(N["C5"], 260), 40, 0.4), (note(N["G5"], 340), 130, 0.45)), 0.78),
        "correct": (mix((note(N["G4"], 300), 0, 0.8), (note(N["C5"], 460), 95, 1)), 0.5),
        "wrong": (mix((note(N["C4"], 200, 0.2), 0, 1), (note(N["A3"], 300, 0.2), 115, 0.95)), 0.46),
        "low": (mix((note(N["A4"], 130, 0.2), 0, 1), (note(N["A4"], 130, 0.2), 150, 1), (note(N["A4"], 160, 0.2), 300, 1)), 0.44),
        "hint": (note(N["D5"], 300), 0.32),
        "talk": (mix((note(N["E5"], 120, 0.3), 0, 0.7), (note(N["G5"], 200, 0.3), 85, 1)), 0.34),      # a bot says something
        "done": (mix(*[(note(N[k], 520), t, 0.9) for k, t in (("C4", 0), ("E4", 105), ("G4", 210), ("C5", 330))], (note(N["G5"], 560), 330, 0.35)), 0.55),
        # a run upwards that opens into a ringing chord, and its last note again as the sign snaps shut (1.1 s, see Sign.svelte)
        "brilliant": (mix(*[(note(N[k], ms), t, g) for k, t, ms, g in (("G4", 0, 260, 0.55), ("C5", 62, 300, 0.65), ("E5", 124, 340, 0.75), ("G5", 186, 420, 0.85),
                                                                       ("C6", 262, 820, 1), ("E6", 274, 760, 0.5), ("G6", 1040, 420, 0.3))],
                          *[(tone(N["G6"] * 2 ** (k / 12), 170, [(1, 1, 0.05), (2.01, 0.25, 0.03)], 3), 330 + 58 * i, 0.09 * 0.86 ** i) for i, k in enumerate((0, 5, 9, 12, 17, 12, 21))]), 0.6),
        "great": (mix((note(N["G4"], 220), 0, 0.55), (note(N["D5"], 280), 75, 0.75), (note(N["G5"], 560), 150, 1), (note(N["D6"], 460), 158, 0.3)), 0.52),
        "tick": (fade(pitch(move(3), 1.4), 50, 25), 0.34),
    }


def write(path, x):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f64le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "libvorbis", "-q:a", "6",
                    "-map_metadata", "-1", str(path)], input=x.astype("<f8").tobytes(), check=True)


if __name__ == "__main__":
    goal, only = {}, sys.argv[3:]        # names of events after the folders: only those are written
    for pack, parts in PACKS.items():
        (OUT / pack).mkdir(parents=True, exist_ok=True)
        for name, (x, peak) in events(*parts).items():
            x = norm(fade(x, len(x) * 1000 / SR - 12, 12)) * peak
            if pack == "wood":
                goal[name] = loudness(x)
            else:
                # as loud as wood, but never clipped
                x *= min(goal[name] / loudness(x), 0.93 / np.abs(x).max())
            print(f"{pack:7}{name:9}{len(x) * 1000 // SR:5} ms  peak {np.abs(x).max():.2f}  loudness {loudness(x) / goal[name]:.2f} of wood")
            if not only or name in only:
                write(OUT / pack / f"{name}.ogg", x)
