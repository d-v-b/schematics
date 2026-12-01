"""The case's parts are solid, lie flat on the bed, are the right way round,
and pass the fit check: the dummy boards, socket, SD card and power plug clear
the case in all 64 extreme positions, and the screws, keyholes, pads and feet
meet their limits."""

import numpy as np
import pytest

import enclosure


def _x_ranges(section):
    """(min x, max x) of each loop in a slice, largest loop first."""
    loops = sorted(map(np.asarray, section.to_polygons()), key=lambda p: -abs(_area(p)))
    return [(float(p[:, 0].min()), float(p[:, 0].max())) for p in loops]


def _area(p) -> float:
    return 0.5 * float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))


def test_case():
    parts = enclosure.parts()
    printed = enclosure.print_pose(parts)
    for name, m in printed.items():
        assert not m.is_empty(), name
        assert abs(m.bounding_box()[2]) < 1e-6, f"{name} does not start on the bed"
    assert enclosure.fit_check(parts)


def test_printed_front_is_not_mirrored():
    """Looking at the real screen, the ribbon cable runs down the left edge and
    takes the wide margin, so the window sits right of centre. The front
    prints face down: the viewer sees its face from -z, with y up, and +x
    lies on their left. So the window's centre must be at a smaller x than
    the outline's."""
    front = enclosure.print_pose(enclosure.parts())["front"]
    loops = _x_ranges(front.slice(0.1))
    assert len(loops) == 2, "expected the outline and the window"
    (ox0, ox1), (wx0, wx1) = loops
    assert (wx0 + wx1) / 2 < (ox0 + ox1) / 2 - 1.0


def test_printed_back_matches_front():
    """The Pi hangs from the HAT's socket 36.9 mm from the ribbon edge, so its
    mounting holes, and the posts behind them, lie toward the ribbon side:
    the side opposite the window's offset. Flip the printed back onto the
    printed front and check that the posts form the Pi's 58 x 23 mm hole
    pattern on that side."""
    printed = enclosure.print_pose(enclosure.parts())
    back = printed["back"].rotate((180, 0, 0)).translate((0, 0, enclosure.DEPTH))
    (ox0, ox1), (wx0, wx1) = _x_ranges(printed["front"].slice(0.1))[:2]
    centre = (ox0 + ox1) / 2
    posts = []
    for p in map(np.asarray, back.slice(enclosure.BACK_IN_Z - 0.5).to_polygons()):
        c = p.mean(axis=0)
        r = np.linalg.norm(p - c, axis=1)
        if r.max() < 2 and r.max() - r.min() < 0.1:  # a small circle
            posts.append(c)
    posts = np.array(posts)
    assert len(posts) == 4
    assert np.ptp(posts[:, 0]) == pytest.approx(58, abs=0.05)
    assert np.ptp(posts[:, 1]) == pytest.approx(23, abs=0.05)
    window_side = np.sign((wx0 + wx1) / 2 - centre)
    assert np.sign(posts[:, 0].mean() - centre) == -window_side
