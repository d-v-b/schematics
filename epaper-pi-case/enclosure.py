#!/usr/bin/env python3
"""Parametric 3D-printable case for a Raspberry Pi Zero WH with a
Waveshare 3.7" e-Paper HAT (480x280) stacked on it.

Parts (written to stl/, or the folder given with --out):
    front.stl   bezel with the screen window; print face down
    back.stl    back shell; print with its back on the bed
    foot.stl    desk foot; print two (or skip them and hang the case on a wall)

Run:
    pixi run case        # STLs + fit check
    pixi run preview     # also redraw preview.png

Besides the STLs it runs a fit check: dummy boards,
socket, SD card and a micro-USB plug are placed where they sit in the
assembled case, and every overlap with the case is reported.

Hardware: 4x M2.5 x 10 mm screws (self-tapping into the plastic), driven from
the back. No supports needed.

Coordinates (mm), looking at the screen: x to the right with x=0 at the HAT's
ribbon-cable edge, y up with y=0 at the HAT edge away from the 40-pin socket,
z away from the viewer with z=0 at the case's front face.

That frame is left-handed: in a slicer (right-handed), a part modelled in it
comes out as its mirror image. print_pose() mirrors the front and back in x
before they are written, so the printed parts are the right way round.
"""

from __future__ import annotations

import argparse
import itertools
import math
import struct
import sys
from pathlib import Path

import numpy as np
from manifold3d import CrossSection, JoinType, Manifold

HERE = Path(__file__).resolve().parent
SEG = 48  # segments per circle

# ---------------------------------------------------------------- hardware
# Waveshare 3.7" e-Paper HAT: outline and visible area from Waveshare's spec and
# dimension drawing; the visible area's offsets and the socket position were
# measured from Waveshare's drawing and back-of-board photo (about +-0.5 mm).
HAT_W, HAT_H = 96.5, 58.0
HAT_PCB_T = 1.6               # assumed standard PCB
PANEL_STACK = 1.0             # glass (0.78 per spec) + tape in front of the PCB. MEASURE:
                              # glass front to PCB back should be PANEL_STACK + HAT_PCB_T
ACTIVE = (10.07, 5.07, 81.12, 47.32)   # visible pixels: x, y, w, h
GLASS = (1.6, 1.55, 93.3, 54.9)        # raw panel glass: x, y, w, h (position approximate)
HDR_CX, HDR_CY = 36.9, HAT_H - 4.2     # 40-pin socket centre on the HAT's back
# Measured on the assembled hardware with calipers: the HAT from its glass front to
# the end of its 40-pin socket, and the whole stack from the glass to the tips of the
# Pi's header pins. (The Pi itself measures 11.6 mm pin tip to pin tip, which agrees.)
HAT_DEPTH = 16.7
STACK_DEPTH = 22.4
SOCKET_H = HAT_DEPTH - PANEL_STACK - HAT_PCB_T   # female socket height: a tall one, ~14.1
PIN_PLASTIC = 2.5             # plastic spacer of the Pi's male header
PH_CONN = (27.2, 0.0, 20.5, 6.0, 6.0)  # unused 8-pin connector on the HAT back: x, y, w, h, height

# Raspberry Pi Zero WH, from the official mechanical drawing.
PI_W, PI_H, PI_R = 65.0, 30.0, 3.0
PI_HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 26.5), (61.5, 26.5)]
PI_HDR = (32.5, 26.5)         # header centre (x from the SD-card end, y from the port edge)
PI_PWR_X = 54.0               # micro-USB power socket centre along the port edge
PI_TOP_PARTS = 3.0            # tallest part on top (the micro-USB sockets)
PI_T = 1.4
PI_BOTTOM_PARTS = 2.0         # header pin tails underneath (measured)

# Where the Pi ends up: hanging from the HAT's socket, facing the same way.
PI_X0 = HDR_CX - PI_HDR[0]
PI_Y0 = HDR_CY - PI_HDR[1]
PWR_X = PI_X0 + PI_PWR_X

# ------------------------------------------------------------------- case
CLR = 0.3                 # clearance around the HAT in its pocket
FPC_CLR = 0.3             # a little extra at x=0, where the flex wraps round (inside the board outline)
MARGIN = 6.1              # case outline beyond the pocket
SIDE_WALL = 2.0           # back shell side walls
FRONT_T = 2.0             # bezel thickness in front of the glass
BACK_T = 2.0
REAR_CLR = 6.0            # air behind the Pi; the keyhole bosses sit in it
WINDOW_MARGINS = (1.4, 1.0, 1.0, 1.0)  # window beyond the visible area: left, right, bottom, top
                          # (left is bigger: the HAT has more play towards x=0)
