"""Generate the original "Pebble" piece set: chunky, rounded, softly shaded.

Each piece is a list of parts drawn back to front; every part shares one gradient
(in user space, so the shading runs across parts) and one outline.
Run: python3 tools/pebble.py  -> frontend/public/pieces/pebble/*.svg
"""
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "frontend/public/pieces/pebble"

COL = {
    "w": dict(stops=[("0", "#ffffff"), ("0.55", "#eef0f2"), ("1", "#c3c8cf")], line="#3c434c",
              detail="#3c434c", gloss=0.85, rim="#ffffff"),
    "b": dict(stops=[("0", "#77797d"), ("0.45", "#4a4c50"), ("1", "#26272a")], line="#141516",
              detail="#a9acb1", gloss=0.32, rim="#9da0a6"),
}
SW = 3.4   # outline width (viewBox 100)


def base(x0=22, x1=78, top=77, bot=90):
    w = x1 - x0
    return (f"M{x0+2},{bot} L{x1-2},{bot} Q{x1+1},{bot} {x1},{bot-4} "
            f"Q{x1-2},{top+1} {x1-w*0.16:.1f},{top} L{x0+w*0.16:.1f},{top} "
            f"Q{x0+2},{top+1} {x0},{bot-4} Q{x0-1},{bot} {x0+2},{bot} Z")


def rrect(x0, y0, x1, y1, r):
    return (f"M{x0+r},{y0} H{x1-r} Q{x1},{y0} {x1},{y0+r} V{y1-r} Q{x1},{y1} {x1-r},{y1} "
            f"H{x0+r} Q{x0},{y1} {x0},{y1-r} V{y0+r} Q{x0},{y0} {x0+r},{y0} Z")


def circle(cx, cy, r):
    return f"M{cx-r},{cy} a{r},{r} 0 1,0 {2*r},0 a{r},{r} 0 1,0 {-2*r},0 Z"


def ellipse(cx, cy, rx, ry):
    return f"M{cx-rx},{cy} a{rx},{ry} 0 1,0 {2*rx},0 a{rx},{ry} 0 1,0 {-2*rx},0 Z"


def flare(top_y, top_half, bot_y, bot_half, bulge=0.0):
    """a body that widens from a narrow neck to a wide foot, with concave sides"""
    l0, r0 = 50 - top_half, 50 + top_half
    l1, r1 = 50 - bot_half, 50 + bot_half
    my = top_y + (bot_y - top_y) * 0.62
    return (f"M{l0},{top_y} C{l0 - bulge},{my} {l1 + 6},{bot_y - 4} {l1},{bot_y} "
            f"L{r1},{bot_y} C{r1 - 6},{bot_y - 4} {r0 + bulge},{my} {r0},{top_y} Z")


