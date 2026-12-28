"""The clip is one S-shaped stroke of constant width round two pockets, stacked
along Y and open on opposite sides, whose tips curl over what they hold. It
prints flat.

One test covers combinations of dimensions; the rest each cover one error.
"""

import math
from dataclasses import replace

import pytest
from build123d import Box, Circle, Line, Pos, Rectangle, Rot, Vertex

from clip import ClipParams, clip, plate, profile
from conftest import assert_printable
from coupons import COUPONS, coupon_plate

TOL = 1e-3


@pytest.mark.parametrize("large_d,small_d,wall,height,aspect,curl_deg,flare_deg,flare_r,clearance,count", [
    (6.3, 3.0, 2.0, 2.0, 2.0, 35.0, 50.0, 2.0, 0.3, 1),    # the default
    (6.0, 3.0, 2.0, 2.0, 2.0, 45.0, 60.0, 2.0, 0.3, 1),    # tighter
    (6.0, 3.0, 2.0, 2.0, 2.0, 45.0, 60.0, 2.0, 0.3, 10),   # a plate of them
    (6.0, 3.0, 2.0, 2.0, 3.0, 45.0, 60.0, 2.0, 0.3, 1),    # deep: straight arms before the curl
    (10.0, 4.0, 1.5, 3.0, 1.0, 60.0, 45.0, 1.5, 0.0, 2),   # the curl alone sets the depth
    (5.0, 5.0, 2.0, 2.0, 2.0, 0.0, 0.0, 2.0, 0.5, 3),     # equal pockets, no curl or flare
    (3.0, 6.0, 2.0, 2.0, 2.0, 30.0, 30.0, 2.0, 0.3, 1),    # the "small" one is the larger
])
def test_clip(large_d, small_d, wall, height, aspect, curl_deg, flare_deg, flare_r, clearance, count):
    p = ClipParams(large_d, small_d, wall, height, aspect, curl_deg, flare_deg, flare_r, clearance)
    body = clip(p)
    assert body.is_valid() and len(body.solids()) == 1
    assert_printable(body)
    bb = body.bounding_box()
    assert p.length == pytest.approx(bb.size.Y, abs=TOL)
    assert p.width == pytest.approx(bb.size.X, abs=TOL)
    assert bb.min.Z == pytest.approx(0, abs=TOL)
    assert bb.size.Z == pytest.approx(height, abs=TOL)

    face = profile(p).face()
    assert not face.inner_wires()   # both pockets are open

    # Check each pocket in the frame where it points up and opens to the right.
    curl, out = math.radians(curl_deg), math.radians(flare_deg)
    area = math.pi * wall**2 / 4   # the two rounded tips
    for shape, d, throat, flared in [
        (face, large_d, p.throat(p.large_r), flare_deg > 0),
        (Rot(0, 0, 180) * face, small_d, p.throat(p.small_r), False),
    ]:
        r, other_r = (d + wall) / 2, (large_d + small_d - d + wall) / 2
        # heights of the centres of the two ends; the far one from the drawing
        near, far = r, shape.bounding_box().max.Y - r - wall / 2
        depth = far - near + d
        assert depth >= d * aspect - TOL

        # a bar that fills the pocket fits in the far end and in the near end,
        # and walls touch it there
        for y in (near, far):
            assert shape.distance_to(Vertex(0, y, 0)) == pytest.approx(d / 2, abs=TOL)

        # the arm turns in by curl_deg or, when flared, by less, then out again
        # round a bend that is innermost where the plain curl's tip would be
        inmost = r * math.cos(curl)
        if flared:
            turn = math.acos((inmost + flare_r) / (r + flare_r))
            x = inmost + flare_r * (1 - math.cos(out))
            drop = (r + flare_r) * math.sin(turn) + flare_r * math.sin(out)
            end = r * turn + flare_r * (turn + out)
        else:
            turn, x, drop, end = curl, inmost, r * math.sin(curl), r * curl

        # the tip: where the mouth to the other pocket is d + clearance
        tip = near + p.tip(r, other_r, flared)
        cap = Pos(x, tip) * Circle(wall / 2)
        assert sum(f.area for f in (shape & cap).faces()) == pytest.approx(math.pi * wall**2 / 4, abs=TOL)
        other = Pos(0, -other_r) * Circle(other_r + wall / 2)
        assert cap.distance_to(other) == pytest.approx(d + clearance, abs=TOL)
        # and no other part of the arm is nearer
        arm = shape & (Pos(r, (tip - wall + far) / 2) * Rectangle(2 * r, far - tip + wall))
        assert arm.distance_to(other) == pytest.approx(d + clearance, abs=TOL)

        # the throat, measured across the pocket from the closed side to the
        # innermost point of the arm
        bend = tip + drop
        assert throat == pytest.approx(arm.bounding_box().min.X + d / 2, abs=TOL)
        # the curl starts no higher than the far end's centre
        assert bend <= far + TOL
        area += wall * (1.5 * math.pi * r + (far - near) + (far - bend) + end)
        # no deeper than the aspect or the tip calls for
        assert depth == pytest.approx(max(d * aspect, d + bend - near), abs=TOL)
    # nothing else: a stroke's area is its centreline's length times its width
    assert face.area == pytest.approx(area, abs=TOL)

    made = plate(p, count)
    assert len(made.solids()) == count
    assert made.volume == pytest.approx(count * body.volume, rel=1e-6)
    solids = made.solids()
    assert all(a.distance_to(b) > 3 for i, a in enumerate(solids) for b in solids[:i])


