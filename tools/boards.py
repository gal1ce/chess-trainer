"""Paint the textured boards (marble, walnut, ash, jade) from noise. Nothing is copied from another site.

Each of the 64 squares is its own cut of stone or wood, as on a real inlaid board.
Run: python3 tools/boards.py  -> frontend/public/boards/{id}.webp and {id}-s.webp (needs numpy and Pillow)
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "frontend/public/boards"
S = 200            # pixels a square


def noise(rng, h, w, fy, fx):
    """smooth random field with fy × fx cells"""
    g = rng.random((fy + 3, fx + 3))
    y, x = np.linspace(0, fy, h, endpoint=False), np.linspace(0, fx, w, endpoint=False)
    yi, xi = y.astype(int), x.astype(int)
    sm = lambda t: t * t * t * (t * (t * 6 - 15) + 10)
    ty, tx = sm(y - yi)[:, None], sm(x - xi)[None]
    a, b = g[yi][:, xi], g[yi][:, xi + 1]
    c, d = g[yi + 1][:, xi], g[yi + 1][:, xi + 1]
    return (a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty


def fbm(rng, h, w, fy, fx, octaves=5, gain=0.5):
    out, amp, tot = 0, 1.0, 0
    for i in range(octaves):
        out = out + amp * noise(rng, h, w, max(1, int(fy * 2 ** i)), max(1, int(fx * 2 ** i)))
        tot += amp
        amp *= gain
    return out / tot


def warp(f, dy, dx, k):
    h, w = f.shape
    y, x = np.mgrid[0:h, 0:w]
    return f[np.clip(y + (dy - 0.5) * k, 0, h - 1).astype(int), np.clip(x + (dx - 0.5) * k, 0, w - 1).astype(int)]


def mix(a, b, t):
    return np.asarray(a, float) * (1 - t[..., None]) + np.asarray(b, float) * t[..., None]


def marble_light(rng, n):
    a = fbm(rng, n * 2, n * 2, 2, 3, 6)
    f = warp(a, fbm(rng, n * 2, n * 2, 2, 2), fbm(rng, n * 2, n * 2, 2, 2), n * 0.9)[n // 2:n // 2 + n, n // 2:n // 2 + n]
    v = warp(fbm(rng, n, n, 3, 2, 5), fbm(rng, n, n, 2, 2), fbm(rng, n, n, 2, 2), n * 0.5)
    vein = np.clip(1 - np.abs(v - 0.5) * 26, 0, 1) ** 2 * np.clip((fbm(rng, n, n, 2, 2, 3) - 0.44) * 5, 0, 1)
    img = mix((195, 185, 160), (217, 211, 187), np.clip((f - 0.32) * 2.7, 0, 1))
    return mix(img, (172, 158, 130), vein * 0.32) + (fbm(rng, n, n, 40, 40, 2)[..., None] - 0.5) * 5


def marble_dark(rng, n):
    a = fbm(rng, n * 2, n * 2, 3, 3, 7, 0.6)
    f = warp(a, fbm(rng, n * 2, n * 2, 3, 3), fbm(rng, n * 2, n * 2, 3, 3), n * 0.7)[n // 2:n // 2 + n, n // 2:n // 2 + n]
    v = warp(fbm(rng, n, n, 3, 3, 6), fbm(rng, n, n, 3, 3), fbm(rng, n, n, 3, 3), n * 0.5)
    vein = np.clip(1 - np.abs(v - 0.5) * 34, 0, 1) ** 2 * np.clip((fbm(rng, n, n, 2, 2, 3) - 0.46) * 5, 0, 1)
    img = mix((76, 71, 67), (112, 105, 99), np.clip((f - 0.3) * 2.5, 0, 1))
    return mix(img, (138, 130, 121), vein * 0.35) + (fbm(rng, n, n, 60, 60, 2)[..., None] - 0.5) * 11


def jade(rng, n):
    """green marble: deep clouds and thin pale veins"""
    a = fbm(rng, n * 2, n * 2, 3, 3, 7, 0.6)
    f = warp(a, fbm(rng, n * 2, n * 2, 3, 3), fbm(rng, n * 2, n * 2, 3, 3), n * 0.7)[n // 2:n // 2 + n, n // 2:n // 2 + n]
    v = warp(fbm(rng, n, n, 3, 3, 6), fbm(rng, n, n, 3, 3), fbm(rng, n, n, 3, 3), n * 0.6)
    vein = np.clip(1 - np.abs(v - 0.5) * 30, 0, 1) ** 2 * np.clip((fbm(rng, n, n, 2, 2, 3) - 0.42) * 5, 0, 1)
    img = mix((44, 82, 66), (88, 128, 104), np.clip((f - 0.3) * 2.5, 0, 1))
    return mix(img, (172, 196, 174), vein * 0.45) + (fbm(rng, n, n, 60, 60, 2)[..., None] - 0.5) * 9


def wood(light, dark, pore, contrast=1.0):
    def cut(rng, n):
        # rings of a log seen on a plank: distance to a far axis, bent by slow noise, running along the plank
        y, x = np.mgrid[0:n, 0:n] / n
        bend = fbm(rng, n, n, 1, 2, 3) * 0.5
        cx = rng.uniform(-0.6, 1.6)
        r = np.hypot((x - cx) * 1.0, (y - rng.uniform(-3, 4)) * 0.09) + bend * 0.32
        ring = 0.5 + 0.5 * np.sin(r * rng.uniform(34, 48))
        ring = ring ** 1.6
        fibre = fbm(rng, n, n, 3, 90, 3, 0.6)
        pores = np.clip((noise(rng, n, n, 16, 130) - 0.8) * 5, 0, 1)
        t = np.clip(0.5 + (ring - 0.5) * 0.45 * contrast + (fibre - 0.5) * 0.9 * contrast + rng.uniform(-0.12, 0.12), 0, 1)
        return mix(mix(light, dark, t), pore, pores * 0.4)
    return cut


BOARDS = {
    "marble": (marble_light, marble_dark, 7),
    "walnut": (wood((224, 189, 141), (201, 158, 106), (160, 116, 70)), wood((142, 92, 60), (103, 62, 38), (62, 35, 21)), 11),
    "ash": (wood((221, 211, 192), (199, 186, 163), (166, 150, 126), 0.8), wood((124, 116, 106), (95, 88, 80), (62, 56, 50), 0.8), 5),
    "jade": (marble_light, jade, 3),
}


def paint(light, dark, seed):
    img = np.zeros((8 * S, 8 * S, 3))
    for r in range(8):
        for f in range(8):
            rng = np.random.default_rng(seed * 1000 + r * 8 + f)
            q = (light if (r + f) % 2 == 0 else dark)(rng, S)
            q = q * (1 + rng.uniform(-0.03, 0.03))
            # the seam: each square falls off by a hair at its edge
            e = np.minimum.reduce(np.meshgrid(np.minimum(np.arange(S), np.arange(S)[::-1]), np.minimum(np.arange(S), np.arange(S)[::-1])))
            q = q * (1 - 0.07 * np.clip(1 - e / 2.0, 0, 1))[..., None]
            img[r * S:(r + 1) * S, f * S:(f + 1) * S] = q
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (light, dark, seed) in BOARDS.items():
        im = paint(light, dark, seed)
        im.save(OUT / f"{name}.webp", quality=84, method=6)
        im.crop((0, 0, 2 * S, 2 * S)).resize((160, 160), Image.LANCZOS).save(OUT / f"{name}-s.webp", quality=84, method=6)
        a = np.asarray(im, float)
        yy, xx = np.mgrid[0:8 * S, 0:8 * S] // S
        lit = (yy + xx) % 2 == 0
        hexa = lambda m: "#%02x%02x%02x" % tuple(int(v) for v in a[m].mean(0))
        print(name, (OUT / f"{name}.webp").stat().st_size // 1024, "KB, mean light", hexa(lit), "dark", hexa(~lit))
