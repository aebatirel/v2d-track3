# A UR arm on a driving cart that finds and solders seams by itself (simulation, 2026-12-28)

Owner's request: "can you create a simulation video where a universal robotics arm is mobile and it solders something larger with different path and the movement object like the cart the arm is on is with in a
different controller although programmed to move in the ideal speed the arms finds the place to solder itself and solders it".

## What it is
A UR5e (MuJoCo Menagerie model) with a soldering iron stands on a cart with four driven wheels. The cart drives 3 m along a 4.2 m sheet-metal panel with four open seams of different shape: zigzag, waves, steps, arches
(3.4-3.6 m in total). The seams stretch over 2.8-3.0 m and the arm reaches 0.85 m, so it cannot do the job from one spot; here the cart never stops and the arm solders while it is being driven.

There are two controllers. `sim.py` is the only place where both run, and it passes nothing from one to the other.

| | Cart (`cart.py`, 50 Hz) | Arm (`arm.py`, 125 Hz) |
|---|---|---|
| Knows | its speed programme, wheel encoders, gyro | its joint sensors, the camera on its wrist (colour and depth), the push on the iron |
| Is told | start mark, 14.9 mm/s, 3.0 m | what an open seam looks like (a dark line about 3 mm wide), 20 mm/s soldering speed, 2 N, "work in this direction" |
| Is not told | anything about the arm or the seams | where the seams are, their shape or number, that and how fast the cart drives |

**The ideal cart speed** is worked out once, beforehand, from the drawing of the panel (`ideal_speed`). The arm solders at a constant speed along the seam, so it gets ahead slowly on steep parts and quickly on flat
ones. The programme takes the one constant speed and start mark that keep the seam closest to the arm's best working place over the whole job. The real panel differs from the drawing: seams shifted, reshaped, turned by up to 3 degrees.

**The arm** looks for dark lines on the metal, picks the next open one, goes to its start, touches down until the spring shows 2 N, and follows the line. It sees the metal move under its camera and works out the cart's
motion from that. After the last seam it looks for another, finds none and stops.

**Made hard on purpose:** worn wheels of unequal size and floor strips 1.0-1.4 mm high (the cart drifts about 6 cm sideways and turns about 2 degrees), camera noise, 1 mm depth noise, pictures that are 60 ms old when used.

## Result
Measured in simulation, scored with the true positions after the run. "Soldered" = the pressed tip passed within 1.5 mm of that point of the seam.

| Panels | Seams found and finished | Seam length soldered | Tip to seam: median / 95 % / largest | Tip speed (wanted 20) | Push (wanted 2 N) |
|---|---|---|---|---|---|
| 1-4, used while building | 16 of 16 | 99.95-100 % | 0.26 / 0.55 / 2.83 mm | 19.1-21.1 mm/s (5-95 %) | 1.47-2.35 N |
| **5-8, new, run once** | **16 of 16** | **99.85-100 %** | **0.25 / 0.53 / 3.33 mm** | 19.2-21.1 mm/s (5-95 %) | 1.41-2.39 N |

- The tip is within 1 mm for 98.7 % of the soldering time. Errors over 1 mm are at corners and seam ends, where the tip rounds the corner (440 of 443 records on the new panels; the other three reach 1.02 mm).
- **An arm that did not look** but knew the seams perfectly and trusted the cart's programme would be off by 16-22 mm typically and 55-71 mm at the end of the panel (`results/not_looking.txt`; computed from the recorded
  cart motion, not a run of its own).
- Time: about 200 s simulated per panel; 6-7 minutes of computing on one core, mostly drawing the camera pictures. No GPU, no rental cost.

## What it does not show
- **No heat and no solder.** The silver line and the smoke in the film are drawn where the pressed tip went. Whether the joint would hold is not simulated: temperature, solder feed, wetting, oxide and gap width are all missing.
- The seam is a dark line drawn on a flat panel in even light. Glare, dirt, scratches that look like seams, or bent sheet were not tested. The arm's camera picture has no shadows and leaves out the arm's own links (for speed).
- Joint play and flexing of the arm and cart are not modelled. A real UR5e repeats to about 0.03 mm (data sheet), but a loaded cart on rubber wheels sways.
- Eight panels, one seam style, one speed. Safety (people near a hot iron on a moving cart) is not covered.

