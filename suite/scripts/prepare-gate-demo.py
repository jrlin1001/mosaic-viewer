"""Prepare plotting coordinates for the public Exemplar-001 CD45 / FOXP3 example.

Run with Python 3.9+ and the path to mosaic-report v2.5.0 demo/Exemplar-001.csv.
Gate convention follows Mosaic Data v1.3.1 src/gate-math.js and tests/focus_ui.py.
Only coordinate pairs are retained. There are no identifiers in the output.
"""
import csv
import json
import math
from pathlib import Path
import sys

with open(sys.argv[1], encoding="utf-8-sig", newline="") as handle:
    rows = [(float(r["CD45"]), float(r["FOXP3"])) for r in csv.DictReader(handle)]
assert len(rows) == 10991
xcut, ycut = math.exp(6.964), math.exp(5.445)
points = [(math.log(x + 5), math.log(y + 5)) for x, y in rows]
xline, yline = math.log(xcut + 5), math.log(ycut + 5)
# Only FOXP3 has a sparse lower tail on this slide. The fitted limit takes
# the first 0.5% order statistic and leaves an 8% margin below it.
ys = sorted(y for x, y in points)
q = ys[math.ceil(len(rows) * .005) - 1]
assert sum(y <= ys[0] + .35 * (ys[-1] - ys[0]) for y in ys) < .005 * len(rows)
low = q - .08 * (ys[-1] - q)
assert sum(y < low for y in ys) == 36
published = [0, 0, 0, 0]
coords = []
for (x, y), (a, b) in zip(rows, points):
    # Keep compact scaled integers, checking that rounding is lossless for
    # all gate memberships and visibility decisions in this display.
    u, v = round(a * 1000000), round(b * 1000000)
    assert (x > xcut, y > ycut, b < low) == (u > xline * 1e6, v > yline * 1e6, v < low * 1e6)
    published[(x > xcut) + 2 * (y > ycut)] += 1
    coords.extend([u, v])
assert published == [129, 10, 6885, 3967]
out = Path(__file__).resolve().parents[1] / "assets" / "exemplar-gates.json"
out.write_text(json.dumps(dict(divisor=1000000, xGate=xline, yGate=yline, fitMin=low,
                               coordinates=coords), separators=(',', ':')) + '\n')
print(f"Checked {len(rows)} CD45 and FOXP3 pairs. Quadrants {published}. Fit minimum {low}.")
