# Pre-registration: occluder-arrival anchor for stacking false lifts (N2c; written 2026-12-06 08:42 UTC, CPU, $0)

- **Owner, about 08:23 UTC:** "Sure go ahead". This covers the two proposed next steps, including this CPU test of
  "hold the hidden cup at its last position from before the other cup arrives".
- **Written before the rule ran on any real track.** It ran only on two synthetic cases (`scratchpad n2c/smoke`): a
  static hand, and a hand that moves with the object.
- **Context:**
  - Fix A (rise clamp, `results/n2b-20261205/`) and fix B (occlusion-aware second pass, `results/n2b-B-20261206/`)
    are both falsified.
  - The ep 11 blue cup slides up 4–5 cm in our track while the beige cup is lowered into it (frames 60–104). Mocap
    shows it does not move.

## Evidence used to design the rule (GT-free signals on ep 11, the development episode)
- **The left hand is within 0.4–1.4 cm of the blue cup from frame 40 to 100.** It steadies the cup while the right
  hand lowers the beige cup. So a rule that anchors only objects no hand touches would never fire on ep 11.
- **The beige cup comes within 1 cm of the blue cup at about frame 44.** It stays in contact for the rest of the
  episode.
- **The blue cup's track rises about 5 cm (frames 60–68) while the hand touching it does not.** The hand–cup distance
  stays at about 1 cm because the cup slides along its own axis past the hand. A real carry moves the hand with the
  object's surface under it.

## Rule (`scripts/anchor_occluded.py`, inference only: our track, our MediaPipe hands, library_v2 meshes)
- **Contact:** the closest pair of 600 surface samples of A and B is ≤ 1.0 cm apart.
- **Arrival** of B at A at frame k0:
  - contact at k0, and no contact on each of the 5 frames before;
  - A still over the 10 frames before: centroid within 5 mm and rotation within 3° of its pose at k0 − 1.
- **Anchor:** A's world pose is held at its tracked pose at k0 − 1.
- **Release**, whichever comes first:
  - (a) **B leaves:** 5 consecutive frames without contact between B and A at the anchored pose.
  - (b) **A hand carries A:**
    - A measured hand comes within 3 cm of the anchored A; its joints within 3 cm and their nearest samples are
      recorded at that first frame b.
    - At a later frame, A's tracked surface under them has moved ≥ 2 cm, and the hand's joints moved within 50 % of
      that displacement.
    - Then A is released from b on (its track is used again).
- **Constants:** 3 cm and 2 cm are hand_check.py's hand and lift distances; 5 mm and 3° are the onset rule used in
  F1–F2. None was tuned on any output.
- **Inputs:**
  - Base tracks: N1f (`runs/20261205-n1f-54eb9c4`), the same as fix B; for ep 18, step 3 v2.
  - Hands: `inputs_now.json` (the 24 Oct G1 hands; dev 24 hands for ep 24). They are in the same world as the base
    tracks; `world_T_cam` is identical on all 12 multi-object episodes checked.

## Hypotheses (scored by `scripts/score_n2c.py`; the same criteria as fix B, mocap read after the rule ran)
- **H-C1 (development, ep 11):**
  - the blue cup becomes tracked: ADD-S median ≤ 20 mm, and the centroid > 20 mm off in ≤ 10 % of frames;
  - the beige cup stays tracked, with its ADD-S median within 1.0 mm of the base.
- **H-C2 (no harm; the 12 other multi-object public episodes, 24 objects):**
  - no object goes from tracked to untracked;
  - no object's ADD-S median gets more than 1.0 mm worse;
  - the mean of the 24 ADD-S medians gets no more than 0.2 mm worse.
  - Falsified by any violation.
- **Ep 18 caveat:** it was the episode that broke fix A. This rule does not use the palm-rise ratio that failed there,
  but ep 18 is no longer an unseen case for the stacking problem. It is reported, and counted in H-C2.
- **Descriptive:** every anchor (object, occluder, frames, release reason), and per-segment errors on ep 11.
- **If both hold:** a held-out, GT-free check on the eval episodes follows under its own pre-registration: anchors
  fired, and video_fit on the anchored frames. It is not part of this test.

## Cost
- CPU here, $0. Minutes.
