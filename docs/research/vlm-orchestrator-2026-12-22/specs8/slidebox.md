# Task: fetch the block from the sliding-lid box

Slide the lid of a box open by its knob, take out the block that stands inside, stand it on the pedestal beside the
box, and slide the lid closed again, without dragging the box over the table.

## Scene (randomised each time)

- **Box:** a rectangular box standing on the table, closed by a flat lid that slides along the box's long side.
  - 10.5-11.5 cm long, 8.6-9.4 cm wide, 4.2-4.8 cm tall without the lid; walls and floor 4 mm thick.
  - Along each long side a rail 4 mm wide stands on the wall, as tall as the lid is thick (4 mm); the lid runs between
    the rails, its top level with theirs.
  - Mass 1.0-1.8 kg. It is not fixed: pulling or pushing hard moves it.
  - Its centre is 15-18.5 cm from the arm's base axis, at an azimuth between -40 and +10 degrees. Its long side is
    square to the direction to the base within 20 degrees.
  - Brown, teal, off-white or dark red; the lid is a darker shade of the same colour.
- **Lid:** a flat plate as long as the box, closed at the start.
  - It slides out over one end of the box, by 7.8-8.6 cm up to an end stop, and cannot come off. That end is on the left
    or on the right at random (seen from the base).
  - A round knob stands on it, 16-20 mm across, 16-20 mm tall, dark grey. It is on the lid's middle line, its axis 2.4
    cm from one end of the lid: the lid slides out over the end that the knob is near.
  - The slide has dry friction (0.5-1.5 N) and stays where it is left.
- **Block:** a small square block standing upright inside the box, hidden at the start.
  - 1.9-2.2 cm square and 3.0-3.4 cm tall. Mass 10-25 g. White, yellow, black or pink.
  - It stands under the part of the lid farthest from the knob: within 5 mm (along each side) of the middle of the
    opening that appears when the lid is fully open, lined up with the box within 10 degrees.
- **Pedestal:** a square block standing on the table, turned by a random angle.
  - 3.2-3.8 cm square, 2.2-3.0 cm tall. Mass 60-120 g. Blue, green, grey or orange.
  - It stands 12-20 cm from the arm's base axis, at an azimuth between -70 and +50 degrees, at least 3 cm clear of
    the box and of the lid when it is fully open.
- **Physics:** friction coefficient of the block and of the pedestal 0.5-0.9 (the same for both).
- **Camera:** looks down at the workspace from a fixed pose. Its calibration error is a few mm.

## Scoring (after `run` returns)

The arm then holds still for 0.5 s more, and the scene is judged.

**Success** needs all of:
- the block stands on the pedestal: its underside within 3 mm of the pedestal's top, upright within 10 degrees, its
  axis within 10 mm of the pedestal's centre (seen from above);
- the lid is closed: within 5 mm of fully closed;
- the box has not been dragged: it moved less than 15 mm and turned less than 6 degrees.

**Failure labels:**

| Label | Meaning |
|---|---|
| `perception` | you return it |
| `unreachable` | you return it |
| `grasp_miss` | you return it |
| `box_moved` | the box moved 15 mm or more, or turned 6 degrees or more |
| `still_inside` | the block is still in the box |
| `dropped` | the block is neither in the box nor on the pedestal: on the table, on the lid, leaning on something |
| `off_centre` | the block rests on the pedestal, but more than 10 mm off its centre or not upright |
| `not_closed` | the block stands on the pedestal, but the lid is open by more than 5 mm |
| `crash` | your program raised an exception |

The labels are checked in the order of the table (`box_moved` first). A label you return is kept as the failure.

**Measurements reported:**
- `lid_open_mm` (how far the lid is open), `block_where` (`box`, `pedestal`, `table` or `other`), `block_off_mm` (the
  block's axis from the pedestal's centre, seen from above), `block_tilt_deg` (the block from upright),
  `box_shift_mm` (how far the box moved), `sim_time_s` (the simulated time when `run` returned).

## The video's numbers (`sk`)

`sk` is empty: there is no video for this task.
