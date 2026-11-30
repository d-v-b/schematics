# e-Paper Pi case

A case for the Raspberry Pi Zero WH with the Waveshare 3.7" e-Paper HAT stacked on it. The screen faces forward behind a bezel, and the Pi hangs behind the screen inside the back shell. The case stands on two feet or hangs on a wall.

Outside size: 110 × 71 × 27 mm.

![preview](preview.png)

## Before you print: measure one thing

The model assumes the HAT is **2.6 mm thick at its edge**, measured from the front of the glass to the back of the circuit board, beside the screen. Waveshare doesn't publish this number. Check it with calipers. If it's different, change `PANEL_STACK` in `enclosure.py` (the HAT thickness minus 1.6) and rebuild.

## Files

`pixi run case` writes the STLs to `stl/` and runs the fit check.

| File | Print | Orientation |
|---|---|---|
| `front.stl` | 1 | as exported: front face down (smooth face, window chamfer on the bed) |
| `back.stl` | 1 | as exported: back face down, open side up |
| `foot.stl` | 2 | as exported. Skip them if you hang the case on a wall |

No supports needed. Suggested settings: PLA or PETG, 0.2 mm layers, 3 walls, 20 % infill. The back shell's keyhole channels bridge 8.5 mm.

## You also need

- 4 × M2.5 × 10 mm pan-head screws (self-tapping into the plastic). Drive them with a slim screwdriver (shaft under 4.5 mm) or a 2 mm hex key, since the heads sit 14 mm deep.
- 4 small pieces of 1 mm foam tape (about 2 × 3 mm, trimmed to fit the pad), one on each corner pad inside the back shell. The foam holds the screen gently against the bezel. Don't leave it out, and don't swap it for anything hard: the pads press through the board onto the glass corners.
- A micro-USB power cable. A straight plug with a body up to 11 × 7 mm fits.
- For wall hanging: two screws with pan heads up to 7.5 mm across and 2.6 mm tall (a 3.5 mm pan-head screw is typical). Set them **56 mm apart** and level. Leave the underside of each head 2.2–2.7 mm off the wall.

## Assembly

1. Unplug the Pi. If you are unsure whether it's mid-write, shut it down first (`sudo shutdown -h now`).
2. Lay the front bezel face down. Drop the HAT in screen first. Looking down at its back, the ribbon-cable edge goes on the **right** and the Pi at the top, with its power socket facing down toward the bottom edge. The window is off-centre, so the HAT only lines up one way round.
3. Plug in the power cable and lay it in the notch in the back shell's bottom edge.
4. Stick the foam squares on the four corner pads, then put the back shell on and drive the 4 screws until they're just snug. The foam does the clamping, so don't crank them.
5. Stand it in the feet, or hang it on the wall screws: drop the case over the heads and slide it down.

The cable leaves through the bottom. On the feet it hangs between them with about 16 mm to curve away.

## Changing the design

Everything comes from `enclosure.py`: the dimensions are parameters at the top.

```bash
pixi run case      # STLs in stl/, and the fit check
pixi run preview   # the same, and redraw preview.png
pixi run test      # the fit check as a test
```

The fit check places dummy versions of the boards, the socket, the SD card and the power plug in the case. It moves them to every extreme position their clearances and measurement uncertainty allow: the HAT's slide in its pocket and its thickness, and the Pi's position on the socket. That is 64 positions. At each one it requires at least 0.1 mm of air between every part and the case, apart from the intended contacts (the board edge on the pocket wall, the glass on the bezel). It also checks:
- that the foam gap never closes
- that each pad stays under the board
- the desk room for the cable
- the wall screws over their whole allowed range, including that the lip holds them
- that the visible pixels stay clear of the bezel
- the wall thickness around the screws

The script prints the foam and wall-screw numbers this README quotes. Update the README from that line if you change the parameters.

The model assumes the HAT has square corners. If yours are rounded, check that the corner pads still sit on the board.

Measurement sources:
- **Raspberry Pi Zero W:** the official mechanical drawing.
- **HAT outline and visible area:** Waveshare's dimension drawing.
- **The 40-pin socket position (36.9 mm from the ribbon edge, 4.2 mm from the top):** measured from Waveshare's photo of the back of the board, about ±0.5 mm.
