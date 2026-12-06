# N2c: anchoring an object when another arrives on it does not fire on the ep 11 blue cup, and harms the boards (2026-12-06, CPU, $0)

- **Pre-registration:** `../../stepN2c_prereg.md` (b7d4a75c, 08:42 UTC). It was written before the rule ran on any
  real track.
- **Owner, about 08:23 UTC:** "Sure go ahead".
- **Code:**
  - rule `scripts/anchor_occluded.py` (inference only: our track, our MediaPipe hands, library_v2);
  - scorer `scripts/score_n2c.py`. It runs the rule first, then reads mocap.
  - Run at 028a1d4c (the prereg commit plus a work-log time fix), 08:42–08:44 on CPU here.
- **Base:** N1f tracks (ep 18: step 3 v2), the same as fix B.
- **Files:**
  - `scores.json`: every object, arm and base, with its anchors;
  - `anchors_ep*_log.json`: every anchor, its occluder, its frames and why it was released;
  - `score.log`.

## Verdicts
| Hypothesis | Measured | Verdict |
|---|---|---|
| H-C1 (development, ep 11) | **no anchor fired.** Blue cup unchanged: ADD-S 8.71 mm, centroid > 20 mm in 18.2 % of frames (bar ≤ 10 %). Beige cup unchanged. | **falsified** |
| H-C2 (no harm; 12 episodes, 24 objects) | nothing goes from tracked to untracked; mean +0.096 mm (bar 0.2). But the **wooden_piece_1 board gets worse by 1.03 mm (ep 23) and 1.68 mm (ep 24)** (bar 1.0). | **falsified** |

## What the rule did (GT-free logs)
| Episode | Anchored object (occluder) | Frames | Released by | ADD-S median, base → anchored |
|---|---|---|---|---|
| 2 | white pot (lid) | 271–343 | episode end | 3.44 → 3.07 mm |
| 12 | dish rack (blue cup) | 126–181 | episode end | 2.62 → 2.51 mm |
| 13 | dish rack (blue cup) | 105–190 | episode end | 2.04 → 1.89 mm |
| 18 | dust pan (sweeper) | 88–92; an arrival at 62 was released at once by the left hand's carry | sweeper left | 1.93 → 1.94 mm |
| 23 | board 1 (board 2) | 187–325 | episode end | **3.50 → 4.53 mm** |
| 24 | board 1 (board 2) | 162–275 | episode end | **3.42 → 5.10 mm** |
| 27 | dish rack (pot); pot (rack) | 191–246; 243–246 | episode end | 2.10 → 2.39 mm; 4.63 → 4.63 mm |
| 31 | dish rack (sweeper) | 78–113, 118–185 | sweeper left | 3.34 → 3.27 mm |

- On the containers (pot, rack), freezing the object under the arrival is about neutral to slightly better
  (−0.4 to +0.3 mm).
- The carry release worked where a hand really carried: ep 18 at frame 62, at once.
- On the boards it is worse. When board 2 is placed on board 1, board 1's track is better than its pose just before
  the arrival.
  - [H] Board 1 is pushed or settles a little as board 2 lands. Falsify: mocap shows board 1 moves < 2 mm after the
    arrival frame.

## Why it misses ep 11 (post-hoc, GT-free)
- The beige cup first comes within 1 cm of the blue cup at frame 44.
- Over the 10 frames before, the blue cup's track jitters 10–15 mm and 3–28° against its frame-43 pose. So the
  "A still" precondition (5 mm, 3°) fails, and no anchor starts.
  - The cup is nearly symmetric about its axis, so the tracker's spin about that axis is poorly defined. The
    rotation test is meaningless for it.
  - The base track is already 16.8 mm off (centroid median) in frames 0–59.
- Relaxing the stillness test to fit ep 11 would be tuning on a seen outcome. The no-harm test already fails
  independently, on the boards.

## What this means
- **Not adopted.** Three fixes for the ep 11 blue cup are now falsified:
  - A, the rise clamp (harms the ep 18 pan);
  - B, the occlusion-aware second pass (makes the cup worse and loses the ep 18 sweeper);
  - C, the arrival anchor (does not fire on the cup, and harms the boards).
- **What the three tell us:** on ep 11, every GT-free signal we have is entangled.
  - The hand that steadies the cup touches it the whole time.
  - The cup's own track is noisy before the stacking.
  - A cup sliding along its axis keeps the same distance to that hand.
- **No further work on this case is proposed** without a new kind of evidence. For example, a direct measurement of
  the cup's rim height during the stacking, rather than inferring it from the track.
