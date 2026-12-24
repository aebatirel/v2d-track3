# Task: pot on the stove, burner on

Put the pot that stands on the table onto the burner of a toy stove, and turn the stove's knob until its pointer
points at the red mark beside it.

## Scene (randomised each time)

- **Stove:** a flat toy stove top lying on the table, fixed in place, its front edge turned towards the arm.
  - A slab 18-20 cm wide, 11-13 cm deep (from its front edge back) and 12-16 mm thick. One colour, at random: white,
    mid grey, light grey or beige.
  - The middle of its front edge is 11.5-13.5 cm from the arm's base axis, at an azimuth between -22 and +8 degrees;
    the front edge faces the base within 10 degrees.
- **Burner:** a black disc on the stove top, 3.0-3.5 cm in radius and 3 mm tall. Its centre is 0.5-1.5 cm behind the
  middle of the stove (counted from the front edge back) and 1.0-2.5 cm to one side of the stove's middle line.
- **Knob:** on the other side of the stove's middle line, near the front edge: its axis 2.5-3.0 cm from the front
  edge and 4.5-5.5 cm from the middle line.
  - A round base 2.8-3.4 cm across and 6 mm tall; on top of it a grip bar across the base: 6-8 mm thick, 12-15 mm
    tall, as long as 0.75-0.85 of the base's diameter. Both dark grey.
  - A white pointer nose sticks out 5 mm from the base's rim at one end of the grip bar (5 mm wide, as tall as the
    base). The pointer is the direction from the knob's axis through the nose.
  - It turns about its vertical axis, from -165 to +165 degrees from its OFF direction (the pointer towards the
    stove's front edge), with end stops there. It has dry friction (0.01-0.03 N m) and stays where it is left.
  - At the start the pointer is within 25 degrees of OFF.
- **Mark:** a red dot on the stove top, 6 mm across and 4 mm tall, its centre 10 mm outside the knob base's rim.
  It is 70-140 degrees from where the pointer starts, measured the shorter way round, and within 150 degrees of
  OFF (so the shorter way never passes an end stop).
- **Pot:** an open cylinder (a small saucepan without a handle) standing on the table.
  - 5.6-6.8 cm across (outside), 3.5-4.5 cm tall, wall and bottom 3 mm thick.
  - Mass 60-150 g. Steel grey, red, blue or yellow.
  - It stands 12-21 cm from the arm's base axis, at an azimuth between -60 and +40 degrees, its edge at least 3.5 cm
    from the stove.
- **Physics:** pot friction coefficient 0.5-0.9.
- **Camera:** looks down at the workspace from a fixed pose. Its calibration error is a few mm.

## Scoring (after `run` returns)

The arm then holds still for 0.5 s more, and the scene is judged.

**Success** needs all of:
- the pot stands on the burner: its centre within 15 mm of the burner's centre (seen from above), its bottom within
  4 mm of the burner's top, upright within 10 degrees;
- the knob's pointer points at the mark: within 12 degrees.

**Failure labels:**

| Label | Meaning |
|---|---|
| `perception` | you return it |
| `unreachable` | you return it |
| `grasp_miss` | you return it |
| `knocked` | the pot tipped over (more than 30 degrees from upright) |
| `not_placed` | the pot stands on the table within 2 cm of where it stood at the start |
| `off_burner` | the pot stands upright on the stove top, but not on the burner: its centre more than 15 mm from the burner's centre |
| `dropped` | the pot is anywhere else: on the table elsewhere, tilted on something |
| `not_turned` | the pot is on the burner, but the knob is within 10 degrees of where it started |
| `wrong_setting` | the pot is on the burner and the knob was turned, but it is more than 12 degrees from the mark |
| `crash` | your program raised an exception |

The labels are checked in the order of the table (`knocked` first; then the pot's three labels; then the knob's
two). A label you return is kept as the failure.

**Measurements reported:**
- `pot_off_mm` (the pot's centre from the burner's centre), `pot_tilt_deg` (the pot from upright), `knob_deg` (the
  knob's angle from OFF, counter-clockwise seen from above), `target_deg` (the mark's angle from OFF, the same way),
  `knob_err_deg` (between the two), `sim_time_s` (the simulated time when `run` returned).

## The video's numbers (`sk`)

`sk` is empty: there is no video for this task.
