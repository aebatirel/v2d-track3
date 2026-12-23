# Task: stack the blocks into a tower

Stack three square blocks of different sizes into one tower: the widest at the bottom, the middle-sized one on it
and the narrowest on top, each roughly centred on the block below, so that the tower stands on its own.

## Scene (randomised each time)

- **Blocks:** three wooden toy blocks, each a square prism standing on one of its two square faces (a square top
  face, four vertical sides).
  - Top-face widths: 4.2-4.6 cm (the widest), 3.3-3.7 cm (the middle one), 2.4-2.8 cm (the narrowest); two blocks'
    widths differ by at least 5 mm. A block's height is 0.55-0.75 of its width (1.3-3.5 cm).
  - Mass 12-60 g each.
  - Three different colours, picked at random from red, blue, yellow, green, orange and purple. The colour says
    nothing about the size.
  - Each lies 13-21 cm from the arm's base axis, at an azimuth between -50 and +25 degrees, turned by a random angle
    about the vertical. Two blocks' centres are at least (w1 + w2)/√2 + 4.5 cm apart (w1, w2: their widths), so
    there are at least 4.5 cm of free table between them.
  - The tower may stand anywhere on the table: the widest block may stay where it is or be moved.
- **Physics:** each block's friction coefficient 0.4-0.9.
- **Camera:** looks down at the workspace from a fixed pose. Its calibration error is a few mm.

## Scoring (after `run` returns)

The arm then holds still for 1 s more (does the tower stand on its own?), and the blocks are judged.

**Success** needs all of:
- the middle block rests on the widest one, and the narrowest on the middle one: a block rests on another when its
  lower square face is within 4 mm of the other's top face (in height) and its centre is over the other's top face;
- each of the two upper blocks has its centre within 10 mm (horizontally) of the centre of the block under it;
- every block's square faces are within 10 degrees of horizontal (a block upside down counts as flat).

**Failure labels:**

| Label | Meaning |
|---|---|
| `perception` | you return it |
| `unreachable` | you return it |
| `grasp_miss` | you return it |
| `toppled` | a block's square faces are more than 10 degrees from horizontal; or (when the tower is not complete) a block you moved ended upside down: it fell over |
| `wrong_order` | a block rests on a narrower block |
| `off_centre` | the three are stacked in the right order, but an upper block's centre is more than 10 mm from the centre of the block under it |
| `dropped` | the tower is not complete, and a block you moved (more than 2 cm from where it lay) lies on the table on its own: on no block, with no block on it |
| `not_stacked` | otherwise: the tower is not complete (e.g. only two blocks stacked, or nothing moved) |
| `crash` | your program raised an exception |

The labels are checked in the order of the table (`toppled` first). A label you return is kept as the failure.

**Measurements reported:**
- `levels` (the most blocks stacked one on another: 1-3, whatever the order), `off_mid_mm` (the middle block's centre
  from the widest block's centre, if it rests on it; else None), `off_top_mm` (the narrowest block's centre from the
  middle block's centre, if it rests on it; else None), `max_tilt_deg` (the largest tilt of a block's square faces
  from horizontal), `sim_time_s` (the simulated time when `run` returned).

## The video's numbers (`sk`)

`sk` is empty: there is no video for this task.
