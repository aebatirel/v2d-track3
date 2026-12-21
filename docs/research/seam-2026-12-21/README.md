# Seam path test: welding and soldering with the SO-101, in simulation (21 Dec 2026)

The owner asked for this test on 21 Dec. It asks whether the SO-101 can hold a welding torch or a soldering iron on
a seam or a pad, what the best path is, and how closely the simulated arm follows it.

- Where it ran: the kit's MuJoCo model and simulated rig, on CPU in the cloud session. Cost: $0.
- What it covers: geometry, reach, collisions and servo tracking.
- What it leaves out: arc, heat, solder flow, bead shape, distortion. None of these are simulated.

Tags: [M] measured in this simulation; [A] assumed; [H] hypothesis, with the test that would falsify it.

![The bent-neck tool on two seams and a pad](figures/seam_setup.png)

*The tool modelled here is a 30 mm handle held in the jaws plus a 60 mm neck bent by β (the neck mount).*
- *a: β = 45° on the radial seam S1;*
- *b: β = 90° on the diagonal seam S4;*
- *c: β = 45° on pad J1.4.*

*Red lines are the seams. The poses come from the test's IK; rendered by `render.py`.*

## Short answer

1. **A straight tool cannot weld any of the five seams** [M]. It can solder 10 of 20 pads.
   - The arm's lift, elbow and wrist-flex axes are parallel, so a tool on the wrist-roll axis always stays in the
     arm's vertical plane.
   - A fillet torch with a 10° push angle needs to point out of that plane.
   - Pointing straight down near the base, wrist flex runs into its 95° limit.
2. **A bent neck makes it work, but no single neck angle covers everything** [M].
   - β = 45° is the best single mount:
     - all 20 pads;
     - 2 of the 4 straight seams with exact torch angles, all 4 if a 10° angle tolerance is allowed.
   - No mount welds the round pipe seam in one pass (best: 21 % of it at β = 90°).
   - At β = 45°, though, a torch pose is reachable at 5 of 12 points around the pipe, so a pipe rotator would weld
     it from a fixed torch pose.
3. **With a turntable, 2 table positions cover all four straight seams at β = 45°** [M]. That is with exact angles,
   searched in 30° steps. β = 22° and β = 90° need 3 positions each; the straight tool cannot use one at all.
4. **The best path saves a third or more of the travel time** [M], compared with the drawing order:
   - between pads: 36–38 % at β = 22, 45 and 90°;
   - between welds: 21–44 %, because the drawing order also needs a detour via a safe pose.
5. **Tracking is good enough for the assumed weld tolerances once sag is corrected** [M]. These numbers assume
   perfect calibration, using the kit's `Executor`, fitted servo model and 30 Hz bus.
   - Welds:
     - median cross-track error 0.03–0.28 mm;
     - 93–100 % of weld samples inside every tolerance, 96–100 % after the first 0.5 s;
     - the worst samples come at the arc start.
   - Pads: tip error 0.16–0.97 mm against the assumed 0.5 mm.
   - Without the executor's sag correction (gravity sag), the tip is 8.6–14.5 mm off on pads and up to 17 mm off on
     seams.
6. **Calibration is the real limit** [M].
   - Random joint offsets with σ = 0.5° move the tip by 2.7–4.1 mm (median of the worst point on a seam).
   - A one-point touch-off at each seam start cuts that to 0.6–0.9 mm; for soldering, one touch-off for the whole
     board cuts it to 0.3–0.9 mm.
   - The touch-off measures the tip error at a reference point, as touch sensing or a camera fiducial would.
   - Industrial welding robots also find or track the seam, rather than trusting the arm's absolute accuracy.
7. **Payload decides the use case** [A].
   - Vendor pages give the SO-101 a payload of about 500 g [1, 2]; this is not measured here.
   - A MIG torch with its hose is far beyond that, and its stiff cable would fight the servos.
   - The result applies to light tools: a pen-type soldering iron, a hot-air nozzle, a glue or dispensing needle, or a
     laser pointer or pen standing in for a torch to check paths.

## Correction to what I said in chat

In chat I said the wrist's free turn could be used to keep the joints smooth. **That is wrong for this arm.**

- A round torch or iron fixes 5 things: 3 for tip position and 2 for axis direction. Turning about its own axis
  does not matter.