CHAMFER = 1.0             # 45-degree chamfer on the window's front edge
SCREW_INSET = 1.9         # screw centre sits this far outside the pocket corner, both axes
PILOT_D = 2.0             # M2.5 self-tapping into plastic
PILOT_DEPTH = 4.0
CLEAR_D = 2.9
HEAD_D = 5.6              # screw-head pocket: M2.5 pan head; needs a slim, long driver (<4.5 mm shaft) or hex key
SCREW_GRIP = 6.5          # back-shell material under the screw head
SCREW_L = 10.0
COLUMN_R = 4.5
CORNER_R = MARGIN - SCREW_INSET   # outer rounding concentric with the screws
MIN_WALL = 1.0            # fit check: plastic left around every screw hole
PAD = 3.5                 # corner pads cover this much of the HAT's back corners
PAD_LEFT = 2.5            # ...less on the left, where the Pi comes close
PAD_INSET = 0.1           # ...and this far inside the board edge at its furthest slide
PAD_GAP = 0.4             # air between pad and HAT; a 1 mm foam square on each pad fills it.
PAD_MIN_GAP = 0.2         # fit check: the gap may shrink (thicker HAT) but never below this
                          # Never zero: the pads press through the board onto the glass corners.
REST_R, REST_GAP = 1.5, 1.5   # posts behind the Pi's mounting holes (stay on the 6 mm pad ring); only touch if pushed
COG = (-1.0, 15.0, 7.5, 43.0)  # panel driver chip + flex on the glass ledge: x0, y0, x1, y1
COG_RECESS = 0.8          # bezel relief over it, so the bezel never presses the chip
CABLE_W = 14.0            # power-cable notch in the bottom wall
CABLE_TOP_CLR = 1.5       # notch extends this far behind the plug
PLUG_W, PLUG_T = 11.0, 7.0      # micro-USB plug overmould (typical)
CABLE_BEND = 15.0         # room below the case for the cable to curve away (fit check)
KEY_HEAD_D, KEY_SLOT_W, KEY_TRAVEL = 8.5, 4.2, 9.0
KEY_Y, KEY_DX = 36.0, 28.0      # keyholes: entry height (hangs at KEY_Y + KEY_TRAVEL, above
                                # the centre of mass), and offset either side of centre
KEY_BOSS_T, KEY_HEAD_T = 5.0, 3.8   # boss depth; head channel depth
# Wall screws the keyholes accept (checked, and printed for the README): pan heads up to
# this diameter and height, set with the head's underside this far off the wall.
WALL_SCREW_HEAD = (7.5, 2.6)
WALL_SCREW_UNDER = (2.2, 2.7)
KEY_PLAY = 0.5                      # head-to-channel play
FOOT_W, FOOT_H, FOOT_TILT, FOOT_FIT = 14.0, 30.0, 15.0, 0.4
FOOT_FRONT, FOOT_REAR = 10.0, 11.1   # foot length added in front of and behind the slot (the slot tilts, so the wall behind it is 7.8-12.2 mm)
FOOT_FLOOR = 22.0         # slot floor height at the front: lifts the case so the cable can bend
FOOT_INBOARD = 8.0        # feet sit this far in from the case ends, clear of the rounded corners
# Fit-check tolerances, from how the positions were measured.
PI_TOL, PI_Z_TOL = 0.5, 0.5   # Pi position (socket measured from a photo; depth by calipers)
# Plausible ranges for derived heights that nobody measured directly. A value outside
# its range means the measurements above don't fit together: re-measure, don't adjust.
PLAUSIBLE = {"socket height": (8.0, 15.0),       # 2.54 mm female headers come 8.5-14 mm tall
             "socket-to-header gap": (-0.3, 1.5),  # header plastic short of the socket top
             "Pi pin tails": (1.0, 3.0)}
ACTIVE_TOL = 0.35             # visible-area offsets (Waveshare drawing ~1% off scale)
HAT_Z_TOL = 0.2               # HAT thickness (PANEL_STACK is an estimate until measured)
REQ_CLR = 0.1                 # minimum air between any part and the case

