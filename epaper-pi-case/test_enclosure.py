"""The case's parts are solid, lie flat on the bed, and pass the fit check:
the dummy boards, socket, SD card and power plug clear the case in all 64
extreme positions, and the screws, keyholes, pads and feet meet their limits."""

import enclosure


def test_case():
    parts = enclosure.parts()
    for name, m in enclosure.print_pose(parts).items():
        assert not m.is_empty(), name
        assert abs(m.bounding_box()[2]) < 1e-6, f"{name} does not start on the bed"
    assert enclosure.fit_check(parts)