- The SO-101 has 5 arm joints, so there is no spare freedom left. Each tip pose has only a few separate IK solutions
  (branches); you cannot slide continuously between them.
- So the "best path" choices are discrete:
  - the order of seams or pads;
  - the direction of each weld;
  - the IK branch;
  - for soldering, the iron's direction around the pad (its azimuth).

  That is what the planner searches.

## Setup

| Item | Value |
|---|---|
| Arm | kit model `home/rig.py` (so101-viz `v2d_demo` at 86b9dcc, read-only). Joints 0–4 for the pose; the jaw holds the tool at a 12 mm gap |
| Tool | 30 mm handle beyond the TCP, 60 mm neck bent by β ∈ {0, 22, 45, 90}° toward gripper +y; 30 g; capsules with radius 6 / 4 / 1.5 mm, checked for collisions |
| Weld part | 6 mm base plate (200 × 260 mm) at x = 0.11–0.31 m. Four straight fillet seams, each 60 mm on a 4 × 25 mm plate: S1 radial, S2 far (facing the robot), S3 near (facing away), S4 diagonal (57 mm). Round seam S5 at the foot of a 30 mm pipe |
| Weld process [A] | contact-tip-to-work distance (CTWD) 12 mm, work angle 45°, push 10°, travel 5 mm/s, IK every 2 mm, approach and retract 15 mm along the torch axis (10 mm where 15 is out of reach, v2) |
| Solder part | 50 × 40 mm board, two 8-pin headers at 2.54 mm pitch, a capacitor (8 × 12 mm) and a relay (10 × 10 × 15 mm), each with 2 pads: 20 pads |
| Solder process [A] | iron 45° to the board, any azimuth in 15° steps, dwell 3 s, 10 mm approach and retract along the iron |
| Clearance | 2 mm between the tool or arm and the parts or table (MuJoCo contact distance; the gripper's collision hulls are switched on for this) |
| Tolerances [A] | weld: cross-track 1 mm, CTWD 2 mm, angles 10°, speed 10 %; solder: tip 0.5 mm, tilt 15°. Typical shop figures, not taken from a standard. Laser seam tracking in research reaches 0.1–0.2 mm [3] |
| Rig | `home/simrig.py` `SimRig` (true joint map, i.e. perfect calibration), servo model fitted to the owner's real arm, bus presets `raw_sync` (30 Hz) and `raw_serial` (6 Hz, as every real raw-backend run until 13 Dec) |
| Execution | the kit's `home/executor.py` `Executor` at 30 Hz, speed 1.0. Its integral term corrects gravity sag on slow joints. Kept for comparison: a plain 30 Hz stream with no correction |

## Results

### 1. Reach

Table 1 gives the coverage of each seam, as the share of its length that can be welded in one pass without a branch
flip, collision or limit. Each cell shows exact angles / 10° tolerance. Source: `results/mount_<β>/seam_results.json`.

| Neck β | S1 radial | S2 far | S3 near | S4 diagonal | S5 pipe, one pass | S5: pipe points with a reachable torch pose (of 12) | Pads reachable (of 20) |
|---|---|---|---|---|---|---|---|
| 0° (straight) | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 2 | 10 / 15 |
| 22° | 0 / 0 | 1 / 1 | 0 / 0 | 0 / 0 | 0 / 0.02 | 2 / 4 | 17 / 18 |
| 45° | 1 / 1 | 0 / 1 | 1 / 1 | 0 / 1 | 0 / 0 | 5 / 10 | **20 / 20** |
| 90° | 0 / 0.23 | 0 / 0 | 1 / 1 | 1 / 1 | 0.21 / 0.21 | 7 / 8 | 18 / 18 |

The straight tool really is zero, not a solver failure. On S2, 300 random IK starts got no closer than 0.47 mm and
13.3°. With exact angles the straight tool misses six of the eight J1 pads, both capacitor pads and both relay pads.

### 2. Turntable

Table 2 puts the part on a turntable about (0.21, 0) and lists the table angles, in 30° steps, at which each whole
straight seam can be welded with exact angles. Source: `turntable` in the result files.

| Neck β | S1 | S2 | S3 | S4 | Fewest table positions for all four |
|---|---|---|---|---|---|
| 0° | none | none | none | none | not possible |
| 22° | 240, 270, 300 | 330, 0, 30 | 150, 180, 210 | 120, 150 | 3 |
| 45° | 0, 60, 90, 120, 180, 330 | 60, 90, 150, 180, 210, 300 | 0, 30, 120, 240, 270, 330 | 90–210 | **2** (e.g. 90° for S1, S2, S4; 0° for S3) |
| 90° | 60, 90, 120 | 150, 180, 210 | 330, 0, 30 | 0, 30, 240–330 | 3 |

At β = 22° and 90° each seam is reachable only in a narrow band of orientations relative to the robot, while 45° is
the most forgiving. A one-axis positioner is the standard industrial answer to the same problem.

### 3. Best path (exact angles, v2)

The best path is chosen two ways:
- welds: an exact search over the order, the direction of each weld and the IK branch (Held–Karp DP);
- pads: nearest neighbour plus 2-opt, then the best azimuth per pad (DP), with every move checked for collisions.

The "drawing order" baseline:
- welds: seams in drawing order, each as drawn, on the branch nearest the safe pose;
- pads: in drawing order, each with the reachable iron direction nearest to pointing away from the robot.

Move times are min-jerk at 1 rad/s peak, at least 0.3 s. Source: `best_path` in `results/v2_mount_<β>/` (β = 0 from
`results/mount_0/`).

| Neck β | Welds in the path (best order) | Moves between welds, best vs drawing order | Pads | Moves between pads, best vs drawing order | Dwell |
|---|---|---|---|---|---|
| 0° | none | – | 10 | 18.5 s vs 19.1 s (−3 %) | 30 s |
| 22° | S2 reversed | 1.0 s vs 4.6 s (only the move from the safe pose) | 17 | 22.0 s vs 35.6 s (−38 %) | 51 s |
| 45° | S1, then S3 reversed | 5.7 s vs 7.2 s (−21 %; drawing order needs a detour via the safe pose) | 20 | 26.3 s vs 41.6 s (−37 %) | 60 s |
| 90° | S3, then S4 reversed | 5.75 s vs 10.25 s (−44 %; same detour) | 18 | 28.7 s vs 44.6 s (−36 %) | 54 s |

- Each straight weld takes 12 s at 5 mm/s (S4: 11.2 s).
- At β = 45° the whole program takes about 31.5 s for the welds and 86.5 s for the pads, as planned at full speed.
- The pad savings come mostly from choosing the azimuth. The best path keeps the iron's direction nearly constant
  from pad to pad (for example 60–75° for most pads at β = 45°). The drawing-order rule swings it back and forth
  (joint travel 280° vs 591°).
- The azimuth rule in the drawing-order baseline is my own choice, so the solder savings depend on it.

### 4. Tracking on the simulated rig

These runs use the kit's `Executor` and the true joint map (perfect calibration). The plan itself, with joints
interpolated between the 2 mm IK samples, lies on the seam (0.00 mm).

Table 4 gives per-seam errors for fitted servos on the 30 Hz bus. Columns are cross-track (ct), CTWD and speed
coefficient of variation (CV), with tolerances 1 mm, 2 mm and 10 %. Source: `results/v2_analysis_45/`,
`results/analysis_{22,90}/`.

| β / seam | ct median | ct p95 | ct max (s into weld) | CTWD p95 / max | axis max | inside all tolerances (after 0.5 s) | speed CV, 0.2 s / 1 s windows |
|---|---|---|---|---|---|---|---|
| 22° S2 | 0.03 | 1.08 | 1.91 (0.24) | 0.53 / 1.78 | 0.34° | 92.8 % (96.0 %) | 8.1 / 3.5 % |
| 45° S1 | 0.28 | 0.67 | 1.15 (0.40) | 0.61 / 2.57 | 0.44° | 97.4 % (100 %) | 74.4 / 9.9 % |
| 45° S3 | 0.15 | 0.34 | 0.58 (1.03) | 0.51 / 0.68 | 0.52° | 100 % (100 %) | 24.7 / 5.9 % |
| 90° S3 | 0.04 | 0.21 | 0.26 (2.11) | 0.86 / 1.08 | 0.34° | 100 % (100 %) | 18.0 / 3.1 % |
| 90° S4 | 0.03 | 0.34 | 1.22 (0.49) | 0.75 / 1.75 | 0.53° | 98.9 % (99.4 %) | 26.4 / 8.1 % |

All values are in mm unless marked.

The other configurations, over the same five seams:
- Fitted servos, 6 Hz bus: 91.8–100 % inside (95.8–100 % after 0.5 s).
  - Worst cross-track 0.5–4.2 mm and worst CTWD 0.8–4.9 mm, almost always at the weld start.
  - Speed CV 3.4–8.6 % over 1 s.
- Ideal servos, 30 Hz bus: 100 % inside on every seam; worst cross-track 0.19–0.82 mm; speed CV 1.2–5.6 % over 1 s.
- Plain 30 Hz stream with no sag correction (fitted servos): cross-track median 1.6–15 mm, CTWD median 2.1–11 mm,
  axis 2–3°. This fails the tolerances.

Soldering: the mean tip error while holding a pad, after the first 0.5 s of the 3 s dwell:

| Neck β | Fitted, 30 Hz | Pads within 0.5 mm | Fitted, 6 Hz | Ideal servos | Plain stream, no sag correction |
|---|---|---|---|---|---|
| 0° | 0.46–0.85 mm | 1 / 10 | 0.31–1.09 | 0.31–0.38 | 8.6–10.7 |
| 22° | 0.53–0.97 mm | 0 / 17 | 0.57–0.95 | 0.24–0.41 | 8.6–12.7 |
| 45° | 0.31–0.79 mm | 7 / 20 | 0.49–0.91 | 0.17–0.44 | 8.7–12.9 |
| 90° | 0.16–0.54 mm | 15 / 18 | 0.23–0.94 | 0.14–0.31 | 12.0–14.5 |

Tilt error is at most 0.22° with the executor, against a 15° tolerance. No run aborted.

What this says [M, in the model]:
- The executor's integral term is essential. Without it, gravity sag puts the tip about 1 cm low.
- With it, the remaining error comes from the fitted servo model's stick-slip and deadband:
  - ideal servos stay inside every tolerance;
  - fitted servos hold a pad to 0.2–1.0 mm;
  - fitted servos make the travel speed jerky over short windows (0.2 s CV up to 74 %) but nearly even over 1 s
    (≤ 10 %).
- The worst weld samples come in the first 0.5 s, while the integral term is still winding up after the approach.
- [H] A 0.5 s hold at the weld start, before striking the arc, would remove them. Falsify: rerun with
  `put([it['Q'][0]] * 80, ('settle', k))`. If the first-0.5 s maxima do not drop below the tolerances, the idea is
  wrong.

### 5. Calibration

The rig above knows its own joint map exactly; the real arm does not. Part 5 adds random constant joint offsets
(σ per joint, 300 draws) and measures how far the tip moves. The real SO-101's absolute joint-offset error has not
been measured. For comparison, the kit's simulator hides offsets of σ = 4° for its own calibration tests.

Table 5 gives, per seam, the median and p95 of the worst tip error. "Touch-off" subtracts the tip error measured at
the seam start; for pads, at the first pad. Source: `touch_off_per_seam` and `touch_off` in the analysis files.

| Joint offset σ | Raw error on a seam | After a touch-off at each seam start | Raw error over the pads | After one touch-off for the board |
|---|---|---|---|---|
| 0.5° | 2.7–4.1 mm (p95 6.3–9.2) | **0.6–0.9 mm** (p95 1.2–2.0) | 3.3–3.5 mm | 0.3–0.9 mm |
| 1° | 5.3–7.8 mm (p95 11.8–17.5) | 1.1–1.7 mm (p95 2.3–3.6) | 6.6–6.8 mm | 0.6–1.7 mm |
| 2° | 10.5–15.7 mm (p95 23–36) | 2.3–3.2 mm (p95 4.7–7.4) | 13.3–13.9 mm | 1.2–3.4 mm |

A single touch-off shared by two seams far apart helps much less: 1.3 mm median at 0.5° for S1 plus S3 at β = 45°.
So the reference has to be near the work.

## What this does not show

- **Process.** There is no arc, heat input, bead, distortion, solder wetting or flux in the model. "Inside the
  tolerances" means the tool is where a process would need it; it does not mean the weld or joint would be good.
- **Real servos under a real tool.** The servo model was fitted to the owner's real arm, but not with a 30 g tool
  hanging 90 mm off the jaws or a cable pulling on it.
- **Contact.** A soldering iron touches the pad and pushes on it. Here the tip only reaches the pad position.
- **Absolute calibration** of the real arm, which section 5 shows is the dominant error.
- **The turntable's own errors**: angle error and centring. Here it is treated as perfect.

## Hypotheses for the real arm, each with the experiment that would falsify it

1. [H] With the 45° neck, a one-point touch-off and the kit's executor, the real arm can trace a printed 60 mm
   line at 5 mm/s within 1 mm.
   - Test: a 3D-printed 45° pen holder in the jaws and a printed line on the table. Touch off at the line start with
     a camera or a contact switch, trace it, and measure the drawn line against the printed one.
   - Falsified if the median deviation is above 2 mm.
2. [H] Stick-slip at slow speed is worse on the real STS3215 servos than in the fitted model.
   - Test: the same trace while logging the encoders at 30 Hz; compute the 0.2 s and 1 s speed CV the same way.
   - Falsified if the real 1 s CV is at most 10 %.
3. [H] A pen-type soldering iron (a few tens of grams plus a light silicone cable) stays within the arm's servo
   margins.
   - Test: hold the four β = 45° pad poses for 30 s each and log servo load and temperature.
   - Falsified if any joint goes over 80 % load or the executor aborts on a stalled joint.

## Files and commands

All runs used the cloud session's container (Linux, 4 CPUs, no GPU), with MuJoCo 4.1.0, SciPy 1.18.1 and NumPy
2.5.5. The kit is so101-viz `v2d_demo` at 86b9dcc, read-only. Cost: $0.

| Run | Command (from this folder; `K=<so101-viz>/v2d_demo`) | Code | Output | Wall time |
|---|---|---|---|---|
| v1, four mounts | `MUJOCO_GL=egl python -u -I seam_test.py --v2d-demo $K --out results/mount_<β> --mounts <β>` for β = 0, 22, 45, 90 | 0acce5f5 | `results/mount_<β>/seam_results.json`, `.log` | 289–423 s |
| follow-up | `python -u -I analysis.py --v2d-demo $K --out results/analysis_<β> --mounts <β>` for β = 22, 45, 90 | 2733c45e (code as at v1 except the planner fix) | `results/analysis_<β>/analysis.json` | 91–105 s |
| v2, three bent mounts | as v1, `--out results/v2_mount_<β>` | 2733c45e | `results/v2_mount_<β>/` | 283–385 s |
| v2 follow-up, β = 45 | `analysis.py ... --out results/v2_analysis_45 --mounts 45` | 2733c45e | `results/v2_analysis_45/` | 99 s |
| render | `MUJOCO_GL=egl python -I render.py --v2d-demo $K --out figures` | 2733c45e | `figures/seam_setup.png` | about 1 min |

Versions:
- v1 → v2: v1 dropped S3 from the β = 45° path, because near the base the wrist is close to its flex limit and the
  15 mm straight retract was out of reach. v2 tries 10 mm when 15 mm fails.
- Feasibility, the turntable and the β = 22° and 90° paths are identical in v1 and v2. Both versions are kept.
- The β = 0 run has no welds, so it was not rerun.
- `analysis_45` (v1) covers S1 only; `v2_analysis_45` covers S1 and S3.

Earlier attempts that wrote no results:
- Two first passes were stopped and restarted:
  - the rig crashed on a massless scene body;
  - the 10° tolerance IK drifted along the cone's edge and covered less than exact IK. It was fixed with a weak pull
    toward the exact axis.
- An isolated hold test then showed 11.8 mm static tip error for the plain stream, against 0.6 mm through the
  `Executor`. That is why execution goes through the kit's executor.

Details are in `docs/work-log.md`, 21 Dec.

## Sources

1. Robotics Center, SO-101 technical specifications (payload about 500 g, varies with pose and servo temperature):
   https://www.roboticscenter.ai/hardware/so-101/specs
2. Seeed Studio, SO-ARM101 kit specification sheet: https://files.seeedstudio.com/Bazaar/product_pdf/100046482.pdf
3. Seam-tracking accuracy on a Cartesian robot, mean 0.10–0.22 mm (Int. J. Adv. Manuf. Technol., 2026):
   https://link.springer.com/article/10.1007/s00170-026-18154-x
