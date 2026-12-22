# Pen trace: run sheet (owner at the arm)

This is the real-arm session from PLAN.md. It takes about an hour at the arm, plus printing, and costs nothing.
Nothing in this kit has run on the real arm yet. It has run on:
- the kit's simulated arm, with the servo model fitted to your arm (`results/pen_sim/`);
- the kit's fake servo bus with your committed calibration (`results/mock_test.txt`, 8/8 scenarios).

The local Claude Code session can drive all of this with you: give it `PROMPT_LOCAL.md`.

## What you need

| Item | Notes |
|---|---|
| The holder | Print `holder/pen_holder_v1_print.stl` (PLA, 4 walls, 40 % infill, standing on the sleeve's end, no supports). See `holder/README.md` |
| A pen | Pigment fineliner, 0.3–0.4 mm tip, round barrel. **Measure the barrel**: the holder is for 9.0 mm. Another size means a new STL (ask) and `pen_d` in `pen_holder.json` |
| A small binder clip | On the barrel; it rests on the holder's top seat and adds weight |
| Sheets | `sheets/sheet_V.pdf` and `sheets/sheet_W.pdf`, A4 landscape, printed at **100 %** (no "fit to page"). Print V twice (a repeat) plus spares. Check that each ruler measures 100 mm; if not, pass `--ruler-mm <what it measures>` |
| Tape | All four edges of the sheet, on a hard, flat table |
| Phone | Photos from straight above |

## Before the session

1. **Pen fit.**
   - Put the pen in the holder by hand. It must slide down under the clip's weight and must not wobble.
   - Set the clip so the pen tip sticks out **35 mm** past the sleeve's lower end when it hangs free.
2. **Sheet placement.**
   - The long edge marked "This long edge toward the robot" faces the robot, **84 mm in front of the base's front
     face**.
   - The tick at the middle of that edge sits on the arm's straight-ahead line.
   - The print on each sheet says the same. Tape all four edges.
3. **The code.**
   - Pull this repository's branch on the laptop.
   - Commands run from the kit's folder, as for the kit's own programs:

```bash
cd ~/Documents/Code/so101-viz/v2d_demo
```

```bash
PY=~/Documents/Code/lerobot/.venv/bin/python
```

```bash
PEN=<path to this repo>/docs/research/pen-trace-2026-12-21/pen.py
```

## The session

1. **Check.** No motion. It checks:
   - packages (including `cv2.aruco`), files and the sheets;
   - the photo measurer, on a synthetic photo;
   - the servos (read only) and that the arm is at rest.

```bash
$PY $PEN --check
```

2. **Rehearsal on the simulated arm.** No hardware; about a minute. It shows every step and measures synthetic
   photos. The `--sim-offsets 1` gives the simulated joints up to 1° of calibration error.

```bash
$PY $PEN --sheet V --sim --sim-offsets 1 --sim-seed 2
```

3. **Dry run on the real arm.** It plans everything and prints the checks; nothing moves.

```bash
$PY $PEN --sheet V
```

4. **Sheet V, for real.** Tape a fresh sheet V and start:

```bash
$PY $PEN --sheet V --execute
```

   1. Type `yes`. The arm rises to the tool pose in front of the base and opens its jaws.
   2. **Holder in.** Hold it from below, sleeve pointing toward you. The tongue goes between the fingertips, with
      the fixed fingertip on the ledge between the two lips. Press Enter. The jaws close in about a second.
      - It checks the gap the jaws stop at. Closing all the way means nothing was gripped: it opens and asks again.
      - When the grip is good, let go and check the pen still slides. Press Enter.
   3. **Touch-off.** At two blank spots, one far from the base and one near, the pen comes down 2 mm at a time.
      - At each step: type `t` and Enter if the pen tip touches the paper, or just Enter if it does not. Watch the
        tip at eye level. "Touches" means it meets the paper and starts to slide up in the sleeve.
      - It then says how much higher or lower the arm really is than its plan, and re-plans for that. Each spot gets
        a dot.
      - If it never touches, it stops before drawing. Check the clip setting and that the pen slides.
   4. **Round 1.** Type `yes`. It draws each line with a cross beyond each end, and four corner crosses, at
      5 mm/s, lifting the pen between strokes. About 3 minutes. Then it parks to the left.
   5. **Photo 1.**
      - From straight above: the whole sheet, all four black markers sharp, no shadow across the lines, no glare.
      - Drag the file into the terminal and press Enter. HEIC from an iPhone is fine on the Mac.
      - It measures the photo, prints each line's error and the corrections, and saves an overlay picture next to
        the log. Look at the overlay: the green traces should sit on your ink.
   6. **Round 2.** Type `yes`. It draws the corrected copies on the cyan copy lines, then an "x" over two of round
      1's crosses (the slip check). About 2 minutes. **Photo 2**, as before.
   7. **Holder out.** The arm brings the holder back to the tool pose.
      - Hold the holder; press Enter; the jaws open.
      - Take it out; press Enter. The arm folds to rest and switches its motors off.
5. **Sheet W.** The same, with `--sheet W` on a fresh sheet W. The pen leans 45° there, like a torch.
6. **Sheet V again** on a fresh sheet, for repeatability.

**Stopping.** Ctrl-C stops the arm where it is, with the motors on and the holder gripped. Then run:

```bash
$PY $PEN --rest --execute
```

It lifts the pen along its axis, brings the holder to the tool pose, opens on your Enter, and folds back. A new
session refuses to start until the arm is back at its saved rest pose.

Later, from a saved round-1 measurement, without redoing round 1:

```bash
$PY $PEN --sheet V --execute --round 2 --measured <run folder>/photo1_r1.json
```

Only do this if the sheet has not moved.

## What gets saved

Every run writes `home_calib/runs/<time>_pen_<sheet>/` in the kit folder. Please give the whole folder to the
cloud session, or let the local session commit it:
- `run.json`: every command, encoder reading, answer and grip reading;
- the photos' measurements (`photo1_r1.json`, `photo2_r2.json`);
- the overlay pictures;
- the photos themselves (`photo1`, `photo2`, copied from where you dragged them from).

## What to expect

The **predictions** are in PLAN.md (P1–P5):
- **Round 1, uncorrected.** Lines are expected off by roughly 1–3 mm with good calibration, more with worse.
- **Round 2 copies.** With the two-point correction, about 0.13–0.43 mm median.

**In the simulation** (`results/pen_sim/`):
- With about 0.5° calibration error, sheet V's copies landed 0.03–0.12 mm from their targets.
- Sheet W's were 0.1–1.9 mm, because its end crosses disagreed with its start crosses.
- The x-over-+ slip check read 0.7–1.5 mm with nothing slipping. The arm's error depends on which way it moves.
  So the check only flags above 2 mm, and the copies are the finer test.

## Changes from PLAN.md made while building

| What | Why |
|---|---|
| **Touch-off before round 1** (new) | In the simulation, 2° joint errors lifted the pen 2 mm off the paper: no stroke drew. The gravity-fed pen tolerates the arm being lower (it slides up), not more than 10 mm higher. Offline, a depth varying linearly with the distance from the base fits the height error from random ±2° joint errors to within 0.2 mm on V and 3.4 mm on W |
| **Slip check flags at 2 mm** (was 0.3 mm, "redo") | The simulation reads 0.7–1.5 mm with no slip (above). Provisional until the real arm shows its own spread |
| **Round 2 leaves out copies it cannot reach** | With 2° errors, L3 was drawn 13 mm off; its corrected copy fell 164 mm from the base, nearer than a vertical pen reaches |
| **Sheet W's S2 at 270 mm** (was 285) | Reach with the real joint ranges. PLAN.md's predictions for S2 were made at 285 mm |
| **Markers moved in; labels 10 mm from lines; no corner-cross labels** | A cross drawn 4 mm off spoiled a marker, and one drawn 8 mm off landed on its label |
| **`--rest` and the start check** | They use the saved rest pose. The kit's own test (the arm low over the table) is also true while the pen draws, so a stopped run could have been taken for "at rest" (found by the mock-arm test) |

## Open choices (yours)

- **The pen's barrel diameter.** The holder is for 9.0 mm.
- **The tongue width.**
  - It is taken from the kit's model of the jaws: 9.8 mm between the fingertips, which reads 12 mm in the kit's
    pad-to-pad measure.
  - If the real jaws stop elsewhere, pen.py refuses the grip and says where they stopped.
  - Fix it in `pen_holder.json` (`jaw_gap`) or with a new print.
- **The lean side.** +y, to the robot's left, by default. The mirror STL is for −y.
- **The clip.** On the barrel above the sleeve, as planned. If the pen tilts, try it lower.

## Safety

- Keep hands out of the arm's way while it moves. Ctrl-C stops it.
- The holder goes in and out only at the raised tool pose. Never fold the arm to rest with the holder in: the pen
  would hit the table.
- Have someone who knows the arm look over the holder before you leave it running.

## Files in this kit

| File | What |
|---|---|
| `pen.py` | The program (real arm, dry run, `--sim`, `--rest`, `--check`) |
| `pen_kin.py` | The holder on the kit's arm model and the planner: IK, strokes, lifts, rounds, checks |
| `pen_layout.py` | The sheets' geometry (lines, crosses, copies, markers, touch-off spots) and the corrections |
| `measure.py` | Photo → rectified sheet → line and cross errors → corrections → JSON and an overlay picture. It can also be run on its own: `python measure.py <photo> --round 1` (see its docstring) |
| `make_sheets.py` | Makes `sheets/sheet_{V,W}.pdf` and their previews |
| `synth.py`, `measure_test.py` | Synthetic phone photos and the measurer's validation (`results/measure_test/`) |
| `test_pen_real.py` | The real-arm path on the kit's fake servo bus (`results/mock_test.txt`) |
| `holder/` | The holder's STLs and parametric source (`holder/README.md`) |
| `results/pen_sim/` | Simulated sessions: console output, run log (gz), photo measurements and overlays |
| `PROMPT_LOCAL.md` | The prompt for the local session that drives the arm |