def test_rejects_non_positive_dimension():
    with pytest.raises(ValueError, match="must be positive"):
        ClipParams(wall=0).validate()


def test_rejects_negative_clearance():
    with pytest.raises(ValueError, match="clearance"):
        ClipParams(clearance=-0.1).validate()


def test_rejects_aspect_below_one():
    with pytest.raises(ValueError, match="aspect"):
        ClipParams(aspect=0.9).validate()


@pytest.mark.parametrize("curl_deg", [-1, 90])
def test_rejects_curl_out_of_range(curl_deg):
    with pytest.raises(ValueError, match="curl_deg must be"):
        ClipParams(curl_deg=curl_deg).validate()


@pytest.mark.parametrize("large_d,small_d", [(6.0, 1.0), (1.0, 6.0)])
def test_rejects_closed_throat(large_d, small_d):
    with pytest.raises(ValueError, match="closes its pocket"):
        ClipParams(large_d, small_d, curl_deg=80).validate()


def test_coupons():
    """Each coupon is the clip it names, unchanged but for one engraved tag on
    the closed side, and they all fit on the bed without touching."""
    placed = coupon_plate(COUPONS)
    solids = placed.solids()
    assert len(solids) == len(COUPONS) == len({p.label for p in COUPONS})
    assert all(a.distance_to(b) > 3 for i, a in enumerate(solids) for b in solids[:i])
    size = placed.bounding_box().size
    assert max(size.X, size.Y) < 256
    for p in COUPONS:
        assert p.label == f"d{p.large_d:.1f} c{p.curl_deg:g} f{p.flare_deg:g}"
        plain, tagged = clip(replace(p, label="")), clip(p)
        assert tagged.is_valid() and len(tagged.solids()) == 1
        assert_printable(tagged)
        assert (plain - tagged).volume == pytest.approx(0, abs=TOL)
        added = tagged - plain
        # outside the large pocket's closed side, clear of both hooks
        assert added.bounding_box().max.X <= -p.large_r - p.wall / 2 + TOL
        # held only by a neck 1.2 wide and 2 long
        side = -p.large_r - p.wall / 2
        for x in (side - 0.1, side - 1.9):
            cut = added & Pos(x, 0, p.height / 2) * Box(0.1, 100, p.height)
            assert cut.bounding_box().size.Y == pytest.approx(1.2, abs=TOL)
        # engraved in the top face only
        floors = {round(f.center().Z, 3) for f in tagged.faces() if abs(f.normal_at().Z) > 0.99}
        assert floors == {0.0, p.height - p.label_depth, p.height}


def test_rejects_non_positive_label_size():
    with pytest.raises(ValueError, match="label_size"):
        ClipParams(label="x", label_size=0).validate()


def test_rejects_label_too_deep():
    with pytest.raises(ValueError, match="label_depth"):
        ClipParams(label="x", label_depth=2.0).validate()


def test_rejects_tight_flare_bend():
    with pytest.raises(ValueError, match="half the wall"):
        ClipParams(flare_r=1.0).validate()


@pytest.mark.parametrize("flare_deg", [-1, 90])
def test_rejects_flare_out_of_range(flare_deg):
    with pytest.raises(ValueError, match="flare_deg must be"):
        ClipParams(flare_deg=flare_deg).validate()


def test_rejects_flare_past_arm():
    with pytest.raises(ValueError, match="sticks out"):
        ClipParams(flare_deg=80).validate()


def test_rejects_flare_turned_from_mouth():
    with pytest.raises(ValueError, match="turns away"):
        ClipParams(curl_deg=70, flare_deg=80).validate()


def test_rejects_empty_plate():
    with pytest.raises(ValueError, match="count"):
        plate(ClipParams(), 0)