# ------------------------------------------------------------ z levels
SPLIT_Z = FRONT_T + PANEL_STACK + HAT_PCB_T     # HAT PCB back = front/back joint
PI_TOP_Z = FRONT_T + STACK_DEPTH - PI_BOTTOM_PARTS - PI_T   # from the measured stack
SEAT_GAP = PI_TOP_Z - PIN_PLASTIC - (SPLIT_Z + SOCKET_H)     # ~-0.2: fully seated, within caliper error
PI_BOT_Z = PI_TOP_Z + PI_T
BACK_IN_Z = PI_BOT_Z + PI_BOTTOM_PARTS + REAR_CLR
DEPTH = BACK_IN_Z + BACK_T
FOOT_L = FOOT_FRONT + DEPTH + FOOT_FIT + FOOT_REAR
PLUG_Z = PI_TOP_Z - PI_TOP_PARTS / 2           # plug centre

POCKET = (-CLR - FPC_CLR, -CLR, HAT_W + CLR, HAT_H + CLR)
OUTER = (POCKET[0] - MARGIN, POCKET[1] - MARGIN, POCKET[2] + MARGIN, POCKET[3] + MARGIN)
CX = (OUTER[0] + OUTER[2]) / 2
SCREWS = [(x, y) for x in (POCKET[0] - SCREW_INSET, POCKET[2] + SCREW_INSET)
          for y in (POCKET[1] - SCREW_INSET, POCKET[3] + SCREW_INSET)]
# Pads stay under the board wherever it slides in the pocket.
PAD_XS = ((CLR + PAD_INSET, PAD_LEFT), (HAT_W - PAD, HAT_W - CLR - FPC_CLR - PAD_INSET))
PAD_YS = ((CLR + PAD_INSET, PAD), (HAT_H - PAD, HAT_H - CLR - PAD_INSET))
E = 0.01


# --------------------------------------------------------------- helpers
def box(x0, y0, z0, x1, y1, z1) -> Manifold:
    return Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def cyl(x, y, z0, z1, r) -> Manifold:
    return Manifold.cylinder(z1 - z0, r, circular_segments=SEG).translate((x, y, z0))


def rrect(x0, y0, x1, y1, r) -> CrossSection:
    return (CrossSection.square((x1 - x0 - 2 * r, y1 - y0 - 2 * r)).translate((x0 + r, y0 + r))
            .offset(r, JoinType.Round, circular_segments=SEG))


def prism(cs: CrossSection, z0, z1) -> Manifold:
    return cs.extrude(z1 - z0).translate((0, 0, z0))


def union(parts) -> Manifold:
    out = Manifold()
    for p in parts:
        out += p
    return out


def keyhole(x, y, slot_w) -> CrossSection:
    """Round entry at (x, y) with a slot running up KEY_TRAVEL."""
    return (CrossSection.circle(KEY_HEAD_D / 2, SEG).translate((x, y))
            + CrossSection.square((slot_w, KEY_TRAVEL)).translate((x - slot_w / 2, y))
            + CrossSection.circle(slot_w / 2, SEG).translate((x, y + KEY_TRAVEL)))


# ----------------------------------------------------------------- parts
def front() -> Manifold:
    body = prism(rrect(*OUTER, CORNER_R), 0, SPLIT_Z)
    body -= box(POCKET[0], POCKET[1], FRONT_T, POCKET[2], POCKET[3], SPLIT_Z + E)
    ax, ay, aw, ah = ACTIVE
    ml, mr, mb, mt = WINDOW_MARGINS
    w, h = aw + ml + mr, ah + mb + mt
    cx, cy = ax - ml + w / 2, ay - mb + h / 2
    body -= box(cx - w / 2, cy - h / 2, -E, cx + w / 2, cy + h / 2, FRONT_T + E)
    c = CHAMFER + E
    bevel = (CrossSection.square((w + 2 * c, h + 2 * c), center=True)
             .extrude(c, scale_top=(w / (w + 2 * c), h / (h + 2 * c))))
    body -= bevel.translate((cx, cy, -E))
    x0, y0, x1, y1 = COG
    body -= box(x0, y0, FRONT_T - COG_RECESS, x1, y1, FRONT_T + E)
    # The 8-pin connector on the HAT's back overhangs the board edge; relieve the rim under it.
    px, py, pw, ph, pz = PH_CONN
    body -= box(px - 1.0, POCKET[1] - 1.6, SPLIT_Z - 1.0, px + pw + 1.0, POCKET[1] + E, SPLIT_Z + E)
    for x, y in SCREWS:
        body -= cyl(x, y, SPLIT_Z - PILOT_DEPTH, SPLIT_Z + E, PILOT_D / 2)
    return body


