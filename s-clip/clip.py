"""A small flat S-shaped clip that hangs upright: two open pockets of
different widths, one above the other, whose tips curl in.

Each pocket is a ring stretched along the S's long axis, which is vertical in
use, into a stadium at least ``aspect`` times as deep as it is wide. The
stadiums meet end to end, overlapping by one wall, and a piece is removed from
each, starting at the junction, on opposite sides. What is left is one smooth
S-shaped stroke. Each free arm runs back along its pocket from the far end,
then curls ``curl_deg`` towards the pocket's middle, hooking over whatever
rests in the far end. The curl follows a circle of the pocket's own width, so
it clears a bar that fills the pocket.

The large pocket's tip then turns back out by ``flare_deg``, a ramp that a bar
pushes against to spring the arm aside. The flare leaves the throat as narrow
as the plain curl would.

The tip stops where the mouth, between it and the other pocket, is
``clearance`` wider than the pocket. Where the curl or flare needs more depth than
``aspect`` gives, the pocket is made deeper rather than the mouth narrower:
the mouth cannot flex open, while the arm can flex aside.

The profile lies in the XY plane with the junction at the origin and the long
axis on Y, large pocket up, and is extruded ``height`` up Z. Print it flat, as
drawn.

Usage:
    python clip.py -o clip.stl [--large_d 6.3] [--small_d 3] [--aspect 2] [--wall 2] [--count 10]
"""

from __future__ import annotations

import argparse
import math
from dataclasses import dataclass, fields
from pathlib import Path

from build123d import (
    CenterArc,
    Circle,
    Compound,
    FontStyle,
    Line,
    Part,
    Pos,
    Rectangle,
    Rot,
    Sketch,
    Text,
    export_stl,
    extrude,
    make_face,
)


