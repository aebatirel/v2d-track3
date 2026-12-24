# Ring stacker (`ring_stacker.py`)

**Scene.** A ring-stacker toy: a stand (a round base plate with an upright, round-tipped peg in its middle) and two
flat rings of clearly different outside diameters, lying on the table.

**Task.** Put both rings on the peg: the larger ring first, so that it lies on the base plate, then the smaller one,
so that it lies on the larger.

**Success** (scored from the final state, 1 s after the program returns): both rings are around the peg; the larger
ring's underside is within 3 mm of the base plate's top and the smaller ring's within 3 mm of the larger ring's top;
both tilted less than 5 deg; the stand tilted less than 5 deg and pushed less than 3 cm.

**Failure labels.** The program's own label, else `knocked`, `not_threaded`, `wrong_order`, `not_seated`.

**Randomisation**

| what | range |
|---|---|
| larger / smaller ring, outside diameter | 48-54 mm / 36-41 mm |
| ring height, mass (each ring) | 18-21 mm, 15-45 g |
| peg diameter, tip height | 13-16 mm, 52-58 mm above the table |
| hole radius minus peg radius (both rings) | 5.5-6.5 mm |
| base plate diameter, thickness | 66-76 mm, 7-9 mm |
| stand mass (free body) | 0.3-0.5 kg |
| ring friction | 0.4-0.9 |
| stand position | 15-20 cm from the base axis, -45 to 20 deg |
| ring positions | 13-21 cm, -60 to 35 deg; at least 4.5 cm between any two parts |
| camera | the kit's `true_camera` calibration error, as in the example tasks |

`SKILL` is empty. Modelling detail: each ring rests on four 0.4 mm feet, which keeps the number of contacts small.
