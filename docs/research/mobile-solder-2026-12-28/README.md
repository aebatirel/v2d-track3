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

## Run it
```bash
bash runs.sh <out dir> "5 6 7 8" --save_views      # four panels side by side, about 7 minutes
bash film.sh <out dir>/5 5 film.mp4                # the film of panel 5
python3 blind.py <out dir>/5                       # the arm that does not look
python3 check_map.py                               # is the drawn seam where the scoring thinks it is
```
Needs MuJoCo, OpenCV, SciPy, ffmpeg and MuJoCo Menagerie (commit 0b8773a) at `/home/user/google-deepmind/mujoco_menagerie`. Measured with the code of commit 23f777de; mp4 files are not in git.
