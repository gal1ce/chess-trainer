"""Generate the original "Anvil" piece set: turned, weighty pieces in the classic diagram silhouette.

Every part is shaded as if it came off a lathe (one light from the left, a darker right side, a little
light coming back at the edge), sits on a two-step plinth and carries a bold dark outline.
Run: python3 tools/anvil.py  -> frontend/public/pieces/anvil/*.svg
"""
import sys
from pathlib import Path

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "frontend/public/pieces/anvil"
SW = 2.4   # outline (viewBox 100)
COL = {
    "w": dict(line="#20242b", fine="#59626f", glow="#ffffff", glow_o=0.9, shade="#5f6a78", shade_o=0.2,
              turn=[(0, "#d3d9e0"), (0.16, "#fdfdfe"), (0.44, "#f9fafb"), (0.72, "#dfe4ea"), (0.93, "#b0bac6"), (1, "#c6ced8")],
              ball=[(0, "#ffffff"), (0.45, "#f1f4f8"), (0.85, "#bcc7d3"), (1, "#a4b1c0")]),
    "b": dict(line="#08090a", fine="#8d9298", glow="#c9ced4", glow_o=0.42, shade="#000000", shade_o=0.5,
              turn=[(0, "#2c2e31"), (0.17, "#6a6e74"), (0.34, "#4a4d51"), (0.66, "#2d2f32"), (0.92, "#17181a"), (1, "#2c2e31")],
              ball=[(0, "#8d9299"), (0.35, "#505357"), (0.8, "#26282a"), (1, "#17181a")]),
}


def turned(start, segs):
    """a shape symmetric around x=50, given its right side from top to bottom as cubic segments"""
    pts, d = [start], f"M{start[0]},{start[1]}"
    for a, b, c in segs:
        d += f" C{a[0]},{a[1]} {b[0]},{b[1]} {c[0]},{c[1]}"
        pts += [a, b, c]
    m = [(round(100 - x, 2), y) for x, y in reversed(pts)]
    d += f" L{m[0][0]},{m[0][1]}"
    for i in range(1, len(m), 3):
        d += " C" + " ".join(f"{x},{y}" for x, y in m[i:i + 3])
    return d + " Z"


def bar(top, bot, half, r):
    x0, x1 = 50 - half, 50 + half
    return (f"M{x0+r},{top} H{x1-r} Q{x1},{top} {x1},{top+r} V{bot-r} Q{x1},{bot} {x1-r},{bot} "
            f"H{x0+r} Q{x0},{bot} {x0},{bot-r} V{top+r} Q{x0},{top} {x0+r},{top} Z")


def ball(x, y, r):
    return f"M{x-r},{y} a{r},{r} 0 1,0 {2*r},0 a{r},{r} 0 1,0 {-2*r},0 Z"


def plinth(half=29):
    """the two-step foot all pieces share"""
    return [(turned((50 + half - 7, 77), [((50 + half - 4, 78), (50 + half - 3, 80), (50 + half - 3, 84))]), "t"),
            (bar(83, 92.5, half, 3.2), "t")]


def neck(top, half_top, half_bot, bot=78):
    """the body between collar and foot: narrow above, sweeping out below"""
    h = bot - top
    return turned((50 + half_top, top), [((50 + half_top + 0.5, top + h * 0.5), (50 + half_bot - 9, bot - h * 0.2), (50 + half_bot, bot))])


