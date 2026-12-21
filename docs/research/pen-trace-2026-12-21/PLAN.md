# Real pen trace: plan (21 Dec 2026)

**Goal.** Check on the owner's real SO-101 what the seam test (`../seam-2026-12-21/README.md`) found in simulation:
- how closely the arm follows a seam path with a light tool in a 45° holder;
- how much of the error is calibration;
- which correction removes it.

A pen stands in for the torch or iron, and the drawing is the record of where it went.

**Status:** plan only. Nothing has run on the real arm. The predictions below come from `pen_predict.py` (kit
model and simulated rig, CPU, $0, 55 s plus 154 s for the reach map). The program, printable sheets, holder and
photo-measuring script are not built yet (section 8).

Tags: [M] measured in simulation; [A] assumed; [H] hypothesis, with the result that would falsify it.

## 1. Design in one paragraph

A printed holder clamped in the jaws carries a fineliner in a sleeve bent 45° sideways.
- **Gravity-fed pen.** The pen slides freely in the sleeve and rests on the paper under its own weight plus a binder
  clip. A height error of up to about ±10 mm does not lift it or jam it.
- **What the mark records.** The mark is where the pen's axis meets the paper. On sheet V the pen is vertical, so a
  height error cannot move the mark at all: the drawing records only the sideways position. Sheet W holds the pen
  along the seam test's torch axis (45° work angle, 10° push), which gives the welding poses.
- **Round 1 (uncorrected).** On each sheet the arm draws, using the kit's calibration:
  - a cross 6 mm beyond each end of every line;
  - four corner crosses on sheet V;
  - every line once, uncorrected, at 5 mm/s.
- **Measuring round 1.** A phone photo is rectified with the sheet's printed markers. The script then measures each
  drawn mark against the printed one next to it, so the measurement does not depend on how precisely the sheet was
  placed. That gives:
  - the arm's error along every line;
  - the error at every cross.
- **Scoring corrections offline.** Every correction method can be scored from that one drawing: the error left
  after a correction is the measured error minus what the correction predicts.
- **Round 2 (corrected).** The arm draws a corrected copy of each line 12 mm to one side. This checks that applying
  the correction really works on the arm.

## 2. Hypotheses and predictions

The predictions come from 400 random draws for each calibration level. Each draw:
- adds random offsets (σ per joint) to the five joints;
- adds holder errors: 0.5 mm in position and 1° in tilt (σ) [A];
- adds 0.15 mm of photo-measurement noise [A];
- includes the tracking error of the kit's `Executor` with the fitted servo model, one simulated run per line.

The real arm's σ is unknown. The kit's own step 1 says the jaw tip reads the table "within about 1 cm", and the
experiment measures σ itself (P5).

The table gives the predicted median cross-track error [M], as a range over the lines (V: 4 lines, W: 3 lines).
Corrections:
- **rigid:** the sheet's position and turn fitted to all its crosses;
- **one-point:** shift by the error at the line's start cross;
- **two-point:** shift, turn and stretch from the start and end crosses;
- **map:** a quadratic correction fitted to the other lines' crosses and the corners (sheet V only).

| σ per joint | none | rigid | one-point | two-point | map (V) |
|---|---|---|---|---|---|
| 0.5° | V 1.5–2.1, W 2.2–3.5 | V 0.3–0.8, W 1.5–1.7 | V 0.3–0.4, W 0.3–0.4 | **V 0.13–0.22, W 0.18–0.32** | 0.15–0.26 |
| 1° | V 2.8–3.8, W 3.8–6.6 | V 0.4–1.5, W 2.4–2.9 | V 0.5, W 0.5–0.6 | **V 0.14–0.23, W 0.19–0.32** | 0.17–0.46 |
| 2° | V 6–8, W 7–14 | V 0.7–2.9, W 4.4–5.4 | V 0.9–1.0, W 0.9–1.2 | **V 0.15–0.23, W 0.22–0.32** | 0.19–0.81 |
| 4° | V 12–15, W 15–30 | V 1.5–6, W 9–11 | V 1.8–2.0, W 1.8–2.4 | **V 0.19–0.26, W 0.30–0.43** | 0.36–1.6 |

All values are in mm.

- The worst point on a line after the two-point correction is 0.4–1.3 mm (median over draws), whatever σ is. The
  servo tracking sets it, not calibration: the tracking error alone is 0.05–0.41 mm median and 0.6–1.9 mm max
  [M, fitted servo model].
