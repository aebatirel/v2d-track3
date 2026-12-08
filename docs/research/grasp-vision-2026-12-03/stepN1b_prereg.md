# Pre-registration: candidate dump and grip-consistent acceptance on ep 23 (N1b; written 2026-12-05 about 13:16 UTC)

Owner, 13:11 UTC, after the N1 result (`results/handguard-20261205/`) and the plan for a ~$0.4 run that saves every
candidate: "Do whats neccesary".

**Written before this run.**
- ep 23 is the development case and the only mid-hold loss in the 17 public episodes. Everything below is development
  evidence, not a test on new data.
- Seen so far:
  - the N1 run's outputs;
  - the offline replay below.

## Questions
1. **Is the right pose among the candidates at all?** N1 accepted three poses that pass through the hand. It kept no
   rejected candidates, so it cannot tell whether a correct one existed.
   - If none exists, no acceptance rule can recover the board. The bottleneck is then detection or registration during
     the fast lift.
2. **Does a grip-consistency rule reject the wrong poses online and accept a right one if there is one?**

## Rule (inference only; `perc2.py` env `HAND_GUARD_GRIP=1`; off by default)
- Everything is as in N1: the R-sep trigger, re-detection at once and every 10 frames while lost, the table test, and
  ≤ 3 cm from the holding hand.
- **Plus:** the wrist (MediaPipe joint 0), expressed in the candidate's object frame, must lie within 5 cm of where it
  lay in the object frame during the hold.
  - The hold grip is the per-joint median over the measured frames of [g − 6, g] with d ≤ 3 cm, where g is the last
    held frame before the separation.
- **Where the rule comes from:**
  - `results/handguard-20261205/README.md` (commit 841af49) wrote it before this check: "the palm within about 5 cm of
    its hold-time position".
  - The first implementation used the median over the 21 joints instead.
  - The offline replay showed the median variant passes the wrong pose at frame 154 (4.9 cm). The finger joints stay
    near the grip point while the wrist moves 15 cm. So the rule went back to the wrist, as written.
- **Offline replay on the N1 run:**
  - The three wrong accepted poses have wrist displacements of 15.2, 15.3 and 22.9 cm. The rule rejects all three.
  - In the reference window (frames 140–146) the tracker's own poses are within about 1 cm.
  - Earlier in the hold, while the hand closes (frames 116–128), they are up to 13.6 cm.
- **Known risk:** a regrasp, or the hand turning the board during the lift, changes the grip. The rule then rejects a
  correct candidate.

## Run (`ops/jobs/handguard_23b.sh`; one RTX PRO 6000 box)
- One perc2 arm, **grip/ep23:** HAND_GUARD on, HAND_GUARD_GRIP=1, GUARD_DUMP=1.
- **The dump:**
  - from the separation, every 3rd frame for 100 frames;
  - the 8 best proposals by detection score, the other object's included;
  - each registered from scratch and saved with its score, table test, hand distance and grip errors;
  - the tracker is then restarted from the kept pose. A mock of the loop confirmed the track does not change.
- Then video_fit, identity_fix, the world-frame check and mkref v2c.
- **The N1 run serves as the baseline:**
  - off/ep23 (no guard);
  - on/ep23 (guard, accept ≤ 3 cm only).
  - perc2 reproduced step 3 exactly there.

## Measures and hypotheses (mocap read afterwards on CPU)
- **Alignment:** all errors use the common world alignment from board 1 of the N1 off arm (tracked, 3.5 mm), as in
  `scripts/hg_posthoc.py`. Physical board 2's body offset comes from frames 0–99. "Near" means a centroid error
  ≤ 20 mm.
- **Q1 (descriptive):**
  - the share of dumped frames with at least one near candidate;
  - per frame, the best candidate's error;
  - for near candidates: their rank, table test, hand distance and wrist displacement.
- **Q2 (descriptive, offline on the dump):** precision and recall of acceptance rules, over dumped candidates with a
  measured hand:
  - R0: plausible and d ≤ 3 cm (N1);
  - R1: R0 and wrist ≤ 5 cm (this rule).
  - Precision is the share of accepted candidates that are near; recall is the share of near candidates accepted.
- **H-g1 (online):** no re-detection accepted in grip/ep23 has a centroid error above 50 mm.
- **H-g2 (online):** physical board 2 in grip/ep23 is near in ≥ 20 % of frames 146–244. off/ep23 and on/ep23 are near
  in 0 % and 4 %.
- **H-g3 (online):** physical board 2 is tracked by the pre-registered path metric (`path_metrics.py`).
- **Prediction:** if Q1 finds no near candidate, H-g2 and H-g3 fail and grip/ep23 behaves like off/ep23. The next fix
  would then belong in detection or registration, not acceptance.

## Cost
- RTX PRO 6000, about $1.35/h. The N1 run took 13 min, including 2 min of env.
- Expected about 15–20 min: setup 4 min, perc2 with the dump about 8–10 min, mkref 2 min.
- **About $0.35–0.45.**
