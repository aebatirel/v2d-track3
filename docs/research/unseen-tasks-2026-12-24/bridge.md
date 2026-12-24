# Bridge (`bridge.py`)

**Scene.** Two equal square pillars and a plank lie on the table. The pillars stand too far apart for the plank to
reach across.

**Task.** Build a bridge: move the pillars (one is enough) so that they stand with a passage of at least 45 mm
between them, and lay the plank on both, covering both pillars' tops and running over their middles.

**Success** (scored from the final state, 1 s after the program returns): both pillars upright (within 5 deg) on the
table; the plank level (within 5 deg) with its underside within 3 mm of both pillars' tops; each pillar's middle within
10 mm of the plank's centre line; neither pillar sticks out past the plank's end by more than 2 mm; at least 45 mm
free between the pillars (measured along the plank).

**Failure labels.** The program's own label, else `toppled`, `not_spanning`, `off_line`, `not_covering`,
`passage_narrow`.

**Randomisation**

| what | range |
|---|---|
| pillar side, height (both the same), mass (each) | 28-33 mm, 38-48 mm, 30-70 g |
| plank length, width, thickness, mass | 132-145 mm, 25-30 mm, 20-24 mm, 30-70 g |
| friction | 0.4-0.9 |
| pillar positions | 13-21 cm from the base axis, -60 to 40 deg; centres at least plank length + 5 mm apart |
| plank position | middle 13-20 cm from the base axis, -60 to 40 deg; at least 5.5 cm free between it and a pillar |
| yaw of all three | uniform |
| camera | the kit's `true_camera` calibration error, as in the example tasks |

`SKILL` is empty.
