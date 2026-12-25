# Task: fill the jar and close it

Pour the beads from a cup into an open jar, put the cup down again, and put the jar's lid, which lies on the table,
onto the jar.

## Scene (randomised each time)

- **Cup:** a small open cup without a handle, standing on the table, with beads in it.
  - 4.2-5.0 cm across (outside), 6-7 cm tall, wall and bottom 2.5 mm thick; 45 g. Off-white, red or green.
  - 30-45 beads, 7 mm across, 0.3-0.6 g each, orange. They have no friction: they run like a liquid.
  - It stands 14-18 cm from the arm's base axis, 34-49 degrees of azimuth to one side of the jar (left or right at
    random).
- **Jar:** an empty open cylinder standing on the table.
  - 7.2-8.2 cm across (outside), 4.0-4.6 cm tall, wall and bottom 3 mm thick. Mass 150-250 g. Blue, white, tan or
    grey.
  - Its centre is 19-21 cm from the arm's base axis, at an azimuth between -25 and +5 degrees.
- **Lid:** the jar's lid, lying on the table right side up, on the other side of the jar from the cup.
  - A round plate 4 mm thick that overhangs the jar by 3 mm all round.
  - Under the plate a round skirt (a flange) 8 mm deep hangs into the jar's opening. At its top edge it has 3 mm of
    play all round, and its wall leans inward by 20 degrees going down (a lead-in of about 3 mm). On the table the
    lid stands on this skirt.
  - A round knob in the middle of the plate: 18-24 mm across, 16-20 mm tall, dark grey.
  - Mass 40-90 g. Off-white, red or dark green.
  - Its centre is 13-19 cm from the arm's base axis, 34-52 degrees of azimuth from the jar.
- Free table between the parts: at least 3.5 cm from the cup to the jar and to the lid, 2.5 cm from the lid to the
  jar.
- **Physics:** friction coefficient of the cup and of the knob 0.6-1.0 (the same for both).
- **Camera:** looks down at the workspace from a fixed pose. Its calibration error is a few mm.

## Scoring (after `run` returns)

The arm then holds still for 0.5 s more, and the scene is judged.

**Success** needs all of:
- at least 90 % of the beads are in the jar, and at most 10 % are outside both the cup and the jar;
- the cup stands upright on the table (within 15 degrees), anywhere;
- the lid sits on the jar: its plate's underside within 2 mm of the rim, its centre within 4.5 mm of the jar's axis,
  level within 3 degrees;
- the jar stands upright (within 10 degrees), within 2 cm of where it stood at the start.

**Failure labels:**

| Label | Meaning |
|---|---|
| `perception` | you return it |
| `unreachable` | you return it |
| `grasp_miss` | you return it |
| `knocked_jar` | the jar tipped by more than 10 degrees or moved by more than 2 cm |
| `spilled` | more than 10 % of the beads are outside both the cup and the jar |
| `dropped_cup` | the cup does not stand upright on the table |
| `not_poured` | less than 90 % of the beads are in the jar |
| `lid_off` | the beads are in the jar, but the lid is not over it |
| `not_seated` | the lid is over the jar but does not sit on it |
| `crash` | your program raised an exception |

The labels are checked in the order of the table (`knocked_jar` first). A label you return is kept as the failure.

**Measurements reported:**
- `poured_frac`, `left_frac`, `spilled_frac` (the fractions of the beads in the jar, still in the cup, outside both),
  `lid_off_mm` (the lid's centre from the jar's axis, seen from above), `lid_dz_mm` (the lid plate's underside above
  the jar's rim), `lid_tilt_deg` (the lid from level), `jar_shift_mm` (how far the jar moved), `sim_time_s` (the
  simulated time when `run` returned).

## The video's numbers (`sk`)

`sk` is empty: there is no video for this task.
