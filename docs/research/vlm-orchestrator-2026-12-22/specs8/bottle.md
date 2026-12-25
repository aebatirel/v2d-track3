# Task: stand the bottle on the coaster

A small cube sits on a coaster, and a bottle lies on its side on the table. Take the cube off the coaster, then stand
the bottle upright on the coaster, neck up.

## Scene (randomised each time)

- **Bottle:** a round body with a narrower round neck at one end, lying on its side on the table.
  - Body 2.6-3.2 cm across and 7.0-8.0 cm long; neck 1.3-1.7 cm across and 1.8-2.4 cm long, on the body's axis. The
    foot (the end of the body without the neck) is flat.
  - Mass 30-60 g, its centre of mass 42 % of the bottle's length from the foot.
  - The body is green, brown, blue or off-white; the neck is a lighter green or brown, white or red.
  - The middle of its body is 13-20 cm from the arm's base axis, at an azimuth between -70 and +55 degrees. The neck
    points in any direction.
- **Coaster:** a flat round disc fixed to the table.
  - 5.8-6.6 cm across, 8-10 mm tall. Tan, black, red or grey.
  - Its centre is 24.3-26.2 cm from the arm's base axis, at an azimuth between -35 and +20 degrees. Its edge is at least
    2.5 cm from the bottle.
- **Cube:** a cube sitting on the coaster, within 4 mm of its centre, turned by a random angle.
  - 2.0-2.4 cm. Mass 10-25 g. Yellow, light blue, white or purple.
- **Physics:** friction coefficient of the bottle and of the cube 0.5-0.9 (the same for both). The bottle rolls easily
  when it is pushed sideways.
- **Camera:** looks down at the workspace from a fixed pose. Its calibration error is a few mm.

## Scoring (after `run` returns)

The arm then holds still for 1 s more, and the scene is judged.

**Success** needs all of:
- the bottle stands on the coaster, neck up: its axis within 8 degrees of vertical, its foot within 3 mm of the
  coaster's top and centred within 12 mm of the coaster's centre;
- the cube is off the coaster (anywhere else).

**Failure labels:**

| Label | Meaning |
|---|---|
| `perception` | you return it |
| `unreachable` | you return it |
| `grasp_miss` | you return it |
| `not_moved` | the bottle still lies within 3 cm of where it lay at the start |
| `upside_down` | the bottle stands on its neck |
| `fallen` | the bottle does not stand: it lies or leans by more than 15 degrees |
| `off_coaster` | the bottle stands neck up, but not on the coaster, not centred on it, or leaning by 8-15 degrees |
| `not_cleared` | the bottle stands on the coaster, but the cube is still on it too |
| `crash` | your program raised an exception |

The labels are checked in the order of the table. A label you return is kept as the failure.

**Measurements reported:**
- `bottle_tilt_deg` (the bottle's axis from upright: 0 = standing neck up, 90 = lying, 180 = on its neck),
  `bottle_off_mm` (the middle of its foot from the coaster's centre, seen from above), `bottle_z_mm` (the middle of its
  foot above the coaster's top), `cube_off_mm` (the cube's centre from the coaster's centre, seen from above),
  `sim_time_s` (the simulated time when `run` returned).

## The video's numbers (`sk`)

`sk` is empty: there is no video for this task.
