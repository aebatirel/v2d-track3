# Task: shape sorter

Put a cube and a cylinder into a toy shape-sorter box, each through the hole of its own shape in the box's lid.

## Scene (randomised each time)

- **Shape-sorter box:** a closed box standing on the table. Its lid has two holes side by side along the box's long
  axis: a round one and a square one. Which end of the box has which hole is random.
  - Outside 13.8-14.6 cm long and 7.4-7.8 cm wide; the lid's top 4.4-4.7 cm above the table. Lid 5 mm thick, walls
    5 mm, floor 4 mm. Inside, one open space under both holes.
  - Each hole is centred in its half of the lid. The round hole's diameter is the cylinder's + 4 mm (it is a
    20-sided polygon; that is its width across the flats); the square hole's side is the cube's edge + 4 mm, its
    sides parallel to the box's sides. Around the top edge of each hole: a 45 degree bevel 2 mm wide.
  - Mass 0.3-0.5 kg. It is not fixed: a push moves it.
  - Its centre is 17-20 cm from the arm's base axis, at an azimuth between -40 and +10 degrees; its long axis is
    within 30 degrees of square to the direction from the base. Both holes' centres are 13-21.5 cm from the base axis.
- **Cube:** edge 3.0-3.4 cm, standing on a face, turned by a random angle about the vertical.
- **Cylinder:** standing on one of its ends. Diameter: the cube's edge + 6 mm (3.6-4.0 cm); height 2.6-3.2 cm.
- **Both pieces:** mass 15-45 g each. Each lies 12-21 cm from the arm's base axis, at an azimuth between -70 and +40
  degrees, at least 6 cm from the box and at least 9 cm from the other piece.
- **Colours:** the box, the cube and the cylinder have three different colours, at random from yellow, blue, red and
  green.
- **Each piece fits only through its own hole:** the cylinder is 2 mm wider than the square hole; the cube's face
  diagonal is at least 2.4 mm longer than the round hole is wide. The cube goes through the square hole only when it
  is lined up with it (turned within about 7-8 degrees of the hole's sides).
- **Physics:** the pieces' friction coefficient 0.5-0.9.
- **Camera:** looks down at the workspace from a fixed pose. Its calibration error is a few mm.

## Scoring (after `run` returns)

The arm then holds still for 0.5 s more, and the scene is judged.

**Success** needs all of:
- the cube is inside the box: its centre inside the box's walls (2 mm tolerance) and below the lid's underside;
- the cylinder is inside the box, the same way;
- the box has not been tipped over (its tilt at most 20 degrees). Moving the box over the table is allowed.

**Failure labels:**

| Label | Meaning |
|---|---|
| `perception` | you return it |
| `unreachable` | you return it |
| `grasp_miss` | you return it |
| `knocked` | the box is tipped more than 20 degrees |
| `stuck` | a piece is over the box but not inside it: on the lid, or caught in a hole |
| `dropped` | a piece lies away from the box, more than 2 cm from where it was at the start |
| `not_inserted` | otherwise: a piece is still where it was at the start (within 2 cm) |
| `crash` | your program raised an exception |

The labels are checked in the order of the table (`knocked` first). A label you return is kept as the failure.

**Measurements reported:**
- `n_in` (pieces inside the box: 0-2), `cube_in` and `cyl_in` (True or False), `box_shift_mm` (how far the box
  moved), `sim_time_s` (the simulated time when `run` returned).

## The video's numbers (`sk`)

`sk` is empty: there is no video for this task.