@dataclass(frozen=True)
class ClipParams:
    """Every dimension of the clip, in millimetres and degrees."""

    # Inner widths of the two pockets: the diameters of their
    # rounded ends, across the long axis.
    large_d: float = 6.3
    small_d: float = 3.0
    # Width of the stroke, in the plane of the S.
    wall: float = 2.0
    # How far the profile is extruded.
    height: float = 2.0
    # Least depth of each pocket over its width, inside, along the long axis.
    aspect: float = 2.0
    # How far each arm's end turns in towards the pocket's middle.
    curl_deg: float = 35.0
    # How far the large pocket's tip turns out again, from the long axis, and
    # the centreline radius of that bend. 0 degrees leaves the tip unflared.
    flare_deg: float = 50.0
    flare_r: float = 2.0
    # How much wider than its pocket each mouth is.
    clearance: float = 0.3
    # ID for a coupon, one line per word, engraved in a tag that hangs off the
    # closed side of the large pocket by a neck narrow enough to snip.
    label: str = ""
    label_size: float = 3.5
    label_depth: float = 0.6

    # ----- derived -----
    @property
    def large_r(self) -> float:
        """Centreline radius of the large ring."""
        return (self.large_d + self.wall) / 2

    @property
    def small_r(self) -> float:
        """Centreline radius of the small ring."""
        return (self.small_d + self.wall) / 2

    def arm(self, r: float, flare: bool) -> tuple[float, float, float]:
        """The curled end of an arm: the angle it turns in, then the centre
        of its rounded tip, as the distance out from the pocket's middle and
        the distance towards the near end from the centre of the curl."""
        curl = math.radians(self.curl_deg)
        if not flare or self.flare_deg == 0:
            return curl, r * math.cos(curl), r * math.sin(curl)
        # turn in less than curl_deg, so that the flare's bend bottoms out
        # exactly where the plain curl's tip would be
        out, reach = math.radians(self.flare_deg), r + self.flare_r
        turn = math.acos((r * math.cos(curl) + self.flare_r) / reach)
        return (
            turn,
            reach * math.cos(turn) - self.flare_r * math.cos(out),
            reach * math.sin(turn) + self.flare_r * math.sin(out),
        )

    def tip(self, r: float, other_r: float, flare: bool) -> float:
        """Distance from the near end's centre back along the pocket to the
        centre of the rounded tip, which sets the mouth: the gap between the
        tip and the near end of the other pocket."""
        mouth = 2 * r - self.wall + self.clearance
        _, x, _ = self.arm(r, flare)
        return math.sqrt((mouth + other_r + self.wall) ** 2 - x**2) - other_r - r

    def straight(self, r: float, other_r: float, flare: bool) -> float:
        """Distance between the centres of a pocket's two ends."""
        _, _, drop = self.arm(r, flare)
        return max((2 * r - self.wall) * (self.aspect - 1), self.tip(r, other_r, flare) + drop)

    @property
    def large_straight(self) -> float:
        return self.straight(self.large_r, self.small_r, True)

    @property
    def small_straight(self) -> float:
        return self.straight(self.small_r, self.large_r, False)

    def throat(self, r: float) -> float:
        """Gap between the curled tip and the closed side of the pocket."""
        return 2 * r - self.wall - r * (1 - math.cos(math.radians(self.curl_deg)))

    @property
    def length(self) -> float:
        """Overall size along the long axis: both outer depths, less the
        shared wall."""
        return self.large_d + self.large_straight + self.small_d + self.small_straight + 3 * self.wall

    @property
    def width(self) -> float:
        """Overall size across the long axis."""
        return max(self.large_d, self.small_d) + 2 * self.wall

    def validate(self) -> None:
        if min(self.large_d, self.small_d, self.wall, self.height) <= 0:
            raise ValueError("large_d, small_d, wall and height must be positive")
        if self.clearance < 0:
            raise ValueError("clearance must not be negative")
        if self.aspect < 1:
            raise ValueError("aspect must be at least 1")
        if not 0 <= self.curl_deg < 90:
            raise ValueError("curl_deg must be at least 0 and under 90")
        if min(self.throat(self.large_r), self.throat(self.small_r)) <= 0:
            raise ValueError("a curled tip closes its pocket: reduce curl_deg or thin the wall")
        if self.flare_r <= self.wall / 2:
            raise ValueError("flare_r must be more than half the wall")
        if self.label and self.label_size <= 0:
            raise ValueError("label_size must be positive")
        if self.label and not 0 < self.label_depth < self.height:
            raise ValueError("label_depth must be positive and less than height")
        if not 0 <= self.flare_deg < 90:
            raise ValueError("flare_deg must be at least 0 and under 90")
        _, x, _ = self.arm(self.large_r, True)
        if x > self.large_r + 1e-9:
            raise ValueError("the flare sticks out past the arm: reduce flare_deg or flare_r, or raise curl_deg")
        if x * math.tan(math.radians(self.flare_deg)) > self.tip(self.large_r, self.small_r, True) + self.large_r + self.small_r:
            raise ValueError("the flare turns away from the mouth: reduce flare_deg")

    def report(self) -> str:
        return (
            f"S-clip {self.length:.2f} x {self.width:g}, {self.wall:g} wall x {self.height:g} high: "
            + ", ".join(
                f"{d:g} x {d + straight:.2f} pocket with a {d + self.clearance:g} mouth and a {self.throat(r):.2f} throat"
                for d, straight, r in [
                    (self.large_d, self.large_straight, self.large_r),
                    (self.small_d, self.small_straight, self.small_r),
                ]
            )
        )


def _arc(p: ClipParams, r: float, start: float, end: float) -> Sketch:
    """A sector of the ring of centreline radius r, centred on the origin."""
    inner, outer = r - p.wall / 2, r + p.wall / 2
    a, b = math.radians(start), math.radians(end)
    return make_face([
        CenterArc((0, 0), outer, start, end - start),
        Line((outer * math.cos(b), outer * math.sin(b)), (inner * math.cos(b), inner * math.sin(b))),
        CenterArc((0, 0), inner, start, end - start),
        Line((inner * math.cos(a), inner * math.sin(a)), (outer * math.cos(a), outer * math.sin(a))),
    ])


def _bar(p: ClipParams, x0: float, x1: float, y: float) -> Sketch:
    """A straight piece of the stroke along X, from x0 to x1."""
    return Pos((x0 + x1) / 2, y) * Rectangle(x1 - x0, p.wall)


