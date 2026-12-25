# Task: put the cube into the chest

Swing the hinged lid of a small chest open by its knob, put the cube that lies on the table into the chest, and swing
the lid shut.

## Scene (randomised each time)

- **Chest:** a rectangular box fixed to the table, its front towards the arm.
  - 5.8-6.6 cm deep (from the front to the back), 8.0-9.2 cm wide, 3.6-4.2 cm tall without the lid; walls and floor
    4 mm thick.
  - The middle of its front face is 11.5-13.5 cm from the arm's base axis, at an azimuth between -35 and +5 degrees;
    the front faces the base within 8 degrees.
  - Brown, blue, red or green; the lid is a lighter shade.
- **Lid:** a flat plate 4 mm thick, shut at the start. It overhangs the chest's front and sides by 3 mm.
  - It is hinged along the back top edge of the chest (the edge farthest from the base): it cannot be lifted off, only
    swung up and back about that edge, from 0 (shut, flat) to 110 degrees (an end stop, leaning back past upright).
  - The hinge is stiff: the lid stays at whatever angle it is left at. Moving it takes about 1 N or less at the knob.
  - Mass 25-45 g.
- **Knob:** a ball on a thin stem (6 mm across), standing on the lid.
  - The ball is 15-18 mm across, its centre 6.5 mm + its radius above the lid's top. Pale yellow or black.
  - It is on the lid's middle line, its axis 1 cm from the lid's front edge.
  - The ball is smooth: held between the jaws it can turn there, so the gripper does not have to turn with the lid.
- **Cube:** a cube lying on the table, turned by a random angle.
  - 2.0-2.4 cm. Mass 10-25 g. Blue, orange, white or pink.
  - It lies 12-20 cm from the arm's base axis, at an azimuth between -70 and +50 degrees, at least 3.5 cm clear of the
    chest.
- **Physics:** friction coefficient of the cube 0.5-0.9.
- **Camera:** looks down at the workspace from a fixed pose. Its calibration error is a few mm.

## Scoring (after `run` returns)

The arm then holds still for 0.5 s more, and the scene is judged.

**Success** needs all of:
- the cube is inside the chest: its centre inside the chest's inner outline (seen from above) and below the rim;
- the lid is shut: within 5 degrees of flat.

**Failure labels:**

| Label | Meaning |
|---|---|
| `perception` | you return it |
| `unreachable` | you return it |
| `grasp_miss` | you return it |
| `not_placed` | the cube lies on the table within 2 cm of where it lay at the start |
| `dropped` | the cube lies on the table elsewhere |
| `not_inside` | the cube is anywhere else outside the chest: e.g. on the lid, on the rim |
| `not_closed` | the cube is in the chest, but the lid is not shut |
| `crash` | your program raised an exception |

The labels are checked in the order of the table. A label you return is kept as the failure.

**Measurements reported:**
- `block_in` (the cube is inside the chest: True or False), `lid_deg` (the lid's angle: 0 = shut), `sim_time_s` (the
  simulated time when `run` returned).

## The video's numbers (`sk`)

`sk` is empty: there is no video for this task.