## A fault found on the way (kept in `results/dev/`)
In the first set all seams were soldered, but the arm then took the dark front edge of the panel for a fifth seam and went there (panel 2 even pressed the iron down beside it). Two changes: only lines that lie on
the metal count, checked with the depth picture, and a touch-down that meets nothing is given up. `results/dev2/` is the same four panels again; panels 5-8 were run only after that.

## The rough cart (same day, second request)
Owner's request: "can we make the cart bump and with noise like not perfect shake here and there abit like a real cart".

**What shakes it** (`shake.py`, and `shake=True` in `scene.py`; drawn from the panel's number, neither controller is told):
- *Wheels and floor:* solid rubber wheels that give 3-4 mm under the load, a rough floor (0.6 mm rms, with chips of 1-2.5 mm), strips 2.5-3.5 mm high and three cables lying askew across the lane.
- *Drive:* the wheel speed wanders by 16 %, ripples by 12 % with the motor, and every nine seconds or so one or both sides stick for 0.2-0.45 s and then jump.
- *Knocks:* every twelve seconds or so something bumps into the cart, 10-24 N s, about what a person walking into it gives.
- *Lamp:* it now stands on a springy mast, so the shake can be seen.
- *Arm:* a joint command now takes effect 24 ms late, as users of real UR arms report (24-30 ms). The first film had no such delay.

These numbers are my estimates of a rough shop floor, not measurements of a real cart.

**Two arms on the same cart.** Arm 1 is the arm of the first film, unchanged: camera only, ten pictures a second, each 60 ms old. Arm 2 (`arm2.py`) has one more sensor of its own, an accelerometer and gyro in its foot. The camera
says where the metal is, exactly but late; the motion sensor says how the foot has moved since. The cart still sends nothing.

### Result, four new panels, run once with each arm
The same shake for both. Measured in simulation and scored with the true positions after the run. "Soldered" as above: the pressed tip passed within 1.5 mm.

| Panels 9-12, 14.0 m of seam | Arm 1: camera only | Arm 2: camera + motion sensor |
|---|---|---|
| Seams found and finished | 16 of 16 | 16 of 16 |
| Seam length soldered (worst seam) | 95.3 % (85.4 %) | **99.7 %** (99.2 %) |
| Left unsoldered, all four panels | 657 mm | 43 mm |
| Tip to seam: median / 95 % / 99 % / largest | 0.43 / 1.72 / 3.54 / 12.9 mm | **0.29 / 1.09 / 2.29 / 5.0 mm** |
| Time within 1 mm of the seam | 83.7 % | 94.2 % |
| After a knock (60 while soldering): typical / worst error | 3.6 / 7.0 mm | 2.4 / 5.0 mm |
| Push on the iron (wanted 2 N) | 0-5.3 N | 0.1-5.1 N |
| Tip off the metal | 1.1 s of all runs | 1.5 s of all runs |

The shake itself, i.e. where the tip would go if the arm held still: 0.9-1.0 mm rms, up to 7.9 mm sideways or ahead and 6.1 mm up or down. On the smooth cart of the first film the figures were 0.25 / 0.53 / 3.33 mm (median / 95 % / largest)
on other panels.

- **My prediction failed as stated.** It said the motion sensor halves the 95 % error on new panels; it takes off 37 %. What it does cut strongly is the unsoldered length.
- **Hard knocks are not mastered.** They still throw the tip up to 5 mm off, and 24 of 60 lift it from the metal for up to 0.1 s. In 9 of 10 cases it is back within 1 mm after 2.2 s (median 0.8 s).
- Files: `results/rough/fresh_arm1/`, `fresh_arm2/` (`stats.txt` from `stats.py` and `after_knock.py`). Code b143aa8f, each run about 7 minutes, four at a time on 4 CPUs.
- The film (panel 9, chosen before the runs) runs at up to 8x speed. At the eight hardest jolts it cuts to real speed and to a still camera close to the cart; from farther away the shake is only a few pixels.
  The graph shows both on the same scale: the cart's shake and the tip's distance from the seam. Nothing is enlarged.

### What was learnt on the way
- **The arm shakes the cart.** With 20 kg of arm on 125 kg of cart, a sideways wiggle of the arm at the cart's own rocking frequency (4.8 Hz) moves the cart by 70 % of that wiggle (`ident.py`). An arm that corrects every quick
  movement therefore rocks itself up until it trembles. So arm 2 cancels slow shaking (bumps, uneven drive, sticking wheels) and lets rocking above some 5 Hz through (`design.py`). That is why the tip wobbles for a second or two after a knock.
- **MuJoCo's accelerometer misleads here.** It reports the acceleration before the implicit integrator damps it; with this arm's stiff servos the belief of the place was off by 3-20 mm. `shake.Imu` uses the change of the real speed
  instead: 0.1-0.2 mm.
- **At the panel's edge the floor looked like metal.** In the first full runs all four seams were soldered, but then the plane fit jumped to the floor and the controller failed (`results/rough/dev_crashed/`). Now only points near the
  known metal count, and one picture may move the belief by 4 mm at most.
- My first tyres (46 kN/m) sagged 8 mm, like flat bicycle tyres, and were replaced by 110 kN/m before the final design. The very first comparison (`results/rough/arm1_first50s_*`) still used them.
- Feedforward from the base's motion is the published way: [tracked rescue robots](https://arxiv.org/abs/2604.08292), [IMU on a boom lift](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/12654313). Command delay:
  [UR forum](https://forum.universal-robots.com/t/reduce-delay-time-of-servoj-command-lookahead-time/15916), [ROS list](https://groups.google.com/g/swri-ros-pkg-dev/c/Zyi0FfBVSLA).

**Not covered:** pictures are never blurred by the shake; the arm's own joints and the panel do not flex; the cart never slips away sideways or stops.

## Harsh light, several senses, pause and go back (same day, third request)
Owner's request: "add the pause after a knock and go back and maybe for the visual we need to keep in mind the extre light sparks etc and think of utilizing othersensors as well and not rely on one".

**What the light does** (`light.py`; drawn from the panel's number, neither controller is told). It acts on the simulated readings:
- *Welding near by:* every twelve seconds or so a burst of 0.3-6 s in which the picture flickers between very bright and white. Afterwards the camera's exposure needs three pictures to recover.
- *Sparks:* bright streaks, a few all the time, many during a burst. *Lamps* mirrored in the metal wander through the picture as white blots. *Smoke* drifts around the iron and makes the seam fainter.
- The depth picture gives nothing where the picture is white or a spark flies.

Soldering itself makes few sparks; the flashes come from the welder in the same hall. All sizes are my assumptions.

**The senses.** The cart still sends nothing. The arm (`arm3.py`) has five of its own:

| Sense | Good for | Fails when |
|---|---|---|
| Camera on the wrist, 10 pictures/s | finding seams, seeing ahead, recognising the place | flash, glare, smoke |
| **New: laser ring around the iron** (`laser.py`), 125 turns/s, 12 mm radius | the groove right at the tip, height and tilt over the metal; a colour filter keeps other light out | it cannot see farther than 12 mm; sparks and smoke cost it readings |
| Motion sensor in the foot | shaking between two pictures | drifts within a second or two |
| Spring of the iron | touching or not, 2 N | |
| Joint angles | where the tip is, seen from the foot | |

**No single sense decides.** Every reading is checked first. White, spark-ridden or washed-out parts of a picture are left out. A picture that does not match the map is not believed; one that matches only roughly may tell the place
but is not drawn into the map. A groove counts if camera or laser has seen it. What nobody can see just now (speed, turning, height) falls back to its usual value, taken from the last 50 good pictures.

**Pause and go back.** Three reasons: a knock, the tip more than 1 mm off its line, or half a second without any sight of the seam. The iron lifts 7 mm and waits above the spot until the shaking is over and the place is certain again. Then it goes
back 6 mm before the spot, touches down and solders it again; at a spot that fails twice it goes slower. After a long blackout it first looks for its place on the map, and if nothing fits for five seconds it starts a new map and
looks for the open seam again.

**The cart does not wait**, because it is not told. So its programme is worked out beforehand for an arm that needs 28 % more time (`--reserve 0.72`, from the drawing), and the arm works at 0.55-1.3 times its speed, depending on
whether the tip is ahead or behind in its reach. A panel takes about 290 s instead of 200 s.

**The test, once, on new panels 13-16** (code of commit c3212556, 18 runs, `bash test_light.sh <out dir>`; three conditions on panels 13 and 14 only; `results/light/test_*`):

| Arm | Seams finished (over 95 %) | Length soldered | Tip error median / 95 % / largest | Pressed iron more than 1 mm beside the seam |
|---|---|---|---|---|
| **Arm 3, all senses, with pauses** | 15 of 16 | 97.0 % | 0.23 / 0.82 / 4.1 mm | 29 s, 532 mm |
| Arm 3 without pauses | 15 of 16 | 96.8 % | 0.22 / 0.86 / 6.2 mm | 40 s, 939 mm |
| Arm 2 (the rough cart's, camera and motion sensor) | 2 of 16 | 21.9 % | 0.31 / 60 / 632 mm; loses its way on all four, three runs ended with a program error | - |
| Arm 3, laser off | 7 of 8 | 97.8 % | 0.30 / 0.90 / 14.4 mm | 17 s, 376 mm |
| Arm 3, motion sensor off | 7 of 8 | 94.2 % | 0.24 / 1.15 / 7.5 mm | 30 s, 818 mm |
| Arm 3, camera white for 10 s on top of the flashes | 7 of 8 | 97.7 % | 0.23 / 0.92 / 7.6 mm | 20 s, 365 mm |

Predictions, written down before tuning:
- P1, arm 2 fails in this light: **held.**
- P2, arm 3 finishes 16 of 16 and solders at least 99 %: **failed.** On panel 13 the first 34 cm of the first seam stayed open. A mirrored lamp lay over its beginning, the arm took the next clear piece for the start and never went back. The other 15 seams: 99.92 % of 13.3 m.
- P3, pauses halve the time beside the seam: **failed.** 26 % less time, 43 % less length. Soldering beside the seam within a second of a jolt almost disappears (15.7 s to 0.9 s over the four panels). But 5.6 s come while the iron is just being lifted, and 6.7 s in the first 0.6 s after coming back: touching down again is not exact.
- P4, every seam is finished with any one sense missing: **failed** on panel 13 (the same seam), held on panel 14.

**After the test: the hidden start.** Repaired once the runs above were done, so nothing in the table comes from it (`arm3.py` as tested is in commit c3212556). A seam end that is hidden farther back than the first clear one is no longer passed over: the camera goes round it, because a mirrored
lamp moves in the picture when the camera moves. After touching down the arm also checks whether the groove goes on behind the tip, and slides back along it. In short runs of the first ten seconds with other lamp positions on panels 1-4, the arm as tested began late in 3 of 28 (62, 67, 146 mm);
with the repair all of the 20 repeated cases begin within 1 mm, except that one was 16 mm late before the check behind the tip was added, and is exact with it.

**The repaired arm, once, on new panels 17-20** (code of commit d45c7180, `results/light/test2_arm3/`). Prediction, written before: 16 of 16 seams, at least 99 % soldered. **Held: 16 of 16, 99.88 % of 13.7 m**, error 0.23 / 0.91 / 11.5 mm, 169 pauses (240 s in four panels). The pressed iron is more than
1 mm beside the seam for 39 of 860 s, more than 5 mm for 2.7 s. The largest error, 19 mm on panel 19, comes from a hard knock in the middle of a flash: the arm stops, but with the camera blind and everything shaking it believes itself up to 23 mm away for some two seconds and drags the iron over the metal for a moment.
Then it recognises its place, goes back and solders the spot. On the practice panels and panel 13 the repaired arm finished 20 of 20 seams (99.91 %); those were known, so that is no test. The runs without one sense were not repeated with the repaired arm.

*Corrected 2026-12-29: the first version of this paragraph said 0.94 and 19.3 mm. The scoring had also counted moments when a knock compressed the iron's spring in the air (next section). The largest error on panel 19 is 7.7 mm; the 11.5 mm belong to panel 18, where the arm soldered past the end of a seam.*

**What stays open** (as of 2026-12-28; the knock in a flash is the next section)
- Light, sparks, smoke, laser readings and the shake of the cart are my assumptions, not measured in a workshop. A real test would start with recording a camera and a laser sensor next to a welder.
- Heat, solder flow and the quality of the joint are not simulated. A pause cools the joint; whether 6 mm of going back is enough to melt it again must be tried on real metal.
- The camera is the only sense that sees farther than 12 mm. The laser carries the arm through a flash, not through a whole panel.
- Solder that ends up beside the seam is not wiped away.
- After a pause the iron lands 1-1.5 mm beside the seam about one time in five (practice panels).
- It costs time: about 290 s a panel instead of 200 s, of which 45-60 s are pauses.

## A hard knock during a flash (2026-12-29)

**The weakness.** The camera is blind and the foot swings at up to 70 mm/s five times a second. The arm stopped, but touched down again while it was wrong about its place.

**What was wrong**, found on practice panels 1-4 with a knock every five seconds, each inside a flash (`results/light/knock_dev/`):
1. *Speed.* When the arm found its place again it set its speed to the cart's usual one. The foot was still swinging, so the believed place ran away again, several times in a row. (My own repair of 28 December.) Now the speed stays as the motion sensor has it, corrected by how far the arm had drifted.
2. *Laser.* Solder already laid stands 0.4 mm out of the metal. In the noise of a flash it passed for metal and tilted the believed panel by up to 9 mrad, which the motion sensor then takes for a push. Now readings along the seam do not count for the plane.
3. *False certainty.* The laser ring sees where the arm is across the groove, not along it. The arm counted that as "seen", soldered on, and slid up to 7 mm along the seam. On a curve that is beside it.
4. The iron hovered 2.5 mm over the metal instead of 7, because its spring travel was forgotten. Now it is about 8 mm.

**The main change: the arm keeps account of how unsure it is, direction by direction** (`Trust` in `arm3.py`). The uncertainty grows while nothing is seen, faster when shaken. The laser takes it away only across the groove, a picture in both directions. The iron goes up when it may be more than 1.1 mm (one sigma) beside the line or 3 mm along it, and
comes down only below 0.6 mm. The numbers in it are measured on the practice panels: predicted drift after 1 s without camera 2.5 mm, measured 2.4. My first numbers were guesses, ten times too small for a knock; the believed place ran away by up to 58 mm.

**The test, once, on new panels 21-24** (`bash test_knock.sh <old arm> <out dir>`, 16 runs, arm as in commit 27136c01, old arm = commit d45c7180, `results/light/test3_knock/`). Same panels, same knocks and flashes, same scoring for both:

| | Seams finished | Length soldered | Tip error median / 95 % / largest | Iron on the metal over 5 mm beside the seam after a knock | Iron on the metal over 1 mm / over 3 mm beside the seam | Pauses per panel |
|---|---|---|---|---|---|---|
| **A flash at every knock** (90 knocks), new arm | 16 of 16 | 100.00 % | 0.23 / 0.85 / 4.7 mm | **0 of 90** | 26 s / 0.6 s | 89 s |
| old arm | 16 of 16 | 99.99 % | 0.24 / 1.09 / 18.8 mm | **8 of 90** | 48 s / 6.8 s | 68 s |
| **Usual harsh light** (the same 90 knocks, 12 in a flash), new arm | 16 of 16 | 100.00 % | 0.22 / 0.78 / 3.8 mm | 0 of 90 | 25 s / 0.4 s | 72 s |
| old arm | 16 of 16 | 99.90 % | 0.23 / 0.89 / 5.8 mm | 2 of 90 | 35 s / 2.0 s | 60 s |

Predictions, written before the test: P1 (16 of 16, at least 99.5 %) **held**. P2 (over 5 mm at no more than 2 % of the knocks, and a third of the old arm's time over 3 mm) **held**. P3 (usual light: 16 of 16, at least 99.5 %, 95 % error at most 1.0 mm, no worse than the old arm) **held**. P4 (no more than 110 s of pauses a panel) **held**: 89 s.
The old arm soldered the whole length too, because it goes back over a spot. What the change removes is heat and solder beside the seam.

`film4.py` shows both arms side by side at the same knock, with the place where the arm believes its iron to be; the four knocks in it are the old arm's worst, not typical ones.

**A fault in the scoring, found on the way.** Until 2026-12-29 the iron counted as pressed whenever its spring was compressed; a hard knock does that in the air too (about 0.4 % of the time). Now the tip must also be within 1.2 mm of the metal. `rescore.py` scores old runs again (`results/light/rescored/`): no soldered length changes by more
than 0.02 %, only largest errors shrink. The table of panels 13-16 above still shows the old scoring.

**What stays open**
- In a flash of some 4 s on panel 24 the believed place ran 8 cm away while the iron was up. The arm followed it through the air, 7-8 mm over the panel, and jumped back when the camera saw again. No solder went astray, but a real arm must not do that. *Repaired the same day, see the next section.*
- The arm sometimes solders up to 1 cm past the end of a seam (panel 18, 28 December).
- "A flash at every knock" is made up to be hard. How often it happens in a workshop, and how strong knocks are, I do not know.

## Drift in the air (2026-12-29, second request of the day)

**The weakness.** Camera blind for seconds, iron lifted: the believed place runs away, the arm follows it through the air (8 cm on panel 24) and jumps back at 0.8 m/s when the camera sees again. It pushed the cart with 16 m/s2 at the foot.

**A first repair that did not hold.** Two moments, picked because they were bad, showed two faults: crossings of the laser ring read as if the seam's direction were exact, and solder taken for metal. With both repaired the two moments were fine. In a fair check, 28 flashes of 4.5 s at fixed times on practice panels, that arm was no better
than before (12 of 50 pauses more than 1 cm astray, before 8 of 51). The two moments had been two of many.

**The main cause.** Adding up where the error came from over 45 blind stretches (`dev_drift/budget.py`): the arm starts blind from bad values. Its observer serves soldering and follows every picture within 0.3 s. So its speed, its tilt and the offset it has learnt for its motion sensor carry each picture's noise: the offset scatters by 2-6 mm/s2 around the
true one, and a tilt wrong by 1 mrad counts as 10 mm/s2. While pictures come ten times a second that does no harm. After two seconds without one it is centimetres.

**What changed**
1. *Dead reckoning* (`reckon.py`), the main part. A second, calm observer gets the same readings and runs beside the first all the time: a Kalman filter over place, speed, tilt and both sensor offsets, with the sensors' measured noise. The arm takes its word only while the camera is blind, and for the first picture afterwards.
   On recorded readings with the pictures left out (181 stretches, panels 1, 3, 22, 24) it is 1.4 / 2.8 / 5.5 mm wrong (rms) after 1 / 2 / 4 s, and says 1.4 / 3.0 / 6.7 itself.
2. *A crossing of the seam counts only as far as the seam is straight* over the stretch where the arm may be (`_bend`).
3. *Metal is told from solder by height*, wherever the arm believes the seam to be (`_laser`).
4. *Coming back slowly*: with the iron in the air a wrong place is made up at 8 cm/s at most, gently begun and ended, and the arm never follows its belief more than 4 cm away from where the cart's usual speed would have taken it (`_ease`).
5. *No touch-down for a new seam while the arm does not know where it is* (`_extra`). The old arm once came down 13 mm beside it.
6. *The first picture after a blind stretch is matched to the end* (`arm3.py`, `look`). Matching starts from the believed place, which is then millimetres off, and it always stopped after four rounds. It may now take twelve, and a picture counts less the worse it fits. First pictures after more than 1 s blind: 0.82 mm wrong (rms) before, 0.64 after, worst 3.4 and 2.2 mm (eight recordings of 20 s).
7. *A crossing is read square to the seam's course over a centimetre, not to one piece of the plan* (`_square`). Found on a whole practice panel, after everything above was in: one stray of 43 mm. Just past a corner the planned seam wobbles by up to 9 degrees from one 3 mm piece to the next. The ring crosses it 80 times a second, and the same
   wrong direction again and again looked like knowledge of the place *along* a straight seam, which no crossing can give. It pushed the belief along at 8 mm/s and kept the arm sure to 1.7 mm while it was 50 mm wrong. From the same saved state: 3.6 mm after 3.2 s.
8. *Crossings are not independent readings.* One is 0.5 mm off; the mean over a second, some hundred of them, is still 0.27 mm off and not 0.05, because they share the plan's own error and the same edge of the groove (23,444 crossings, `dev_drift/crosserr.py`). Counted as independent they left the arm sure to 3 mm of a place 9 mm away; it soldered on
   for 4 s without a camera and left 13 mm of seam unsoldered. One reading now counts for 2.5 mm in dead reckoning, where I had written 0.8.
9. *The end of a panel.* After the last seam the arm looks for another one over bare metal, where no picture matches. Once in 26 whole practice runs of the versions before this, that ended badly: a new map after 5 s, a flash 0.5 s later, the belief ran off by 2 m and the iron moved at 6 m/s. Partly my own doing: I had dropped the calm observer at
   a new map, and rule 4 held corrections back while the arm was searching, which swung the iron out. Now the calm observer goes on across a new map, in search the iron goes along with the foot whatever is corrected, and the leash of rule 4 follows the belief at 3 cm/s at most, pictures or not. From the same saved state: no jolt, the usual 26 cm/s of the search.
   I had seen a mild form of this in the morning (belief 27 mm off at the end of panel 1) and passed it over as harmless.

Tried and dropped: lifting the iron earlier while blind, at 0.8 mm of uncertainty across the seam and 1.5 along it, for 1.1 and 3.0. On 28 practice moments with two flashes each the iron then spent 0.56 s more than 3 mm beside the seam, against 0.02 s, and paused 183 s against 136: every pause ends in a new touch-down.

The idea noted this morning, to stand still above 1 cm of uncertainty, was not needed.

Others do the same in parts: registration that corrects only the directions its readings determine ([X-ICP](https://arxiv.org/pdf/2211.16335), [LP-ICP](https://arxiv.org/pdf/2501.02580)), and slowing down when sight is lost until several pictures agree again ([2611.27121](https://arxiv.org/pdf/2611.27121)). Filtering a motion sensor's offset slowly is textbook practice.

**The test, once, on new panels 25-28** (`bash test_drift.sh <old arm> <out dir>`, 24 runs, arm as in commit 846412b8, old arm = commit 27136c01, `results/light/test4_drift/`). Same panels, knocks and flashes, same scoring for both; four panels per row:

| | Belief off after 1 / 2 / 3 s blind (rms) | Lifted iron strayed over 1 cm | Worst stray | Fastest in the air | Hardest push at the foot | Soldered | Largest error on the metal / time over 3 mm | Pauses per panel |
|---|---|---|---|---|---|---|---|---|
| **Long flashes**, 4.5 s every 30 s, new arm | 1.3 / 3.3 / 3.9 mm | 2 of 185 | 15 mm | 0.15 m/s | 5.6 m/s2 | 16 of 16 seams, 99.96 % | 5.4 mm / 0.7 s | 74 s |
| old arm | 3.6 / 5.7 / 15.7 mm | 8 of 188 | 46 mm | 0.53 m/s | 12.6 m/s2 | 16 of 16 seams, 99.97 % | 4.1 mm / 0.7 s | 95 s |
| **A flash at every knock**, new arm | 1.2 / 3.5 / 8.5 mm | 2 of 163 | 13 mm | 0.17 m/s | 4.7 m/s2 | 16 of 16 seams, 100.00 % | 3.7 mm / 0.5 s | 64 s |
| old arm | 3.5 / 7.8 / 27.6 mm | 10 of 175 | 74 mm | 0.80 m/s | 13.9 m/s2 | 16 of 16 seams, 99.99 % | 6.5 mm / 0.4 s | 83 s |
| **Usual harsh light**, new arm | 1.2 / 2.5 / 7.4 mm | 0 of 168 | 6 mm | 0.15 m/s | 4.2 m/s2 | 16 of 16 seams, 100.00 % | 3.8 mm / 0.3 s | 61 s |
| old arm | 4.1 / 8.3 / - mm | 4 of 177 | 21 mm | 0.26 m/s | 8.5 m/s2 | 16 of 16 seams, 100.00 % | 4.3 mm / 0.7 s | 73 s |

"Strayed": how far the lifted iron went from the place where it touched down again.

Predictions, written before the test (`docs/work-log.md`; judged by `judge_drift.py`, committed before any result):
- P1 (long flashes, belief after 2 s: at most 5 mm off, and at most half of the old arm's) **failed in its second half**: 3.3 mm, but the old arm was at 5.7 on these panels, so 58 % and not 50. On the practice panels the old arm had been at 11.1. After 3 s it is 3.9 against 15.7 mm (6 and 3 cases only).
- P2 (long and knock: at most 4 strays over 1 cm, at most a quarter of the old arm's, none over 25 mm) **held, with nothing to spare**: 4 against 18, worst 15 mm.
- P3 (coming back: never faster than 250 mm/s, foot pushed with at most 9 m/s2) **held**: 168 mm/s and 5.6 m/s2, against 796 and 13.9.
- P4 (nothing gets worse on the metal) **held, one part narrowly**: 48 of 48 seams, 99.96-100.00 % soldered, 11-21 s less pause a panel. Largest error 5.4 mm, allowed 5.5; that is one moment of 0.06 s as the iron lifts after a jolt. In long flashes the old arm's largest was 4.1. Time over 3 mm in all 12 runs: 1.5 s, old arm 1.7.
- P5 (the end of a panel: no program error, never faster than 350 mm/s) **held**: 278 mm/s, the usual swing of the search.

`film5.py` shows both arms side by side. The three moments in the film are the old arm's two largest strays in this test and the new arm's largest, not typical ones.

**What stays open**
- After 3-4 s fully blind the belief is still about 1 cm off (after 4 s 12.5 mm, two cases). The arm says so itself, moves slowly and waits; it does not know better.
- 3 mm of seam on panel 26 were left open in a long flash (1.7 mm beside it), on practice panel 3 it was 10 mm. The arm accepts 1.1 mm of doubt across the seam and does not go back over such a spot.
- The violent runaway at the end of a panel was seen once in 26 practice runs. It does not come back from its saved state, nor in the 20 whole runs since. That does not prove it gone.
- A camera that lies steadily while soldering (made on purpose: 150 mm/s for 3 s) led the last version but one some 4 cm off; the final arm was not tried again. Never seen in a run, not repaired.
- In the simulation the motion sensor's true offset is constant. A real one drifts with temperature; the calm observer allows for some drift, but that is not tested.

## Run it
```bash
bash runs.sh <out dir> "5 6 7 8" --save_views      # four panels side by side, about 7 minutes
bash film.sh <out dir>/5 5 film.mp4                # the film of panel 5
python3 blind.py <out dir>/5                       # the arm that does not look
bash runs.sh <out dir> "9 10 11 12" --shake 1 --arm 2 --save_views      # the rough cart (--arm 1: the arm of the first film)
FILM=film2.py bash film.sh <out dir>/9 9 film.mp4
bash runs.sh <out dir> "17 18 19 20" --shake 1 --arm 3 --light 1 --save_views      # harsh light; --off laser,imu,pause and --blind 40 10 take senses away
bash test_light.sh <out dir>                       # all 18 runs on panels 13-16, about 72 minutes
FILM=film3.py bash film.sh <out dir>/17 17 film.mp4
bash test_knock.sh <folder with the old arm> <out dir>       # old and new arm, panels 21-24, 16 runs, about 55 minutes
bash film4.sh <out dir>/old_f <out dir>/new_f film.mp4 "23:187.3 23:244.4"      # both arms side by side at these knocks
bash test_drift.sh <folder with the old arm> <out dir>       # drift in the air: old and new arm, panels 25-28, 24 runs, about 80 minutes; scores: score_drift.py, judge_drift.py
bash film5.sh <out dir>/old_long <out dir>/new_long film.mp4 "25:115"      # both arms side by side, from these times on
python3 stats.py <out dir>/9                       # shake beside error; after_knock.py: what a knock does
python3 bench.py 1 40                              # arm 2 without camera, in seconds: for development only
python3 check_map.py                               # is the drawn seam where the scoring thinks it is
```
Needs MuJoCo, OpenCV, SciPy, ffmpeg and MuJoCo Menagerie (commit 0b8773a) at `/home/user/google-deepmind/mujoco_menagerie`. Measured with the code of commit 23f777de; mp4 files are not in git.