def back() -> Manifold:
    outline = rrect(*OUTER, CORNER_R)
    inner = rrect(OUTER[0] + SIDE_WALL, OUTER[1] + SIDE_WALL,
                  OUTER[2] - SIDE_WALL, OUTER[3] - SIDE_WALL, CORNER_R - SIDE_WALL)
    shell = prism(outline, SPLIT_Z, DEPTH) - prism(inner, SPLIT_Z - E, BACK_IN_Z)

    # Screw columns, kept inside the outline.
    cols = union(cyl(x, y, SPLIT_Z, BACK_IN_Z + E, COLUMN_R) for x, y in SCREWS)
    shell += cols ^ prism(outline, SPLIT_Z, DEPTH)

    # Pads behind the HAT's corners, run down to the back wall so they print
    # without support. Foam on top of each takes up PAD_GAP and clamps gently.
    for x0, x1 in PAD_XS:
        for y0, y1 in PAD_YS:
            shell += box(x0, y0, SPLIT_Z + PAD_GAP, x1, y1, BACK_IN_Z + E)

    # Rests behind the Pi's mounting holes (not touching: the socket holds the Pi).
    for hx, hy in PI_HOLES:
        shell += cyl(PI_X0 + hx, PI_Y0 + hy, PI_BOT_Z + REST_GAP, BACK_IN_Z + E, REST_R)

    # Keyhole bosses with a channel for the screw head.
    for kx in (CX - KEY_DX, CX + KEY_DX):
        shell += box(kx - 7, KEY_Y - 6, BACK_IN_Z - KEY_BOSS_T, kx + 7, KEY_Y + KEY_TRAVEL + 6,
                     BACK_IN_Z + E)
        shell -= prism(keyhole(kx, KEY_Y, KEY_HEAD_D), BACK_IN_Z - KEY_HEAD_T, BACK_IN_Z + E)
        shell -= prism(keyhole(kx, KEY_Y, KEY_SLOT_W), BACK_IN_Z - E, DEPTH + E)

    # Screw holes: head pocket from the back, clearance hole through the grip.
    for x, y in SCREWS:
        shell -= cyl(x, y, SPLIT_Z + SCREW_GRIP, DEPTH + E, HEAD_D / 2)
        shell -= cyl(x, y, SPLIT_Z - E, SPLIT_Z + SCREW_GRIP + E, CLEAR_D / 2)

    # Nothing rigid within PAD_GAP of the HAT's back (the screw columns overlap its corners).
    shell -= box(POCKET[0], POCKET[1], SPLIT_Z - E, POCKET[2], POCKET[3], SPLIT_Z + PAD_GAP)

    # Power-cable notch, open at the rim so the cable drops in.
    shell -= box(PWR_X - CABLE_W / 2, OUTER[1] - E, SPLIT_Z - E,
                 PWR_X + CABLE_W / 2, OUTER[1] + SIDE_WALL + E,
                 PLUG_Z + PLUG_T / 2 + CABLE_TOP_CLR)
    return shell


def foot() -> Manifold:
    """Desk foot: a block with a slot that holds the case's bottom edge, leaning back."""
    slot_w = DEPTH + FOOT_FIT
    block = box(0, 0, 0, FOOT_W, FOOT_L, FOOT_H)
    slot = box(-1, 0, 0, FOOT_W + 1, slot_w, 60).rotate((-FOOT_TILT, 0, 0))
    return block - slot.translate((0, FOOT_FRONT, FOOT_FLOOR))


