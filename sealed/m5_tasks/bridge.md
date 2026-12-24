# Task: build a toy bridge

Build a bridge from two pillars and a plank: stand the two pillars at a suitable distance from each other and lay
the plank across their tops, so that it rests on both with a clear gap of at least 4 cm between the pillars.

## Scene (randomised each time)

- **Pillars:** two identical wooden blocks, square in section, standing on end on the table, each turned by a
  random angle about the vertical.
  - 2.6-3.0 cm square and 3.5-4.5 cm tall (both the same).
  - Mass 20-50 g each.
  - Each stands 12-22 cm from the arm's base axis, at an azimuth between -60 and +40 degrees.
  - Their centres are at least the plank's length + 2 cm apart (and at most 25 cm), so the plank cannot reach
    across them where they stand.
- **Plank:** a long flat block lying flat on the table, turned by a random angle.
  - 12-14 cm long, 2.4-3.0 cm wide, 1.0-1.4 cm thick.
  - Mass 15-40 g.
  - Its centre is 13-21 cm from the arm's base axis, at an azimuth between -60 and +40 degrees. Its outline is at
    least 3 cm + half a pillar's diagonal from each pillar's centre.
- **Colours:** the pillars share one colour and the plank has another, both drawn from red, blue, yellow, green,
  orange and purple.
- **Physics:** friction coefficient 0.5-0.9 (all three blocks the same).
- **Camera:** looks down at the workspace from a fixed pose. Its calibration error is a few mm.

## Scoring (after `run` returns)

The arm then holds still for 1 s more, and the scene is judged.

**Success** needs all of:
- both pillars stand upright, within 8 degrees (standing on either end counts);
- the plank rests on both pillars: each pillar's top centre lies under the plank's outline (seen from the plank),
  and the plank's underside is within 4 mm of each pillar's top;
- the plank is level, within 8 degrees;
- the clear gap between the two pillars, measured along the plank, is at least 4 cm.

**Failure labels:**

| Label | Meaning |
|---|---|
| `perception` | you return it |
| `unreachable` | you return it |
| `grasp_miss` | you return it |
| `toppled` | a pillar is more than 8 degrees from upright |
| `gap_too_small` | the plank rests on both pillars, but the gap between them is under 4 cm |
| `not_placed` | the plank lies flat on the table within 2 cm of where it lay at the start |
| `dropped` | the plank lies flat on the table elsewhere |
| `not_spanning` | the plank is anywhere else: on one pillar only, leaning on a pillar, not level |
| `crash` | your program raised an exception |

The labels are checked in the order of the table (`toppled` first). A label you return is kept as the failure.

**Measurements reported:**
- `on_both` (the plank rests on both pillars and is level: True or False), `gap_mm` (the clear gap between the
  pillars along the plank), `plank_tilt_deg` (the plank from level), `max_pillar_tilt_deg` (the more tilted
  pillar, from upright), `sim_time_s` (the simulated time when `run` returned).

## The video's numbers (`sk`)

`sk` is empty: there is no video for this task.