- The near seam can only be drawn on sheet W. With the pen vertical, wrist flex runs out within about 16.5 cm of the
  base (red dots in the figure below).

Each hypothesis below says what would falsify it:

- **P1 (H1 of the seam test): with a one-point touch-off, median ≤ 1 mm on a 60 mm line.**
  - Predicted 0.3–0.6 mm if σ ≤ 1°, about 1 mm at 2°, about 2 mm at 4°.
  - Falsified if the one-point median is above 2 mm on 2 or more of the 4 V lines.
- **P2: with the two-point correction, median ≤ 0.5 mm on every line, whatever the calibration.**
  - Falsified if any line exceeds 0.5 mm. That would mean errors the model lacks: pen drag, holder play, backlash,
    or calibration errors that are not smooth.
- **P3: a correction measured in round 1 works when it is applied in round 2.**
  - Falsified if a corrected copy's measured median is more than 0.5 mm off the round-1 prediction on 2 or more
    lines. That would point to direction- or history-dependent errors, such as backlash or holder slip.
- **P4 (H2 of the seam test): the real servos stick and slip more than the fitted model.**
  - The model predicts a 1 s speed CV of 3.6–7.7 % (V) and 3.8–15 % (W, worst on S1).
  - The hypothesis is falsified if the real 1 s CV is at most 10 % on the V lines.
- **P5 (measurement, not a hypothesis): the arm's calibration level.**
  - The crosses' spread after the rigid fit grows with σ:
    - sheet V: 0.7, 1.3, 2.6 and 5.4 mm for σ = 0.5, 1, 2 and 4°;
    - sheet W: 1.8, 3.1, 6.1 and 12 mm.
  - The real spread therefore gives the arm's σ.

## 3. The sheets

![Sheet layout, top view](figures/sheets_preview.png)

*Top view in the robot frame, robot's left on the left. Both sheets are A4 landscape. The near edge sits 84 mm in
front of the base's front face, centred on the arm's straight-ahead line, i.e. x = 110–320 mm from the pan axis.
Exact placement does not matter: the crosses measure it.*

- **Sheet V** (pen vertical):
  - L1 radial, (180, 100) → (240, 100) mm;
  - L2 far across, x = 290;
  - L3 near across, x = 185, as near as a vertical pen reaches;
  - L4 diagonal;
  - four corner crosses.
- **Sheet W** (pen along the torch axis): S1, S2 and S3 at the seam test's own seam positions. S4 is out of reach with
  exact angles, as in the seam test.
- **Feasibility.** Every line, cross (two 8 mm strokes) and corrected copy was checked in the model: one IK branch
  without flips, and 2 mm clear of the table for the holder and arm (`results/pen_predict.json`, `layout`).
- **Printing.** Target lines and crosses in light cyan, so the black ink separates from them. Each sheet also carries
  four ArUco markers at the corners, a 100 mm ruler, and labels. Print at 100 % and check the ruler, as for the kit's
  marker page.

## 4. Equipment

