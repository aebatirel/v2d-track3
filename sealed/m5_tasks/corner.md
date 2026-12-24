# Task: box into the corner

Push a big box into the corner of an L-shaped fence, flush against both walls, and put a small box on top of it.
The big box is wider than the gripper opens: it cannot be picked up, only pushed over the table.

## Scene (randomised each time)

- **Fence:** two walls meeting at a right angle, fixed to the table.
  - Each wall 1 cm thick and 2.5-3.0 cm tall. White, brown or sage green (never the big box's colour).
  - The back wall runs roughly square to the arm's reach: it faces the arm's base within 12 degrees. It is as long
    as the big box's width + 3 cm.
  - The side wall, as long as the big box's width, runs from one end of the back wall towards the base, on the left
    or on the right (seen from the base).
  - Where the fence stands: with the big box flush in its corner, the box's centre would be 20-22.5 cm from the arm's
    base axis, at an azimuth between -28 and +8 degrees.
- **Big box:** a closed square box standing on the table in front of the corner.
  - 10.5-12 cm square and 3.0-3.8 cm tall. Mass 150-350 g.
  - Brown (cardboard), red, green or white.
  - Its friction coefficient is 0.3-0.5, against the table and everything else.
  - At the start its centre is 3-6 cm farther from each wall than when flush in the corner, and it is turned 5-25
    degrees (either way) from lined up with the walls.
- **Small box:** a cube standing on the table, turned by a random angle.
  - 3.0-3.6 cm. Mass 15-40 g. Blue, yellow, purple or pink.
  - Its friction coefficient is 0.5-0.9.
  - It stands 12-21 cm from the arm's base axis, at an azimuth between -70 and +50 degrees, at least 3 cm clear of
    the fence, of the big box (at its start and in the corner) and of the room in front of the box.
- **Camera:** looks down at the workspace from a fixed pose. Its calibration error is a few mm.

## Scoring (after `run` returns)

The arm then holds still for 0.5 s more, and the scene is judged.

**Success** needs all of:
- the big box is in the corner: along each wall, both of the box's corners nearest that wall are within 8 mm of it
  (so it is flush against both walls and lined up with them within about 4 degrees);
- the big box is upright, within 10 degrees;
- the small box stands on top of the big box: its underside within 4 mm of the top, its centre at least 1 cm
  inside the top face's edges, upright within 10 degrees.

**Failure labels:**

| Label | Meaning |
|---|---|
| `perception` | you return it |
| `unreachable` | you return it |
| `grasp_miss` | you return it |
| `tipped` | the big box is more than 10 degrees from upright |
| `not_pushed` | the big box moved less than 1 cm from where it stood at the start |
| `not_cornered` | the big box moved, but it is not flush in the corner |
| `not_placed` | the big box is in the corner; the small box stands on the table within 2 cm of where it stood at the start |
| `dropped` | the big box is in the corner; the small box is on the table elsewhere, or lies tipped over |
| `not_stacked` | the big box is in the corner; the small box is anywhere else: on the edge of the top, leaning against the box |
| `crash` | your program raised an exception |

The labels are checked in the order of the table (`tipped` first). A label you return is kept as the failure.

**Measurements reported:**
- `back_gap_mm` (the gap between the big box and the back wall: the larger of its two corners nearest the wall),
  `side_gap_mm` (the same for the side wall), `box_turn_deg` (the big box's turn from lined up with the walls),
  `small_on` (the small box stands on top: True or False), `small_off_mm` (the small box's centre from the big
  box's centre, seen from above), `sim_time_s` (the simulated time when `run` returned).

## The video's numbers (`sk`)

`sk` is empty: there is no video for this task.
