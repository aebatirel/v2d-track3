# Task: mug into the basket, handle to +x

Pick up a mug standing on the table and put it into a basket, standing upright, with its handle pointing in the +x
direction (away from the arm's base along x).

## Scene (randomised each time)

- **Mug:**
  - a straight-walled open mug: outer radius 19-26 mm, height 55-70 mm, wall 2.5 mm, mass 20-80 g;
  - a C-shaped handle on its side, at mid-height: it reaches 1.2 x 0.3 x height + 3.5 mm (23-29 mm) beyond the
    outer wall and is 8 mm thick; its direction (the handle's azimuth about the mug's axis) is anywhere in 360°;
  - one of a few plain colours;
  - it stands upright 12-21 cm from the arm's base axis, at an azimuth between -40 and +20 degrees;
  - it is free to move on the table.
- **Basket:** fixed in place in every scene.
  - Its inside is 12 x 12 cm, centred at x = 0.02, y = 0.185 (m), sides along x and y.
  - The floor is 4 mm thick. The walls are 3 cm high and 6 mm thick.
- **Physics:** friction coefficient 0.5-1.1.
- **Camera:** looks down at the workspace from a fixed pose. Its calibration error is a few mm.

## Scoring (after `run` returns)

**Success** needs all of:
- the mug's bottom centre inside the basket's inside (and lower than 3 cm, i.e. on the floor);
- the mug tilted less than 20° from upright;
- the handle within 20° of the +x direction.

**Failure labels:**

| Label | Meaning |
|---|---|
| `perception` | you return it |
| `unreachable` | you return it |
| `grasp_miss` | you return it |
| `dropped` | the mug is not over the basket at all (or you return it) |
| `outside_basket` | the mug is over the basket's outline but not inside it (e.g. on a wall) |
| `tipped` | inside, but tilted 20° or more |
| `handle` | inside and upright, but the handle is more than 20° from +x |
| `crash` | your program raised an exception |

A label you return is kept as the failure.

**Measurements reported:**
- `place_err_mm`: the mug's bottom centre from the basket's centre (xy);
- `handle_err_deg`: the handle's direction from +x;
- `tilt_deg`;
- `sim_time_s`.

## The video

A person, filmed by a camera on their head. 12 frames, evenly spaced over 6.8 s (t = 0.00, 0.60, 1.25, 1.85, 2.45, 3.10, 3.70, 4.35, 4.95, 5.55, 6.20, 6.80 s). The frames follow this text, in order.

[[FRAMES]]

## `sk`

Not used in this task: `run` still receives it, but it holds nothing you need. Take what you need about how to do the task from the video.