def _hook(p: ClipParams, r: float, other_r: float, flare: bool) -> Sketch:
    """One pocket lying along -X: from the origin round a quarter of the near
    end, along the closed side, round the far end, back along the arm, in
    round the curl and, if flare, out again."""
    far = -r - p.straight(r, other_r, flare)
    turn, out, drop = p.arm(r, flare)
    tip = -r - p.tip(r, other_r, flare)
    bend = tip - drop   # centre of the curl's circle
    s = Pos(-r, 0) * _arc(p, r, 270, 360)
    s += _bar(p, far, -r, -r)
    s += Pos(far, 0) * _arc(p, r, 90, 270)
    if bend - far > 1e-6:
        s += _bar(p, far, bend, r)
    if turn > 1e-6:
        s += Pos(bend, 0) * _arc(p, r, 90 - math.degrees(turn), 90)
    if flare and p.flare_deg > 0:
        reach = r + p.flare_r
        s += Pos(bend + reach * math.sin(turn), reach * math.cos(turn)) * _arc(
            p, p.flare_r, 270 - math.degrees(turn), 270 + p.flare_deg
        )
    return s + Pos(tip, out) * Circle(p.wall / 2)


def profile(p: ClipParams) -> Sketch:
    """The S: the large hook, and the small one turned half a turn about the
    junction, stood upright with the large one on top."""
    p.validate()
    s = _hook(p, p.large_r, p.small_r, True)
    s += Rot(0, 0, 180) * _hook(p, p.small_r, p.large_r, False)
    return Sketch(list((Rot(0, 0, -90) * s).faces()))


def _tagged(p: ClipParams, body: Part) -> Part:
    """The clip with its ID tag, on the outside of the large pocket's straight
    closed side, where it does not touch the arm."""
    neck_l, neck_w, margin, pitch = 2.0, 1.2, 1.5, p.label_size * 1.15
    words = p.label.split()
    rows = [Text(w, font_size=p.label_size, font_style=FontStyle.BOLD) for w in words]
    w = max(t.bounding_box().size.X for t in rows) + 2 * margin
    h = pitch * len(rows) + 2 * margin
    side = -p.large_r - p.wall / 2
    mid = p.large_r + p.large_straight / 2
    x = side - neck_l - w / 2
    tag = Pos(x, mid) * Rectangle(w, h)
    # the neck runs into the wall and the tag so that it fuses with both
    neck = Pos(side - neck_l / 2, mid) * Rectangle(neck_l + p.wall, neck_w)
    body = body + extrude(Sketch(list((tag + neck).faces())), amount=p.height, dir=(0, 0, 1))
    for i, t in enumerate(rows):
        y = mid + pitch * ((len(rows) - 1) / 2 - i)
        c = t.bounding_box().center()
        body = body - Pos(x - c.X, y - c.Y, p.height) * extrude(t, amount=-p.label_depth)
    return body


def clip(p: ClipParams) -> Part:
    body = extrude(profile(p), amount=p.height, dir=(0, 0, 1))
    return _tagged(p, body) if p.label.split() else body


def plate(p: ClipParams, count: int, spacing: float = 4.0) -> Part | Compound:
    """count separate clips in a roughly square grid, spacing apart."""
    if count < 1:
        raise ValueError("count must be at least 1")
    one = clip(p)
    if count == 1:
        return one
    size = one.bounding_box().size
    dx, dy = size.X + spacing, size.Y + spacing
    cols = max(1, round(math.sqrt(count * dy / dx)))
    return Compound(children=[Pos(i % cols * dx, i // cols * dy) * one for i in range(count)])


def _cli() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("-o", "--output", type=Path, required=True, help=".stl, .step or .svg path")
    ap.add_argument("--count", type=int, default=1, help="clips on the plate (.stl and .step)")
    for f in fields(ClipParams):
        ap.add_argument(f"--{f.name}", type=type(f.default), default=f.default)
    return ap


def main(argv: list[str] | None = None) -> None:
    args = _cli().parse_args(argv)
    p = ClipParams(**{f.name: getattr(args, f.name) for f in fields(ClipParams)})
    out: Path = args.output
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.suffix == ".svg":
        from build123d import ExportSVG

        svg = ExportSVG(scale=10, margin=2, line_weight=0.4)
        svg.add_shape(profile(p))
        svg.write(str(out))
    elif out.suffix == ".step":
        from build123d import export_step

        export_step(plate(p, args.count), str(out))
    else:
        export_stl(plate(p, args.count), str(out), tolerance=0.01, angular_tolerance=0.1)
    print(f"-> {out}")
    print(p.report())


if __name__ == "__main__":
    main()
