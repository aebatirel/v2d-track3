# Pre-registration: the squeeze rule on fresh holds (F3; written 2026-12-06 08:48 UTC, CPU, $0)

- **Owner, about 08:23 UTC:** "Sure go ahead". This answers the proposal "a squeeze rule based on the test-squeeze
  contacts, or simply squeezing at 70 N; this should be tested on new holds, not these three".
- **Written before any Franka rollout on these holds.**
  - **Seen so far:** the inputs being prepared (support fill, grasp lock, Sharpa zero replays, pressure-map dumps,
    targets, scene exports) for eps 40, 11, 0 and 13 (prep logs), and the raw grasp-lock phase lists of eps 40, 11 and 0.
  - **Not yet seen:** the hold list after the inclusion rule, and any gripper selection.
- **Why:** F2 (`results/f2-20261206/`) found that F1's grasp on the ep39 pan carries it once it is squeezed at 57 N
  instead of 26.5 N.
  - F1's rule, 2 × F_min from a check with the jaws forced 1 mm into the object, under-squeezed.
  - That was found on the 3 holds used to build F1–F2. This test asks whether it holds on holds never used.

## Fresh holds
- **Episodes:** the 13 public E2E episodes: 0, 11, 13, 22, 23, 24, 26, 40, 41, 42, 43, 44, 45.
  - Each has a reference on the newest tracks (step-3 v2 / refs_v2; eps 0 and 11 the step-2 references), its hands
    and WiLoR/HACO fits.
  - None was used in F1 or F2.
- **Inputs, per episode** (`scripts/f3_prep.sh`, committed in b7d4a75c). This is the chain that made F1's ep39 / ep18 inputs,
  all GT-free:
  - assets from `meshes/library_v2` (`make_assets.py`, as refs_v2.sh);
  - `support_fill.py`;
  - grasp lock, wrist ILC and zero replay (`tools/cpu_glock_zero.sh`, the recipe's GL args);
  - `pressure_map.py --dump` (placement A, as CPU2) and `pm_targets.py`;
  - `franka_scene_export.py`.
  - An episode whose prep fails is reported and left out.
- **Holds** (`scripts/f3_holds.py`): every grasp-lock phase with all three of:
  - a reference rise ≥ 3 cm in the hold (a pick-up, not a slide or push);
  - a pick-up onset;
  - a thumb and an index target in the pressure map (F1's human pair needs both).
- **Grasp frame:** g = onset − 1. The onset is the first frame from the hold start where the object has moved > 5 mm or
  3° from its rest pose. That is the frame-0 pose, as F1, unless the object had already moved by the hold start; then
  it is its pose there. On F1's holds this gives F1's frames (46, 16, 34).

## Arms (G1 only: F1's selection, closest to the human pair with a load check ≤ 35 N)
- **Simulator and measure:** standalone MuJoCo with FlashCHORD's scene and 10 ms step; 8 copies (1 exact, 7 jittered
  by 5 mm / 5 mrad).
  - **Each hold runs alone:** only its own gripper exists (`--holds`), the episode's other objects stay where the
    reference starts them, and ADD AUC is still averaged over the episode's objects.
  - "On path" is per hold, as F1: lift ≥ half of the reference rise, and hold-median ADD ≤ 5 cm.
- **R0, F1's rule:** squeeze = clip(2 × F_min, 10, 70) N (F1 v2 / F2 T0S0C0).
- **R70, the hand's continuous force:** the same grasp, squeezed at 70 N (`--F_fixed 70`).
- **RS, the planner variant that carried the ep39 pan in F2:** T1S1C0 (`--torsion --settle`).
  - The grasp is chosen on the settled-contact load check with torsion edges.
  - Squeeze = clip(2 × settled F_min, 10, 70) N; pads with condim 4.

## Hypotheses (10 ms; counts are on-path copies, out of 8 per hold)
- **H-F70a:** summed over holds with a G1, R70 > R0. Falsified if R70 ≤ R0.
- **H-F70b (no harm):** on no hold does R70 have 3 or more fewer on-path copies than R0. Falsified otherwise.
- **H-RS:** summed over holds where R0 or RS has a G1, with a missing G1 counted as 0, RS > R0. Falsified if
  RS ≤ R0.
- **Descriptive:**
  - per hold: object, hand, rise, D, F_min, the squeeze used, on path and lift per arm, and the held object's own AUC
    (8-copy mean);
  - the share of holds at ≥ 6 / 8 per arm (F1's bar);
  - holds without a G1, with the candidate counts;
  - a sign test of R70 against R0 over the holds;
  - if CPU time allows, R0 and R70 at a 2 ms step.

## Cost
- CPU here, $0. Prep is about 1 h on 4 cores. The rollouts take minutes per hold and arm.
