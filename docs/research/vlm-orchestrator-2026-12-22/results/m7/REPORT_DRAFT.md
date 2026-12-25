## Milestone 7: library v6 and a fairer runner (2026-12-25)

@@HEADLINE@@

Everything here is simulation, in this container (CPU, $0, no model calls, nothing rented). [M] = measured. Plan and hypotheses: PLAN.md, "Milestone 7", fixed
before the code. Library `lib6/` frozen at @@FREEZE@@ (md5 of `__init__.py`: @@MD5@@), robot `smooth6.py` (milestone 6), programs `programs6/`.
toybox, bridge, stove and corner were held out in milestone 5 and are development tasks now: v6 was built on them, so these numbers say what the
library can do, not what a model will do with it on a new task.

### My own programs on v6
Commands: `bash gates7.sh @@DEV@@ 100` (development scenes +100..119) and, once after the freeze, `bash gates7.sh fresh 320` (scenes +320..339, never used).
Median simulated time of the successful scenes.

@@GATES@@

@@H18@@

### Gemma's old programs, unchanged, on both libraries
`swap7.sh`: the programs Gemma 4 31B submitted in milestone 5, only `lib5` replaced by `lib6` in the import; the same 100 new scenes (+400..499), the
same smooth robot, the time limits of the model runs.

@@SWAP@@

@@H19@@

### The runner reads misplaced ACTION lines (H21)
**H21 holds.** Of 448 stored replies of milestones 1-5, 86 had been refused over a misplaced ACTION line; all 86 are read now and the other 362 keep their
verdict (`python3 reply7.py --audit`). New condition `text_v6`: library v6, smooth robot, this reading, no ACTION line = TEST. Older conditions keep
their code path. The whole loop was run offline with a stand-in for the model (`probes/fake_runner7.py`).

### Holding the plate under its rim (H22, the owner's idea)
**H22 is falsified in the simulator.** A finger needs about 16 mm of free height; 9-15 mm are free under the brim. At 10-15 cm from the base the hand
gets under it in 0 of 100 scenes. Pushing the plate 10 cm outwards first, a fingertip does hook the brim and lifts it, but the simulated jaws stop 3.2 mm
apart and the brim is 2.5 mm thick, so nothing is clamped.
The present grip pinches the brim across and stands the plate up while lifting; the weight then rests on the lower finger: 16/16 sampled plates and
16/16 slippery heavy ones (friction 0.25-0.40, 60-120 g), largest shift in the jaws 2.0 mm. The 6 lost plates of milestone 5 had not slipped: the
library misread the picture of the hanging plate and tilted the hand wrongly (fixed in v6).
**What the simulator cannot show:** a plate cracking or bending, worn pads, a real jaw that closes fully. A video of a real plate sliding or snapping decides
whether the rim grip is worth building for the real arm.
**Withdrawn:** `under_rim.json` said a finger fits in 95 of 100 scenes after dragging. It understated the finger's height at the rim by 2-4 mm.
v6 now lists the ways to hold a part, safest first, with a risk and a reason in words (`grips`), and the trace says which was used.

### What was wrong in the library (found while solving the four tasks)
| fault, also in v5 | v6 |
|---|---|
| parts that touch are seen as one | the outline of every part seen or put down is remembered; a part that only moved is not cut |
| a carried part goes straight through a standing neighbour | every known part on the way counts as an obstacle |
| a taken place is accepted | refused, naming the part and the nearest free spot; under 8 mm of room gives a warning in the trace |
| a thin plank reads as a missed grasp and is put down again | squeezed and tested deeper |
| the jaw opens to full width inside a small box and lifts it | it opens as far as there is room |
| a hanging lid or plate is measured up to 7 mm or 70 deg off | measured from its edges; an impossible reading triggers another look |
| knob, burner, mark, fence walls have no name; no turning, no pushing | kinds `knob`, `mark`, `wall`, colours, `turn` (8 of 8 within 2.3 deg), `push` |

### Mistakes of mine in this milestone
- A fix for the dish rack broke the stove (6 of 11 scenes, 20 of 20 before): with a pot on it, it was taken for a rack. The full gate caught it, a smoke test
  would not have. Two full gates were therefore stopped and restarted (`results/m7/aborted/`, `*_dev1`, `*_dev2`).
- `push` is only good for low parts: a 6.2 cm cup was knocked over (0 of 3), so parts over 5.5 cm are refused. To a free point it lands within 6 mm in 10 of
  12 tries on a plate and a small block; one stopped 13 mm short, one overshot by 11 mm. The big box could not be pushed freely from where it stood (0 of 3).
- `push` can sweep the part away on its way in: when the pose above the start point is out of reach, the hand goes there at working height. That is the one corner
  miss on fresh scenes (87336). Known, not fixed: the library is frozen.