# ------------------------------------------------------------ fit check
def dummies(hat=(0.0, 0.0, 0.0), pi=(0.0, 0.0, 0.0)) -> dict[str, Manifold]:
    """Where the electronics sit in the assembled case. hat = (dx, dy, dz): the
    HAT's slide in its pocket, and dz how much thicker than nominal it is (glass
    front stays on the bezel, so everything behind the board moves back by dz).
    pi shifts the Pi relative to the HAT: x, y for the socket position measured from a
    photo, z for caliper error. The Pi also moves back with hat's dz, which only adds margin
    (its depth is measured from the glass)."""
    hx, hy, hz = hat
    pcb_z0 = FRONT_T + PANEL_STACK
    gx, gy, gw, gh = GLASS
    px, py, pw, ph, pz = PH_CONN
    pi_outline = rrect(PI_X0, PI_Y0, PI_X0 + PI_W, PI_Y0 + PI_H, PI_R)
    holes = union(CrossSection.circle(3.0, SEG).translate((PI_X0 + x, PI_Y0 + y)).extrude(1)
                  for x, y in PI_HOLES)
    under = prism(pi_outline, PI_BOT_Z, PI_BOT_Z + PI_BOTTOM_PARTS)
    under -= holes.scale((1, 1, PI_BOTTOM_PARTS + 2 * E)).translate((0, 0, PI_BOT_Z - E))
    front_side = {  # against the bezel
        "HAT board": box(0, 0, pcb_z0, HAT_W, HAT_H, SPLIT_Z + hz),
        "panel glass": box(gx, gy, FRONT_T, gx + gw, gy + gh, pcb_z0),
        "panel flex cable": box(0.2, 17.0, FRONT_T, 1.2, 41.0, SPLIT_Z + hz),
        "flex on glass ledge": box(0.2, 17.0, FRONT_T - 0.2, 3.0, 41.0, FRONT_T),
        "panel driver chip": box(3.0, 21.0, FRONT_T - 0.5, 5.5, 40.5, FRONT_T),
    }
    back_side = {  # on the board's back, moves with its thickness
        "clamp gap behind HAT": box(0, 0, SPLIT_Z, HAT_W, HAT_H, SPLIT_Z + PAD_MIN_GAP),
        "HAT back parts": box(PAD + 0.6, PAD + 0.6, SPLIT_Z, HAT_W - PAD - 0.6,
                              HAT_H - PAD - 0.6, SPLIT_Z + 2),
        "8-pin connector": box(px, py - 1.0, SPLIT_Z, px + pw, py + ph, SPLIT_Z + pz),
        "40-pin socket": box(HDR_CX - 26.1, HDR_CY - 2.6, SPLIT_Z, HDR_CX + 26.1,
                             HDR_CY + 2.6, PI_TOP_Z - PIN_PLASTIC),
    }
    on_pi = {
        "Pi header plastic": box(HDR_CX - 25.4, HDR_CY - 2.54, PI_TOP_Z - PIN_PLASTIC,
                                 HDR_CX + 25.4, HDR_CY + 2.54, PI_TOP_Z),
        "Pi board": prism(pi_outline, PI_TOP_Z, PI_BOT_Z),
        "Pi top parts": box(PI_X0, PI_Y0 - 1.0, PI_TOP_Z - PI_TOP_PARTS - 0.3, PI_X0 + PI_W,
                            PI_Y0 + PI_H, PI_TOP_Z),
        "Pi underside": under,
        "SD card": box(PI_X0 - 2.5, PI_Y0 + 16.9 - 5.5, PI_TOP_Z - 1.5, PI_X0 + 12,
                       PI_Y0 + 16.9 + 5.5, PI_TOP_Z),
        "power plug + cable": box(PWR_X - PLUG_W / 2, OUTER[1] - CABLE_BEND, PLUG_Z - PLUG_T / 2,
                                  PWR_X + PLUG_W / 2, PI_Y0 - 1.0, PLUG_Z + PLUG_T / 2),
    }
    out = {k: m.translate((hx, hy, 0)) for k, m in front_side.items()}
    out.update({k: m.translate((hx, hy, hz)) for k, m in back_side.items()})
    out.update({k: m.translate((hx + pi[0], hy + pi[1], hz + pi[2])) for k, m in on_pi.items()})
    return out


# Pairs that are meant to touch: tested for overlap only, not for clearance.
# (A thick HAT's edge meets the screw columns where they continue the pocket wall.)
CONTACTS = {("HAT board", "front"), ("HAT board", "back"), ("panel glass", "front"),
            ("clamp gap behind HAT", "back")}


def poses():
    """Every extreme the parts can reach: the HAT in each corner of its pocket and
    at each end of its thickness tolerance, with the Pi at each end of its own."""
    for hat in itertools.product((-CLR - FPC_CLR, CLR), (-CLR, CLR), (-HAT_Z_TOL, HAT_Z_TOL)):
        for pi in itertools.product((-PI_TOL, PI_TOL), (-PI_TOL, PI_TOL), (-PI_Z_TOL, PI_Z_TOL)):
            yield hat, pi


