# Task: plate into the dish rack

Pick up a plate lying on the table and put it into a free slot of a dish rack, standing on its edge, without
knocking out the plates already in the rack.

## Scene (randomised each time)

- **Plate:** a toy plate lying flat on the table, face up: a flat well and a brim around it.
  - Diameter 9.5-12 cm, total height (depth) 1.2-1.8 cm, material 2.5 mm thick; the brim is at least 1.2 cm wide.
  - Mass 15-35 g. Magenta.
  - It lies 15-20 cm from the arm's base axis, at an azimuth between -55 and -28 degrees.
- **Dish rack:** fixed in place.
  - A floor (its top 8 mm above the table) with low walls around it, and a row of 3 or 4 slots between thin fins
    across the row: fins 3 mm thick and 40-50 mm tall above the floor. Each slot is for one plate standing on its
    edge, with 1.0-1.6 cm of room beside a plate. Inside width across the row: the plate's diameter + 1.5-3 cm. The
    walls' tops are 8-15 mm above the fins' tops. Cyan.
  - The row of slots points away from the arm's base, along an azimuth between 0 and 18 degrees (set-up error: the
    row's direction is within 3 degrees of the radial direction, and its line within 6 mm of the base axis). The
    nearest slot's centre is 24.5-27 cm from the base; the farthest at most 35.5 cm.
  - 0, 1 or 2 of the farthest slots already hold a plate of the same kind, standing on its edge and leaning a little
    (2-6 degrees) away from the base.
- **Physics:** plate friction coefficient 0.45-0.8.
- **Camera:** looks down at the workspace from a fixed pose. Its calibration error is a few mm.

## Scoring (after `run` returns)

**Success** needs all of:
- the plate stands in a slot that was free:
  - its lowest rim point within 8 mm of the rack's floor;
  - its face within 30 degrees of vertical;
  - facing along the row (its axis within 30 degrees of the row's direction);
- every plate that was in the rack is still in its slot, standing.

**Failure labels:**

| Label | Meaning |
|---|---|
| `perception` | you return it |
| `unreachable` | you return it |
| `grasp_miss` | you return it |
| `dropped` | the plate is not over the rack's inside |
| `not_in_slot` | inside the rack but not standing in a slot (e.g. lying on the fins) |
| `tilted` | in a free slot but more than 30 degrees from vertical, or more than 30 degrees off the row |
| `shared_slot` | in a slot that already held a plate |
| `knocked` | another plate left its slot or fell |
| `crash` | your program raised an exception |

A label you return is kept as the failure.

**Measurements reported:**
- `slot` (0 = the nearest to the base; None if in none), `lean_deg` (the plate's face from vertical), `yaw_deg`
  (its axis from the row), `bottom_mm` (its lowest point above the rack's floor), `across_mm` (its centre from the
  row's line), `n_pre` (plates already in the rack), `sim_time_s`.

## The video's numbers (`sk`)

People putting dishes into a plastic dish rack (a pot and a cup; episodes 27 and 12, 13 as a check). Heights are
divided by the dish's height (pot 13.1 cm, cup 16.7 cm; for a plate standing on its edge, use its diameter).
- `clearance_at_enter_over_dish_height`: the dish's clearance above the rack when it starts to come over the rack.
- `peak_clearance_over_dish_height`: the highest clearance during the carry.
- `turn_start_over_carry`, `turn_end_over_carry`: when the dish's turn (to its final orientation) starts and ends,
  as fractions of the carry; `turn_done_before_final_descent_min`: the turn is done before the final descent.
- `hover_clearance_over_dish_height`: the clearance just before the final descent.
- `final_descent_speed_mps`, `last_5cm_s`: the final descent's speed and the duration of its last 5 cm.
- `release_wait_s`: how long the hand stayed after the dish was down, before letting go.
- `peak_speed_mps`: the carry's peak speed.