# each part: (d, role) role = "fill" (shaded part) | "detail" (line only) | "gem"
PIECES = {
    "P": [
        (flare(53, 9.5, 79, 21), "fill"),
        (base(23, 77, 77, 90), "fill"),
        (circle(50, 34, 15), "fill"),
        (rrect(33.5, 48, 66.5, 56, 4), "fill"),
    ],
    "R": [
        ("M34,71 L36.5,40 L63.5,40 L66,71 Z", "fill"),
        ("M27,37 V17 Q27,14.5 29.5,14.5 H36.5 Q39,14.5 39,17 V22.5 H44.5 V17 Q44.5,14.5 47,14.5 H53 "
         "Q55.5,14.5 55.5,17 V22.5 H61 V17 Q61,14.5 63.5,14.5 H70.5 Q73,14.5 73,17 V37 Z", "fill"),
        (rrect(29.5, 34, 70.5, 42, 3), "fill"),
        (rrect(27.5, 68, 72.5, 78.5, 3.5), "fill"),
        (base(20, 80, 77, 90), "fill"),
    ],
    "B": [
        (flare(60, 8, 79, 19), "fill"),
        (base(24, 76, 77, 90), "fill"),
        ("M50,18 C63,27 69,39 65.5,49 Q62.5,57.5 50,57.5 Q37.5,57.5 34.5,49 C31,39 37,27 50,18 Z", "fill"),
        (circle(50, 14, 5.2), "fill"),
        (rrect(34.5, 56, 65.5, 63.5, 3.7), "fill"),
        ("M56.5,30 L47.5,42", "detail"),
    ],
    "Q": [
        (flare(64, 15, 79, 22, bulge=-1), "fill"),
        ("M29,62 L17.5,31 L32.5,44 L34,22.5 L44,40 L50,18 L56,40 L66,22.5 L67.5,44 L82.5,31 L71,62 Z", "fill"),
        (circle(17.5, 29, 5), "fill"),
        (circle(34, 20.5, 5), "fill"),
        (circle(50, 15.5, 5.3), "fill"),
        (circle(66, 20.5, 5), "fill"),
        (circle(82.5, 29, 5), "fill"),
        (rrect(28, 58, 72, 67, 4), "fill"),
        (base(20, 80, 77, 90), "fill"),
        ("M50,59.3 L53.8,62.5 L50,65.7 L46.2,62.5 Z", "gem"),
    ],
    "K": [
        (flare(64, 15, 79, 22, bulge=-1), "fill"),
        ("M45.5,6 Q45.5,5 46.5,5 H53.5 Q54.5,5 54.5,6 V12 H60.5 Q61.5,12 61.5,13 V19.5 Q61.5,20.5 60.5,20.5 "
         "H54.5 V31 H45.5 V20.5 H39.5 Q38.5,20.5 38.5,19.5 V13 Q38.5,12 39.5,12 H45.5 Z", "fill"),
        ("M29,61 C21,48 25,33.5 38,35.5 C42,30 47,29.5 50,33 C53,29.5 58,30 62,35.5 "
         "C75,33.5 79,48 71,61 Z", "fill"),
        (rrect(28, 58, 72, 67, 4), "fill"),
        (base(20, 80, 77, 90), "fill"),
        ("M50,59.3 L53.8,62.5 L50,65.7 L46.2,62.5 Z", "gem"),
    ],
    "N": [
        (base(21, 79, 77, 90), "fill"),
        ("M74,78 C77,62 76,44 67,31 C64,26 61.5,23 59,21 C60.5,16 60,12 58,9.5 C54.5,11.5 51,14.5 48.5,18.5 "
         "C42,19.5 36,24.5 31.5,31.5 C27,38 23.5,44 20.5,50 C18.5,55 20,59 24,61 "
         "C27.5,62.5 31,61 34.5,57.5 C38.5,55 43,54 48,51.5 C50.5,59 43,68 34,78 Z", "fill"),
        ("M57,24 C64,30 70,42 71.5,56", "detail"),
        ("M40,35.5 C42,33 45.5,33 47,35.2 C45.5,37 42,37.6 40,35.5 Z", "eye"),
        ("M25.5,53.5 a1.9,1.9 0 1,0 0.1,0", "eye"),
    ],
}


def svg(color: str, kind: str) -> str:
    c = COL[color]
    stops = "".join(f'<stop offset="{o}" stop-color="{s}"/>' for o, s in c["stops"])
    parts = []
    for d, role in PIECES[kind]:
        if role == "fill":
            parts.append(f'<path d="{d}" fill="url(#g)" stroke="{c["line"]}" stroke-width="{SW}" stroke-linejoin="round"/>')
        elif role == "detail":
            parts.append(f'<path d="{d}" fill="none" stroke="{c["detail"]}" stroke-width="{SW*0.75}" stroke-linecap="round"/>')
        elif role == "gem":
            parts.append(f'<path d="{d}" fill="{c["detail"]}" stroke="{c["line"]}" stroke-width="1.2" stroke-linejoin="round"/>')
        elif role == "eye":
            parts.append(f'<path d="{d}" fill="{c["line"] if color == "w" else c["detail"]}"/>')
    sil = "".join(f'<path d="{d}"/>' for d, role in PIECES[kind] if role == "fill")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        "<defs>"
        f'<linearGradient id="g" gradientUnits="userSpaceOnUse" x1="28" y1="14" x2="74" y2="92">{stops}</linearGradient>'
        f'<radialGradient id="h" gradientUnits="userSpaceOnUse" cx="38" cy="30" r="34">'
        f'<stop offset="0" stop-color="{c["rim"]}" stop-opacity="{c["gloss"]}"/>'
        f'<stop offset="1" stop-color="{c["rim"]}" stop-opacity="0"/></radialGradient>'
        f'<clipPath id="c">{sil}</clipPath>'
        '<filter id="s" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="0" dy="1.6" stdDeviation="1.4" flood-color="#000" flood-opacity="0.28"/></filter>'
        "</defs>"
        '<g transform="translate(50 91) scale(1.07) translate(-50 -91)">'
        f'<g filter="url(#s)">{"".join(parts)}</g>'
        f'<rect width="100" height="100" fill="url(#h)" clip-path="url(#c)" style="mix-blend-mode:soft-light"/>'
        "</g>"
        "</svg>"
    )


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for color in "wb":
        for kind in PIECES:
            (OUT / f"{color}{kind}.svg").write_text(svg(color, kind))
    print("wrote", OUT)