| Item | What | Notes |
|---|---|---|
| Holder (printed, PLA, ~15 g) [A] | Grip block 12 × 18 mm clamped along the 44 mm of the jaws. A shoulder beyond the fingertips sets the depth. The sleeve starts 30 mm beyond the kit's tool point, on the mid-line between the jaws, and leans 45° sideways, along the jaw faces rather than toward either jaw. Sleeve 35 mm long, bore = pen barrel + 0.3–0.4 mm | The jaws close along the gripper's x axis; each finger is 18 mm wide and 44 mm long (from the kit's model). The holder is designed as a 3D build (section 8) |
| Pen | Pigment fineliner, 0.3–0.4 mm tip, round barrel | Measure the barrel for the bore |
| Weight and stop | Small binder clip on the barrel above the sleeve | Total with pen about 30 g; the model used 45 g for holder, pen and clip |
| Sheets | V and W, plus spares | A hard, flat table; tape all four edges |
| Camera | Phone, photo from straight above with the arm parked aside | About 0.07 mm per pixel on A4 at 12 MP |

## 5. Procedure (owner at the arm, about an hour)

1. **Before the session.**
   - Print the holder and the sheets, and check each sheet's ruler.
   - Fit the pen: it must slide down under the clip's weight and not wobble.
2. **Checks.**
   - Run `pen --check` (port, files, servos).
   - Run `pen --sim` once: the same program on the simulated rig, which writes a picture of what it would draw.
3. **Sheet V, round 1.**
   - Tape the sheet in place and start `pen --sheet V --execute`.
   - The arm unfolds to a raised tool pose with the jaws open, and asks you to put the holder in.
   - It closes on the holder and checks the grip, then draws the 12 crosses and the 4 lines.
   - It parks to the side.
4. **Photo.** Take one from above, with the whole sheet and all four markers in view and no shadow on the lines.
   Copy it to the laptop; the program measures it and shows an overlay with the numbers.
5. **Sheet V, round 2.**
   - The arm draws the four corrected copies (two-point correction).
   - It then redraws two corner crosses, to catch any holder or sheet slip during the run.
   - It parks; take a second photo.
6. **Sheet W.** The same steps, with 6 crosses and 3 lines.
7. **Repeat sheet V on a fresh sheet,** for repeatability.
8. **End.**
   - The arm goes back to the tool pose; take the holder out.
   - It goes to rest. The kit's `--rest` refuses while the jaws hold something.

Ctrl-C stops the arm where it is at any moment, as in the kit's programs.

## 6. What gets kept

- **Kit run logs.** For each run: the plan, the encoders and commands at 30 Hz, timings, grip readings, stops.
- **Photos.** Full size in the HF store, downscaled copies in git.
- **Measurement results.** `measure.json` per photo (every line's error profile and every cross) and an overlay
  picture.
- **Results.** Written to `docs/research/pen-trace-2026-12-21/results/real_<date>/`, with the code commit and the
  exact commands.

## 7. Risks and how the plan handles them

| Risk | Handling |
|---|---|
| Pen skips or lifts | The clip adds weight. The pen is gravity-fed, so the arm's height error does not lift it; test the slide by hand first |
| Holder turns or slides in the jaws | A shoulder sets the depth. The redrawn corner crosses catch any slip; if they move by more than 0.3 mm, the round is redone |
| Sheet moves | Tape all edges. The redrawn crosses catch this too |
| Collision | Every planned pose keeps the holder and arm 2 mm or more from the table. The pen's 20 mm slide takes up height errors. The kit's stall abort, plus Ctrl-C |
| Holder at rest | At rest the gripper hangs near the table, so the holder goes in and out only at the raised tool pose |
| Photo error | Each mark is measured against the printed mark next to it; printer scale is checked with the ruler. The script is first tested on synthetic photos rendered from the simulated runs, where the true error is known |
| Real error sources the model lacks | Pen drag (sideways force about 0.1–0.3 N, guessed), holder play, gear backlash, structural bending of printed links. P2 and P3 are set up to expose them |

## 8. What still has to be built (my side, about half a day of session time, $0)

1. **Holder.** A parametric 3D build, with pen diameter and lean side as settings, and an STL to print.
2. **Sheets V and W.** A PDF generator with the layout above, cyan targets, ArUco markers and a ruler.
3. **`pen.py`.** The program, in the kit's style:
   - options `--check`, `--sim`, `--dry`, `--execute`;
   - the tool pose for putting the holder in and taking it out;
   - lines at 5 mm/s through the kit's `Executor`;
   - park poses, logs, and a Ctrl-C stop.

   It lives in this repository and imports the kit from so101-viz, which stays untouched.
4. **`measure.py`.** Photo → rectified sheet → line and cross errors → all corrections → JSON and an overlay. It is
   validated on synthetic photos made from the simulated runs before the real session.
5. **Run sheet.** A short one for the owner, plus a prompt for the local session that drives the arm.

## 9. Files

| File | What | Run |
|---|---|---|
| `pen_predict.py` | The predictions: reach map, layout check, tracking on the simulated rig, calibration Monte Carlo | `MUJOCO_GL=egl python -u -I pen_predict.py --v2d-demo <so101-viz>/v2d_demo --out results` (parts `reach`, `layout`, `track`, `mc`). It imports the seam test's kinematics from `../seam-2026-12-21/seam_test.py`. Commit: see the work log |
| `results/pen_predict.json`, `.log` | Its output | reach 154 s; layout, track and mc 55 s; cloud container, 4 CPUs |
| `preview_sheets.py`, `figures/sheets_preview.png` | The layout figure | `python preview_sheets.py` |
