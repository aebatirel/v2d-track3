# Bottle: stand a fallen bottle up in its coaster

**Task.** A small bottle (a round body, a narrower neck with a cap at one end) has fallen over and lies on the table,
pointing anywhere. A bottle coaster (a shallow round dish with a low wall, a little wider than the bottle) stands
farther out. Pick the bottle up, turn it upright, neck up, and stand it inside the coaster. Do not shove the coaster.

**Facts a program may be told.** The coaster's floor is 4 mm thick. There are no video numbers (`SKILL` is empty).

**Why it is more than pick and place.** The bottle has to be turned by 90 deg about a horizontal axis while held. The
arm can do that only one way (the hand pitching up to point away from the base), so the neck must first be swung round
to point away from the base: the grasp has to be chosen for the later turn. It then goes into a dish with 5-7 mm of
play around it, with the hand horizontal.

**Success** (`finish`, 1 s after the program returned), all of:
- the bottle stands neck up within 4 deg of vertical;
- its bottom is on the coaster's floor (within 2.5 mm) and inside the coaster's wall (axis offset at most the play
  + 1.5 mm);
- the coaster is within 20 mm of where it was.

Failure labels: the program's own label, else `upside_down`, `not_upright`, `not_in_coaster`, `coaster_moved`, in that
order.

**Randomised per scene.**

| what | range |
|---|---|
| bottle body | radius 1.7-2.1 cm, length 7.0-8.0 cm |
| neck and cap | radius 0.75-0.95 cm (cap 1 mm more), length 2.0-2.7 cm |
| bottle place | its middle 14-20 cm from the base axis, azimuth -60 to 50 deg; the neck in any direction |
| bottle mass, friction | 40-100 g, 0.4-0.9, with a little rolling friction (it lies still, a push rolls it) |
| coaster | inside radius = bottle radius + 5-7 mm, wall 4 mm thick and 1.3-1.7 cm high, 80-160 g |
| coaster place | 26.5-29.5 cm from the base axis, azimuth -35 to 25 deg |
| free table | at least 3.5 cm between bottle and coaster |
| colours | bottle, cap, coaster |
| camera calibration error | as in the example tasks (`true_camera`) |
