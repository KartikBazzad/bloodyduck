#!/usr/bin/env python3
"""Turns the duck's outlines into rows for the `duck` table: one bar segment per column and part."""
import json, pathlib
STEP, TOP, RES = 1.5, 92, 0.25
def curve(p, n=16):
    out = []
    for i in range(len(p)):
        a, b, c, d = (p[(i + k) % len(p)] for k in (-1, 0, 1, 2))
        for t in (j / n for j in range(n)):
            out.append(tuple(.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1)))
    return out
def inside(poly, x, y):
    hit = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: hit = not hit
    return hit
def ell(cx, cy, rx, ry):
    import math
    return [(cx + rx * math.cos(a / 16 * math.pi), cy + ry * math.sin(a / 16 * math.pi)) for a in range(32)]
# Painted in this order; later parts cover earlier ones.
PARTS = [
    ("tail", curve([(20, 27), (13, 40), (5, 56), (3, 64), (8, 66), (14, 61), (20, 50), (28, 38), (30, 30)])),
    ("body", curve([(12, 28), (20, 37), (34, 40), (50, 39), (64, 40), (71, 46), (74, 54), (90, 52), (92, 44), (95, 32), (93, 18), (84, 7), (66, 2), (44, 1), (26, 5), (15, 14)])),
    ("wing", curve([(27, 27), (38, 33), (54, 33), (68, 27), (72, 19), (60, 14), (44, 13), (32, 18)])),
    ("cap", ell(85, 66, 14.5, 14)),
    ("cheek", curve([(81, 61), (86, 67), (93, 66), (98, 61), (97, 55), (90, 52), (83, 54)])),
    ("bill", curve([(97, 68), (102, 65), (108, 60), (115, 59), (118, 56), (115, 53), (106, 53), (98, 55), (96, 61)])),
    ("eye", ell(90, 71, 1.7, 1.7)),
]
rows, x, n = [], 0.0, 0
while x <= 120:
    runs, prev, start = [], None, 0
    for i in range(int(TOP / RES) + 1):
        y = i * RES
        here = next((name for name, poly in reversed(PARTS) if inside(poly, x + STEP / 2, y)), None)
        if here != prev:
            if prev: runs.append((n, prev, start, y))
            prev, start = here, y
    rows += [r for r in runs if r[3] - r[2] >= .5]
    x += STEP; n += 1
used = min(r[0] for r in rows)
rows = [(r[0] - used, *r[1:]) for r in rows]
pathlib.Path(__file__).resolve().parent.parent.joinpath("site/duck.js").write_text(
    "// Made by tools/duck.py: column, part, lowest point, highest point.\nexport const DUCK = " + json.dumps(rows).replace("], [", "],\n[") + ";\n")
print(len(rows), "rows", max(r[0] for r in rows) + 1, "columns")