# role: t turned part, b ball, o plain part with the turned shading, l drawn line, f fine line, e dark mark
P = {
    "P": plinth(26) + [(neck(47, 8, 17.5), "t"), (ball(50, 29.5, 13.8), "b"), (bar(43, 49.5, 14.5, 3), "t")],
    "R": [(turned((63.5, 40), [((64, 54), (65, 66), (68, 78))]), "t")] + plinth(29) + [
        ("M27,34 V17.5 Q27,15 29.5,15 H36 Q38.5,15 38.5,17.5 V22 H44 V17.5 Q44,15 46.5,15 H53.5 Q56,15 56,17.5 V22 H61.5 V17.5 "
         "Q61.5,15 64,15 H70.5 Q73,15 73,17.5 V34 Q73,37 70,37 H30 Q27,37 27,34 Z", "t"),
        (bar(36, 43, 18.5, 3), "t"),
        ("M36,52 H64 M35.2,60.5 H64.8 M34.2,69 H65.8 M45,43.5 V52 M56,43.5 V52 M50,52 V60.5 M40,52 V60.5 M60.5,52 V60.5 M45,60.5 V69 M56,60.5 V69", "f"),
    ],
    "B": [(neck(60, 8, 18), "t")] + plinth(28) + [
        (turned((50, 18), [((59, 25), (67.5, 34), (67.5, 45)), ((67.5, 51), (64, 55), (60, 58))]), "t"),
        (ball(50, 14.5, 5), "b"), (bar(56, 63, 15, 3), "t"), ("M58.5,27.5 L50,39.5", "cut")],
    "Q": [(neck(63, 13, 21), "t")] + plinth(30) + [
        ("M31,61 L18,33.5 L32.8,44.5 L35,25.5 L45,41.5 L50,21.5 L55,41.5 L65,25.5 L67.2,44.5 L82,33.5 L69,61 Z", "t"),
        (ball(17.2, 31, 5), "b"), (ball(34.4, 22.5, 5), "b"), (ball(50, 17.8, 5.4), "b"), (ball(65.6, 22.5, 5), "b"), (ball(82.8, 31, 5), "b"),
        (bar(58.5, 66.5, 21.5, 3.2), "t"), ("M34.5,53 Q50,49.2 65.5,53", "f"),
    ],
    "K": [(neck(63, 13, 21), "t")] + plinth(30) + [
        ("M46.7,8.5 Q46.7,6.5 48.5,6.5 H51.5 Q53.3,6.5 53.3,8.5 V13 H58 Q60,13 60,15 V17.6 Q60,19.6 58,19.6 H53.3 V31 H46.7 V19.6 H42 "
         "Q40,19.6 40,17.6 V15 Q40,13 42,13 H46.7 Z", "t"),
        ("M50,60 C45,49 42,42 42.5,37 C36,28.5 21,31.5 19.5,43.5 C18.6,50.5 24,56 30.5,61 H50 Z", "t"),
        ("M50,60 C55,49 58,42 57.5,37 C64,28.5 79,31.5 80.5,43.5 C81.4,50.5 76,56 69.5,61 H50 Z", "t"),
        ("M50,27.5 C55,30.5 58,34 58,38.5 C58,45 53.5,51.5 50,57.5 C46.5,51.5 42,45 42,38.5 C42,34 45,30.5 50,27.5 Z", "t"),
        (bar(58.5, 66.5, 21.5, 3.2), "t"),
    ],
    "N": plinth(29) + [
        # head and neck, facing left
        ("M31.5,79 C32.5,69 37,63.5 43,58 C47,54.3 48.6,51.6 48.8,48.8 C44.5,52.3 39.5,52.8 35.2,54 C32.6,57.4 28.6,60 25.2,58.6 "
         "C21,57 18,52.4 18.8,48.4 C19.6,44.6 24.4,40.4 27,35.6 C28.8,32.2 29.4,28.6 33,24.8 C35.6,22 38.6,20.4 41,19.2 "
         "C41.2,14.4 43.4,10.6 46.2,7.8 C49,10.2 51.4,13 52.6,16.6 C66,18.6 75.6,30 77,46 C78,58 75.4,69 74.6,79 Z", "h"),
        ("M52.6,16.6 C49,17.2 45,18 41,19.2", "f"),
        ("M56.5,23.5 C65.5,28.5 70,38.5 70,50 C70,60 68.4,69 67.4,77", "f"),
        ("M48.8,48.8 C51.2,46.4 52.2,43.4 51.6,40.2", "l"),
        ("M34.2,33.6 C36.4,30 40.4,29.4 43,31.4 C41,34.4 37.4,35.4 34.2,33.6 Z", "e"),
        ("M23.2,48.2 C24.2,46.8 25.8,46.8 26.4,48 C25.6,49.6 24.2,49.8 23.2,48.2 Z", "e"),
        ("M23.8,54.4 C26.4,54.6 28.6,53.6 30.4,51.8", "f"),
    ],
}


def svg(color, kind):
    c = COL[color]
    st = lambda stops: "".join(f'<stop offset="{o}" stop-color="{s}"/>' for o, s in stops)
    body, sil = [], []
    for d, role in P[kind]:
        if role in "tbh":
            fill = {"t": "url(#t)", "b": "url(#b)", "h": "url(#h)"}[role]
            body.append(f'<path d="{d}" fill="{fill}" stroke="{c["line"]}" stroke-width="{SW}" stroke-linejoin="round"/>')
            sil.append(f'<path d="{d}"/>')
        elif role == "l":
            body.append(f'<path d="{d}" fill="none" stroke="{c["line"] if color == "w" else c["fine"]}" stroke-width="{SW*0.85:.2f}" stroke-linecap="round"/>')
        elif role == "f":
            body.append(f'<path d="{d}" fill="none" stroke="{c["fine"]}" stroke-width="1.5" stroke-linecap="round" opacity="0.85"/>')
        elif role == "cut":
            body.append(f'<path d="{d}" fill="none" stroke="{c["line"] if color == "w" else c["fine"]}" stroke-width="{SW}" stroke-linecap="round"/>')
        elif role == "e":
            body.append(f'<path d="{d}" fill="{c["line"] if color == "w" else "#e4e7ea"}"/>')
    # the whole piece gets darker towards the foot, so it stands on the square instead of lying on it
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><defs>'
        f'<linearGradient id="t">{st(c["turn"])}</linearGradient>'
        f'<linearGradient id="h" x1="0" y1="0.1" x2="1" y2="0.45">{st(c["turn"])}</linearGradient>'
        f'<radialGradient id="b" cx="0.36" cy="0.32" r="0.72">{st(c["ball"])}</radialGradient>'
        f'<linearGradient id="v" gradientUnits="userSpaceOnUse" x1="0" y1="30" x2="0" y2="93"><stop offset="0" stop-color="{c["shade"]}" stop-opacity="0"/>'
        f'<stop offset="1" stop-color="{c["shade"]}" stop-opacity="{c["shade_o"]}"/></linearGradient>'
        f'<clipPath id="c">{"".join(sil)}</clipPath></defs>'
        '<g transform="translate(50 92.5) scale(1.05) translate(-50 -91.5)">'
        f'{"".join(body)}'
        f'<rect y="28" width="100" height="65" fill="url(#v)" clip-path="url(#c)"/></g></svg>')


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for color in "wb":
        for kind in P:
            (OUT / f"{color}{kind}.svg").write_text(svg(color, kind))
    print("wrote", OUT)
