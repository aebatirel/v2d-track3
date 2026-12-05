# Pre-registration: contact-anchored depth for hand frames without stereo (N3; written 2026-12-05 about 11:53 UTC)

Owner, about 11:30 UTC: "go ahead" with (3), the pitcher-handle grasp.

**Written before the rule has run on any episode.** The only data looked at is the ep 22 pitcher hold, the
development case.

## What the development case showed (`docs/work-log.md`, about 11:4x UTC)
- The hold has 79 matched frames. Over 25 of them, mid-pour, MediaPipe does not measure the right hand, so there is
  no stereo depth.
- In those frames `pressure_map.place_B` places the WiLoR hand by its monocular camera translation. That is 4 cm to
  3.7 m from the pitcher.
- The fit cannot bring it back: the T-start moves at most 3 cm, the contact pull acts within 15 mm, and the
  translation prior is 3 cm.
- Result: 22 of the 31 lifted frames have no contact at all, on our mesh or on the scan, and feasibility is 0.32.

## Related work
- Hand–object contact is the standard cue against monocular depth ambiguity in joint hand–object reconstruction:
  - Hasson et al., CVPR 2019 and 2020 (contact and repulsion losses; photometric consistency);
  - HOMAN (Hasson et al., 3DV 2021: interaction and depth-ordering terms);
  - ContactOpt (Grady et al., CVPR 2021);
  - HOLD (Fan et al., CVPR 2024).
- These optimise jointly. The rule here is a cheap initialisation that our fit then refines.

## Rule (inference only; `pressure_map.py --anchor`; default off, so earlier runs reproduce)
- **Which frames:** every matched hold frame that `place_B` places monocularly. The hand is not MediaPipe-measured
  with stereo depth there.
- **Candidates:** with WiLoR's monocular translation o (camera a), try o_λ = λ·o. This slides the hand along its
  camera ray and keeps it on the same image ray.
  - **Amendment (11:53 UTC, before any run):** the grid is in depth, not in scale. The depth o_z' runs from 0.15 to
    1.20 m in 2 mm steps, with λ = o_z' / o_z. The original 0.30–3.00 × |o| grid cannot reach the hand when WiLoR's
    depth is metres off, as in the development case. 2 mm steps cannot jump over the 7 mm contact band.
- **Contact test:** for each λ, the hand's 778 vertices go into the held object's frame (our track, our library mesh).
  g(λ) = the smallest signed distance to our surface (negative = inside). λ is a contact depth if
  −5 mm ≤ g(λ) ≤ +2 mm.
- **Choice:** the smallest contact λ, i.e. the first contact along the ray from the camera. The hand is visible, so it
  is not behind the object. With no contact λ, the frame keeps the monocular placement.
- **Everything else is unchanged:** the T-start, the articulated fit A (`FROZEN` settings), the contact selection and
  the physics.
- Not tuned: the λ grid and the −5 / +2 mm band were written now, before any run.

## Test (CPU; the inputs of the E2E run `results/e2e-20261205/`: 12 fresh episodes plus dev 24)
- **Development:** ep 22. Its pitcher result is descriptive only.
- **Test:** every other episode.
- **Frames:** lifted frames of tracked holds, as in E2E (step 1's hold label). A frame is *monocular* if any hand
  contributing to it was placed monocularly. `pressure_map.py` records this as `mono`.
- **H-anc1 (it helps where it acts):** on monocular lifted frames of the test episodes, the share feasible at μ = 1 on
  the true object (our contacts, `A_D`) rises by ≥ 0.10 absolute against the same run without `--anchor`.
  INVALID with fewer than 50 such frames.
- **H-anc2 (no harm overall):** pooled over the test episodes, both stay within 0.02 of the run without `--anchor`:
  - feasibility agreement;
  - Spearman ρ(Fmin).

## Reported without a verdict
- The ep 22 pitcher: lifted frames with contacts, feasibility at μ = 1 (0.32 before), agreement.
- How many frames were anchored per episode; the λ chosen; frames with no contact λ.
- Contacts within 10 mm of the true surface on monocular frames, before and after.

## Known limits
- The first contact along the ray can be the wrong side of a thin part, such as a handle grasped from behind. The
  smallest-λ choice assumes the hand is on the near side.
- A wrong object track carries the hand to the wrong place. E2E has only the two known wrong tracks.