def fit_check(parts: dict[str, Manifold]) -> bool:
    problems: dict[str, float] = {}

    def overlap(label, a, b):
        v = (a ^ b).volume()
        if v > 1e-3:
            problems[label] = max(v, problems.get(label, 0.0))

    def clearance(label, a, b):
        g = a.min_gap(b, 2 * REQ_CLR)
        if g < REQ_CLR:
            problems[label] = min(g, problems.get(label, g))

    derived = {"socket height": SOCKET_H, "socket-to-header gap": SEAT_GAP,
               "Pi pin tails": PI_BOTTOM_PARTS}
    for name, v in derived.items():
        lo, hi = PLAUSIBLE[name]
        if not lo <= v <= hi:
            problems[f"MEASUREMENTS don't fit together: {name} {v:.2f}, expected {lo}-{hi}"] = v
    if not 0 < PAD_MIN_GAP <= PAD_GAP - HAT_Z_TOL + 1e-9:
        problems["FOAM GAP can close: need 0 < PAD_MIN_GAP <= PAD_GAP - HAT_Z_TOL"] = PAD_GAP
    feet, table = placed_feet(), desk()
    ax, ay, aw, ah = ACTIVE
    for hat, pi in poses():
        d = dummies(hat, pi)
        for name, m in d.items():
            for pname in ("front", "back"):
                if name == "clamp gap behind HAT" and pname == "front":
                    continue
                if (name, pname) in CONTACTS:
                    overlap(f"COLLISION {name} vs {pname} (mm^3)", m, parts[pname])
                else:
                    clearance(f"TOO CLOSE {name} vs {pname} (gap mm, need {REQ_CLR})", m, parts[pname])
        plug = d["power plug + cable"]
        for i, f in enumerate(feet):
            clearance(f"TOO CLOSE foot {i + 1} vs power cable (gap mm)", f, plug)
        overlap(f"NO CABLE ROOM: cable hits the desk within {CABLE_BEND} mm (mm^3)", table, plug)
        # Nothing of the bezel in front of the visible pixels, including the
        # uncertainty in where they are on the board.
        t = ACTIVE_TOL
        overlap("BLOCKED bezel covers visible pixels (mm^3)", parts["front"],
                box(ax - t + hat[0], ay - t + hat[1], -1, ax + aw + t + hat[0],
                    ay + ah + t + hat[1], FRONT_T))
        # Each corner pad must sit fully under the board, to carry its foam square.
        for x0, x1 in PAD_XS:
            for y0, y1 in PAD_YS:
                inside = (x0 >= hat[0] and x1 <= HAT_W + hat[0]
                          and y0 >= hat[1] and y1 <= HAT_H + hat[1])
                if not inside:
                    problems[f"PAD at x {x0}-{x1}, y {y0}-{y1} not under the HAT"] = 0.0
    for i, f in enumerate(feet):
        for pname in ("front", "back"):
            overlap(f"COLLISION foot {i + 1} vs {pname} (mm^3)", f, parts[pname])
    overlap("COLLISION case vs desk (mm^3)", table, parts["front"] + parts["back"])
    overlap("COLLISION front vs back (mm^3)", parts["front"], parts["back"])
    # The wall screws from WALL_SCREW_*: the head enters the round opening, and with
    # the shank seated at the top of the slot it is held by the lip without touching
    # the channel, at both ends of the allowed setting.
    hd, hh = WALL_SCREW_HEAD
    if not (KEY_SLOT_W < hd <= KEY_HEAD_D - 2 * KEY_PLAY):
        problems[f"KEYHOLE sizes don't suit a {hd} mm head"] = 0.0
    shank_r = 1.75
    for kx in (CX - KEY_DX, CX + KEY_DX):
        ky = KEY_Y + KEY_TRAVEL + KEY_SLOT_W / 2 - shank_r      # shank resting on the slot end
        for under in WALL_SCREW_UNDER:
            zu = DEPTH - under                                  # head underside
            head = cyl(kx, ky, zu - hh, zu, hd / 2)
            clearance(f"KEYHOLE head {hd} x {hh} at {under} mm off the wall (gap mm)", head,
                      parts["back"])
            overlap("KEYHOLE shank blocked (mm^3)", cyl(kx, ky, zu, DEPTH + 5, shank_r), parts["back"])
        lip = (parts["back"] ^ cyl(kx, ky, DEPTH - BACK_T, DEPTH, hd / 2)).volume()
        if lip < 10:
            problems["KEYHOLE lip too small to hold the screw head (mm^3)"] = lip
    # Every screw hole keeps MIN_WALL of plastic to the outside and to the HAT pocket.
    outline = prism(rrect(*OUTER, CORNER_R), -1, DEPTH + 1)
    pocket = box(POCKET[0], POCKET[1], FRONT_T, POCKET[2], POCKET[3], SPLIT_Z)
    for x, y in SCREWS:
        for label, r, z0, z1, keep_out in [
                ("head pocket", HEAD_D / 2, SPLIT_Z + SCREW_GRIP, DEPTH, None),
                ("pilot hole", PILOT_D / 2, SPLIT_Z - PILOT_DEPTH, SPLIT_Z, pocket)]:
            halo = cyl(x, y, z0, z1, r + MIN_WALL)
            thin = (halo - outline).volume() + (0 if keep_out is None else (halo ^ keep_out).volume())
            if thin > 1e-3:
                problems[f"THIN WALL at {label} ({x:.1f}, {y:.1f}) (mm^3)"] = thin
    # Screw: tip must land inside the pilot hole, with real thread engagement.
    tip = SPLIT_Z + SCREW_GRIP - SCREW_L
    engage = SPLIT_Z - tip
    if not (SPLIT_Z - PILOT_DEPTH <= tip and engage >= 3.0):
        problems[f"SCREW tip at z={tip:.2f}, pilot bottom {SPLIT_Z - PILOT_DEPTH:.2f}"] = engage
    for label, v in problems.items():
        print(f"  {label}: {v:.2f}")
    pads = sorted({(round(x1 - x0, 1), round(y1 - y0, 1)) for x0, x1 in PAD_XS for y0, y1 in PAD_YS})
    print(f"  for the README: foam squares up to {min(w for w, _ in pads)} x "
          f"{min(h for _, h in pads)} mm; wall screws {2 * KEY_DX:.0f} mm apart, heads up to "
          f"{WALL_SCREW_HEAD[0]} x {WALL_SCREW_HEAD[1]} mm, underside "
          f"{WALL_SCREW_UNDER[0]}-{WALL_SCREW_UNDER[1]} mm off the wall")
    print(f"  case {OUTER[2] - OUTER[0]:.1f} x {OUTER[3] - OUTER[1]:.1f} x {DEPTH:.1f} mm; "
          f"screw engagement {engage:.1f} mm; Pi at x={PI_X0:.1f} y={PI_Y0:.1f}; "
          f"power socket at x={PWR_X:.1f}; {len(list(poses()))} poses checked")
    return not problems


