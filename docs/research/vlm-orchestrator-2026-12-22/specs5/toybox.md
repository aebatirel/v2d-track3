# Task: put the toy block away in the toy box

Take the lid off a toy box by its knob, put the toy block that lies on the table into the box, and put the lid back
on, without dragging the box over the table.

## Scene (randomised each time)

- **Box:** a square box, open at the top, standing on the table, turned by a random angle about the vertical.
  - 7.2-8.2 cm square (outside) and 4.0-4.8 cm tall; walls and floor 4 mm thick.
  - Mass 0.3-0.6 kg. It is not fixed: pushing or dragging it moves it.
  - Its centre is 16-20 cm from the arm's base axis, at an azimuth between -35 and +5 degrees.
  - One colour, at random: red, green, blue or beige.
- **Lid:** at the start it rests on the box, lined up with it (off centre by up to 1.5 mm).
  - A square plate 4 mm thick that overhangs the box's outer faces by 3 mm on every side.
  - Under the plate a square skirt (a flange) 7 mm deep and 2 mm thick hangs into the box's opening. At its top
    edge the skirt's outline is 2 mm smaller than the opening on every side, and its walls lean inward by 20 degrees
    going down (a 2.5 mm lead-in). So the lid sits down on the rim only when it is turned to line up with the box
    (within about 4 degrees; the square lid fits in any of its four quarter turns). Turned further, it rests on the
    rim on its skirt, about 7 mm high and not level.
  - A round knob in the middle of the plate: 18-24 mm across, 16-20 mm tall, dark grey (light grey on a dark grey
    lid).
  - Mass 40-90 g. Yellow, off-white, purple or dark grey.
  - Set down on the table, the lid stands on its skirt's lower edges.
- **Block:** a toy cube lying on the table, turned by a random angle.
  - 2.2-2.7 cm; it fits in the box under the lid's skirt with at least 3 mm to spare.
  - Mass 10-30 g. Blue, orange, green or pink.
  - It lies 12-21 cm from the arm's base axis, at an azimuth between -60 and +40 degrees, its centre at least
    4 cm + half its diagonal away from the lid's outline.
- **Physics:** friction coefficient of the block and of the lid's plate 0.5-0.9 (the same for both).
- **Camera:** looks down at the workspace from a fixed pose. Its calibration error is a few mm.

## Scoring (after `run` returns)

The arm then holds still for 0.5 s more, and the scene is judged.

**Success** needs all of:
- the block is inside the box: its centre inside the box's inner outline (seen from above) and below the rim;
- the lid sits on the box: its plate's underside within 2.5 mm of the rim and level within 3 degrees (possible only
  with the skirt inside the opening, i.e. lined up with the box);
- the box has not been dragged: it moved less than 15 mm and turned less than 8 degrees.

**Failure labels:**

| Label | Meaning |
|---|---|
| `perception` | you return it |
| `unreachable` | you return it |
| `grasp_miss` | you return it |
| `box_moved` | the box moved 15 mm or more, or turned 8 degrees or more |
| `not_placed` | the block lies on the table within 2 cm of where it lay at the start |
| `dropped` | the block lies on the table elsewhere |
| `not_inside` | the block is anywhere else outside the box: e.g. on the lid, on the rim |
| `not_covered` | the block is in the box, but the lid does not sit on it |
| `crash` | your program raised an exception |

The labels are checked in the order of the table (`box_moved` first). A label you return is kept as the failure.

**Measurements reported:**
- `toy_in` (the block is inside the box: True or False), `lid_dz_mm` (the lid plate's underside above the box's
  rim), `lid_tilt_deg` (the lid from level), `lid_yaw_err_deg` (the lid's turn from lined up with the box, 0-45),
  `box_shift_mm` (how far the box moved), `sim_time_s` (the simulated time when `run` returned).

## The video's numbers (`sk`)

`sk` is empty: there is no video for this task.
