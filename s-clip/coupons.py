"""A plate of test clips: the bar pocket's width against how far the tips curl.

Each is a whole clip rather than a slice, because the part is only 2 mm thick,
with its parameters engraved on a tag that snips off.

Usage:
    python coupons.py -o coupons.stl
"""

from __future__ import annotations

import argparse
from pathlib import Path

from build123d import Compound, Pos, export_stl

from clip import ClipParams, clip

# curl_deg with the flare that goes with it: 60 degrees would stick out past
# the arm at the smallest curl.
CURLS = [(35.0, 50.0), (45.0, 60.0), (55.0, 60.0)]
LARGE_DS = [6.0, 6.3]

COUPONS = [
    ClipParams(large_d=d, curl_deg=c, flare_deg=f, label=f"d{d:.1f} c{c:g} f{f:g}")
    for d in LARGE_DS
    for c, f in CURLS
]


def coupon_plate(coupons: list[ClipParams], cols: int = 3, spacing: float = 5.0) -> Compound:
    """The coupons in rows of cols, spacing apart."""
    parts = [clip(p) for p in coupons]
    boxes = [part.bounding_box() for part in parts]
    dx = max(b.size.X for b in boxes) + spacing
    dy = max(b.size.Y for b in boxes) + spacing
    return Compound(children=[
        Pos(i % cols * dx - b.min.X, -(i // cols) * dy - b.min.Y) * part
        for i, (part, b) in enumerate(zip(parts, boxes))
    ])


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("-o", "--output", type=Path, required=True, help=".stl path")
    out: Path = ap.parse_args(argv).output
    out.parent.mkdir(parents=True, exist_ok=True)
    export_stl(coupon_plate(COUPONS), str(out), tolerance=0.01, angular_tolerance=0.1)
    print(f"-> {out}")
    for p in COUPONS:
        print(f"{p.label}: {p.report()}")


if __name__ == "__main__":
    main()
