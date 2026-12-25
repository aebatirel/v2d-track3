# driverstand: the screwdriver into its stand

**Task.** A screwdriver (a thick octagonal handle, a thin round shaft) lies on its side on the table, pointing anywhere. A
round wooden stand with one hole in the middle of its top stands beside it. Put the screwdriver into the stand, blade
down: it stands upright, the shaft in the hole and the handle resting on the stand's top.

**What makes it hard.** The part lies and must stand: the hand has to pitch by 90 deg with it, with the right end down. The
handle does not fit the hole; the shaft has about 4 mm to spare on each side (plus a 3 mm bevel round the hole).

| Part | Size (random in the range) |
|---|---|
| Screwdriver (free body) | handle 23.5-27 mm across its flats, 5.5-6.6 cm long; shaft 7-9 mm across, 3.6-4.2 cm long; 35-70 g |
| Stand (free body) | 5.8-6.8 cm across, 4.7-5.3 cm high; 350-650 g |
| Hole | the shaft's diameter + 7.6-9.0 mm, down to 4 mm above the table; 3 mm 45-degree bevel |

Screwdriver friction 0.5-0.9. The stand is 23.2-25.8 cm from the base, azimuth -50 to 35 deg (a hand pointing
horizontally outwards at that height reaches no nearer); the screwdriver's handle is 13-21 cm from the base, any yaw, at
least 5.5 cm clear of the stand. Camera and calibration error as in the example tasks. `SKILL` is empty.

**Success (final state, after 0.8 s of standing still).** The blade's tip is inside the hole, at least 80 % of the shaft's
length below the stand's top; the screwdriver leans less than 10 deg from upright; the stand moved less than 15 mm.
**Failure labels:** the program's own; `knocked` (stand tipped more than 20 deg), `not_in_hole`, `stand_moved`, `leaning`.
