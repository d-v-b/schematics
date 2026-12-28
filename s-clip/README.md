# S-clip

A small flat S-shaped clip that hangs with its long axis vertical. It has two
open pockets, 6.3 mm and 3 mm wide inside, each at least twice as deep along that
axis as it is wide, and both tips curl in over what they hold, so the clip does
not fall off. The large pocket goes on top, over a rigid 6 mm bar; its tip flares
out again, so that the bar springs the arm aside as the clip is pulled onto it.
The small pocket hangs below and holds string.

Each pocket is a ring stretched along the long axis. The two meet end to end,
overlapping by one wall, and are opened on opposite sides next to the junction,
which leaves one smooth S-shaped stroke. The free ends are rounded.

![profile](profile.svg)

## Dimensions

| | default | flag |
|---|---|---|
| large pocket, inner width | 6.3 mm | `--large_d` |
| small pocket, inner width | 3 mm | `--small_d` |
| least depth over width, both pockets | 2 | `--aspect` |
| curl of each tip | 35° | `--curl_deg` |
| flare of the large tip, out from the long axis | 50° (0 for none) | `--flare_deg` |
| centreline radius of the flare's bend | 2 mm | `--flare_r` |
| mouth, wider than its pocket by | 0.3 mm | `--clearance` |
| wall, in the plane of the S | 2 mm | `--wall` |
| height, as printed | 2 mm | `--height` |

The clip is 27.45 x 10.3 mm. The curls and the flare take up depth, so the pockets
come out over 2:1, at 14.44 mm and 7.01 mm deep, to keep the mouths open.

To fit the clip, pass the bar sideways through the 6.6 mm mouth, then pull the
clip down. A 6 mm bar meets the flare, pushes the arm aside by 0.45 mm, passes
the 5.55 mm throat and seats under the top. The flare leaves the throat as
narrow as the plain curl would, so it does not loosen the hold. A bar thinner
than the throat goes in without springing the arm.

String up to the small pocket's 2.55 mm throat goes in the same way, from its
3.3 mm mouth. **The small pocket is for string: do not force a rigid 3 mm bar
into it.** By a curved-beam estimate scaled to this curl, not a test, that
strains the small arm's inner surface by about 3%, past what PLA takes. A 6 mm
bar in the large pocket takes about 1%.

The default flare nearly reaches the outside of the arm, and is refused past it.
With a smaller `--curl_deg` or `--large_d`, reduce `--flare_deg` too.

## Coupons

`pixi run coupons` lays out six test clips on one plate, `stl/coupons.stl`. Each
is a whole clip, since the part is only 2 mm thick, with its parameters engraved
on a tag that snips off.

| tag | pocket for the bar | curl | flare | bar pocket throat | string pocket throat |
|---|---|---|---|---|---|
| `d6.0 c35 f50` | 6.0 mm | 35° | 50° | 5.28 mm | 2.55 mm |
| `d6.0 c45 f60` | 6.0 mm | 45° | 60° | 4.83 mm | 2.27 mm |
| `d6.0 c55 f60` | 6.0 mm | 55° | 60° | 4.29 mm | 1.93 mm |
| `d6.3 c35 f50` (the default) | 6.3 mm | 35° | 50° | 5.55 mm | 2.55 mm |
| `d6.3 c45 f60` | 6.3 mm | 45° | 60° | 5.08 mm | 2.27 mm |
| `d6.3 c55 f60` | 6.3 mm | 55° | 60° | 4.53 mm | 1.93 mm |

In a test print the loosest, `d6.3 c35 f50`, was the winner, and is now the
default.

The 35° curl takes a 50° flare because 60° would stick out past the arm.

## Use

```
pixi run clip                                  # stl/s_clip_d6.3-3_w2_h2_a2_c35_f50r2_m0.3.stl
pixi run plate                                 # ten of them, stl/..._x10.stl
pixi run coupons                               # six tagged test clips, stl/coupons.stl
pixi run render out.stl --curl_deg 50 --count 6
pixi run test
```

Print it flat, as modelled; nothing overhangs.