# ---------------------------------------------------------------- output
def write_stl(m: Manifold, path: Path) -> None:
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties, dtype=np.float32)[:, :3]
    t = np.asarray(mesh.tri_verts, dtype=np.int64)
    tri = v[t]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, tri
    with open(path, "wb") as f:
        f.write(b"epaper-pi-case".ljust(80, b" "))
        f.write(struct.pack("<I", len(t)))
        f.write(rec.tobytes())


def to_right_handed(m: Manifold) -> Manifold:
    """Mirror a part from the model's left-handed frame (see the module notes)
    into a right-handed one, in place about the case's centre line."""
    return m.mirror((1, 0, 0)).translate((2 * CX, 0, 0))


def print_pose(parts: dict[str, Manifold]) -> dict[str, Manifold]:
    """Orient each part flat on the bed, starting at z=0, in right-handed
    coordinates. The foot is symmetric in x, so it needs no mirroring."""
    front_ = to_right_handed(parts["front"])
    back_flipped = to_right_handed(parts["back"]).rotate((180, 0, 0)).translate((0, 0, DEPTH))
    return {"front": front_, "back": back_flipped, "foot": parts["foot"]}


def foot_to_case(m: Manifold, x_right: float) -> Manifold:
    """Move geometry from foot coordinates into case coordinates, case seated in the slot."""
    m = m.translate((0, -FOOT_FRONT, -FOOT_FLOOR)).rotate((FOOT_TILT, 0, 0))   # slot-local frame
    # slot (x, y, z) -> case (-x, z, y): slot width runs along the case depth
    t = np.array([[-1, 0, 0, x_right], [0, 0, 1, OUTER[1]], [0, 1, 0, -FOOT_FIT / 2]], float)
    return m.transform(t)


def placed_feet() -> list[Manifold]:
    """Both feet, holding the case's bottom edge."""
    return [foot_to_case(foot(), x)
            for x in (OUTER[0] + FOOT_INBOARD + FOOT_W, OUTER[2] - FOOT_INBOARD)]


def desk() -> Manifold:
    """The table the feet stand on, in case coordinates."""
    return foot_to_case(box(-300, -300, -10, 300, 300, 0), OUTER[2])


