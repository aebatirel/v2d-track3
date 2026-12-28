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

## Run it
```bash
bash runs.sh <out dir> "5 6 7 8" --save_views      # four panels side by side, about 7 minutes
bash film.sh <out dir>/5 5 film.mp4                # the film of panel 5
python3 blind.py <out dir>/5                       # the arm that does not look
bash runs.sh <out dir> "9 10 11 12" --shake 1 --arm 2 --save_views      # the rough cart (--arm 1: the arm of the first film)
FILM=film2.py bash film.sh <out dir>/9 9 film.mp4
python3 stats.py <out dir>/9                       # shake beside error; after_knock.py: what a knock does
python3 bench.py 1 40                              # arm 2 without camera, in seconds: for development only
python3 check_map.py                               # is the drawn seam where the scoring thinks it is
```
Needs MuJoCo, OpenCV, SciPy, ffmpeg and MuJoCo Menagerie (commit 0b8773a) at `/home/user/google-deepmind/mujoco_menagerie`. Measured with the code of commit 23f777de; mp4 files are not in git.