def render(items, yaw, pitch, size=(560, 400)) -> np.ndarray:
    """Orthographic z-buffer render of [(Manifold, colour)], looking along +z
    after turning the model by yaw (about y) and pitch (about x), in degrees."""
    import matplotlib.colors as mcolors
    tris, cols = [], []
    for m, color in items:
        mesh = m.to_mesh()
        v = np.asarray(mesh.vert_properties)[:, :3]
        t = np.asarray(mesh.tri_verts)
        tris.append(v[t])
        cols.append(np.tile(mcolors.to_rgb(color), (len(t), 1)))
    tri, col = np.concatenate(tris), np.concatenate(cols)
    a, b = math.radians(yaw), math.radians(pitch)
    ry = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]])
    p = tri @ (rx @ ry).T
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    light = np.array([-0.45, 0.6, -1.0])
    light /= np.linalg.norm(light)
    shade = 0.3 + 0.7 * np.abs(n @ light)
    w, h = size
    lo, hi = p.reshape(-1, 3).min(0), p.reshape(-1, 3).max(0)
    s = min((w - 20) / (hi[0] - lo[0]), (h - 20) / (hi[1] - lo[1]))
    ox, oy = (w - (hi[0] - lo[0]) * s) / 2, (h - (hi[1] - lo[1]) * s) / 2
    X = (p[..., 0] - lo[0]) * s + ox
    Y = h - ((p[..., 1] - lo[1]) * s + oy)
    Z = p[..., 2]
    img = np.ones((h, w, 3))
    zbuf = np.full((h, w), np.inf)
    for i in range(len(tri)):
        x, y, z = X[i], Y[i], Z[i]
        x0, x1 = max(int(x.min()), 0), min(int(x.max()) + 1, w - 1)
        y0, y1 = max(int(y.min()), 0), min(int(y.max()) + 1, h - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(d) < 1e-9:
            continue
        l0 = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / d
        l1 = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / d
        l2 = 1 - l0 - l1
        inside = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
        depth = l0 * z[0] + l1 * z[1] + l2 * z[2]
        sub = zbuf[y0:y1 + 1, x0:x1 + 1]
        win = inside & (depth < sub)
        sub[win] = depth[win]
        img[y0:y1 + 1, x0:x1 + 1][win] = col[i] * shade[i]
    return img


def preview(parts: dict[str, Manifold], path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    grey, blue, green, wood = "#d0d0d0", "#a9c1d4", "#3f9a52", "#c9a46b"
    electronics = [(d, green) for d in dummies().values()]
    views = [
        ("Front bezel", [(parts["front"], grey)], -25, 20),
        ("Back shell: inside (faces the screen)", [(parts["back"], blue)], -25, 25),
        ("Back shell: outside, keyholes and screws", [(parts["back"], blue)], 155, 20),
        ("Bezel + electronics, back shell off", [(parts["front"], grey)] + electronics, 150, 25),
        ("Assembled on the desk feet", [(parts["front"], grey), (parts["back"], blue)]
         + [(f, wood) for f in placed_feet()], -35, 15),
        ("Desk foot (print two)", [(parts["foot"], wood)], -60, 25),
    ]
    fig, axes = plt.subplots(3, 2, figsize=(11, 12), dpi=100)
    for ax, (title, items, yaw, pitch) in zip(axes.flat, views):
        ax.imshow(render(items, yaw, pitch))
        ax.set_title(title, fontsize=11)
        ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(path)


def parts() -> dict[str, Manifold]:
    return {"front": front(), "back": back(), "foot": foot()}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("-o", "--out", type=Path, default=HERE / "stl", help="folder for the STLs")
    ap.add_argument("--preview", action="store_true", help="also redraw preview.png")
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    parts_ = parts()
    for name, m in parts_.items():
        if m.is_empty():
            print(f"{name}: empty result", file=sys.stderr)
            return 1
    print("fit check:")
    ok = fit_check(parts_)
    for name, m in print_pose(parts_).items():
        write_stl(m, args.out / f"{name}.stl")
        bb = m.bounding_box()
        print(f"  wrote {name}.stl  {bb[3] - bb[0]:.1f} x {bb[4] - bb[1]:.1f} x "
              f"{bb[5] - bb[2]:.1f} mm, {m.volume() / 1000:.1f} cm^3")
    if args.preview:
        preview(parts_, HERE / "preview.png")
        print("  wrote preview.png")
    print("fit check passed" if ok else "fit check FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
