# Pre-registration: F6a, approach-path check (H7) and body-first choice (H8) on the development holds (written 2026-12-06 13:15 UTC, CPU, $0)

- **Owner, after the F5 report:** "go ahead with all":
  - H7 on the development pots;
  - H8;
  - a held-out test.
- **Held-out data, as I read the reply.** Of the two options offered (new recordings or eval episodes), only the eval
  episodes are available to me, so I read "all" as permission to use them for **GT-free** Franka checks.
  - **Conditions:**
    - one shot;
    - rules frozen beforehand in a separate pre-registration (F6b), written after F6a's results and before any eval
      rollout;
    - nothing tuned on eval results;
    - no ground truth read (eval episodes have none we may read).
  - The eval pressure maps need WiLoR + HACO on the eval videos: one GPU box, about $1. **It is not rented without the
    owner's explicit go-ahead on that cost.**
- **Seen before writing:** every F1–F5 outcome, including `twist_pots.txt` and `where_pots_G4.txt`.
- **Not seen:** any path-checked selection or rollout; any G5 selection or rollout.

## Literature and docs (focused)
- **Approach collisions:**
  - Grasp planners test the whole approach trajectory, not only the grasp pose. For parallel jaws, this is usually a
    swept-volume or sampled check along the approach line.
  - Examples: GraspIt! / MoveIt `approach` with a collision-checked Cartesian path; Dex-Net 2.0 rejects grasps whose
    approach collides (Mahler et al., RSS 2017, collision checking of the gripper along the approach axis).
- **Part-aware grasping:**
  - Affordance and part segmentation for grasping: Do et al., AffordanceNet, ICRA 2018; Myers et al., ICRA 2015,
    part affordances (grasp / contain).
  - The "handle" affordance is for human hands. Parallel-jaw planners prefer grasp axes near the centre of mass to
    limit gravity torque about the grasp axis, where pads have little torsional friction (soft-finger contact;
    Danielczuk et al., ICRA 2020).
- **Current state of the code:**
  - `pipeline/franka_grasp.py` rejects a candidate if the open hand penetrates the object or the support by > 0.5 mm
    at the grasp pose or 10 cm back along the approach.
  - It does not check the path in between, although the schedule moves the hand along that straight line from g − 28
    to g − 8 (`schedule()`).

## Code (committed with this file; defaults unchanged)
- **`--path_check 0.005` (H7).** A kept candidate must also pass the same 0.5 mm check (object + support, open jaws) at
  every 5 mm along the approach line: 5, 10, …, 95 mm back.
  - It changes the candidate pool, so it applies to every arm.
- **Arm `G5` (H8, body-first).**
  - **Part label:** generic and object-agnostic. 20,000 surface points of the object's collision hulls (area-weighted,
    seed 0) are cut into 1 cm slices along the object's first principal axis. A slice is **thin** if its largest extent
    across that axis is < 0.5 × the largest slice's extent. A candidate is on a thin part if its grip centre falls in
    a thin slice (nearest populated slice).
    - The 0.5 is set a priori, not tuned. On the pot, handle slices measure ≤ 5 cm against a 19 cm body.
  - **Rule:**
    - G5 = G1 if G1 exists and is not on a thin part.
    - Otherwise, among candidates not on a thin part with finite F_min and other-object overlap ≤ 2 mm, the lowest
      F_min (ties: smaller D).
    - Otherwise G1. With no human pair (no G1): the body-first lowest-F_min candidate, else G4.
  - **Label sanity check, before any G5 rollout.** On every pot arm selection from F4 / F5, the generic label must
    agree with `f4_where.py`'s pot label (handle when the 1 cm slice along body z is < 5 cm wide). If it disagrees on
    any, G5 is not run and this is reported.
- Runner `scripts/f4_run.sh` (unchanged); collector `scripts/f6_collect.py` (new).

## H7: approach-path check (G1, 2 ms, F1's squeeze rule)
- **H7a (mechanism; proposed in the F5 README):** on the three "pushed" handle pots (ep 2 h0, ep 27, ep 42), the
  exact copy's grip point at g − 8 is ≤ 1 cm from where our reference carries it (`f5_twist.py`'s `grip_cm`).
  **Falsified if it is > 1 cm on two or more of the three.**
- **H7b (no harm; the 6 holds where plain G1 succeeds at 2 ms):** ep 0 lid, ep 22 cup, ep 22 pitcher, ep 41 pot,
  ep 45 pot, ep 21 cup. **Falsified if G1 with the path check loses ≥ 3 on-path copies on any of them.**
- **Descriptive:**
  - candidates removed by the check, per hold;
  - whether G1 changes;
  - G1 on-path copies on all 21 holds;
  - grip part and twist for the pots (`f4_where.py`, `f5_twist.py`).
  - Handle grips that are no longer pushed may still twist out (F5), so on-path success on these three pots is
    reported but not a criterion.

## H8: body-first (G5, 2 ms, F1's squeeze rule, no path check)
- **Known in advance from F4 / F5,** if the label works as intended:
  - G5 = G1 on ep 41 and ep 45 (G1 on the body);
  - G5 = G4 = G2 on ep 42 and ep 27 (body);
  - G5 = G1 (handle) on the lid-on pots ep 0 and ep 2, because every body grip overlaps the lid. These fail as before.
  - G5 on ep 44 = G4 (body).
  - New information comes only from ep 26, ep 43 and non-pot holds whose G1 falls on a thin part.
- **H8-dev a (no harm; the same 6 holds as H7b): falsified if G5 loses ≥ 3 on-path copies against G1 on any of them.**
- **H8-dev b (pots with the lid off and a body candidate: ep 26, 41, 42, 43, 45, 27, 44):** G5 reaches ≥ 6 / 8 on at
  least 5 of the 7. Falsified otherwise.
  - 4 of the 7 are expected from known results, so this mostly checks that the rule picks the body.
- **Descriptive:**
  - which holds have G1 on a thin part;
  - G5 against G1 on every hold;
  - G5 with `--path_check` on the same holds (to choose F6b's configuration; no verdict).

## Runs (8 copies, 1 exact and 7 jittered by 5 mm / 5 mrad, seed 1; each hold alone; against OUR reference)
- **Holds:** the 21 included F3 / F4 holds plus the ep 44 pot. G1 exists on the 21, not on ep 44.
- **Tags:**
  - `P7`: `--arms G1 --path_check 0.005`, 21 runs.
  - `B8`: `--arms G5`, 22 runs.
  - `B8P`: `--arms G5 --path_check 0.005`, 22 runs.
- 2 ms (`--dt 0.002`), as F5 requires. CPU here, three at a time.

## Cost
- CPU, $0. 65 runs; the path check adds 19 penetration tests per kept candidate. About 30–40 min of wall time.

## Next (F6b; written after F6a, before any eval rollout)
- **Eval episodes with a pot:** 1 (pot + lid), 3, 5, 6, 8, 28, from the kit's `track_3_evaluation_objects.json`.
- **References:** the ones named by pack 6 / pack 7's episode JSONs.
- **Tiers:**
  - **CPU tier ($0):** arms that need no human pair: G2, G4, G5.
  - **GPU tier (about $1, only on the owner's go-ahead):** WiLoR + HACO on the 20 eval videos, then pressure maps on
    CPU. This adds G1 and the human-pair version of G5.

## Amendment 1 (2026-12-06 13:20 UTC): H7a result and H7', look then move (written before any H7' rollout)
- **H7a falsified** (3 of 3, measured):
  - the path check removed 8–12 candidates per pot, but never G1, so G1 is unchanged;
  - at g − 8 the pot is 3.5 cm (ep 2), 1.7 cm (ep 27) and 1.7 cm (ep 42) from where our reference carries it.
- **Diagnosis** (post-hoc, exact copy, `diag_approach.py` in the scratchpad):
  - before any contact, the simulated pot already sits 0.8–0.9 cm and about 4° away from our reference on ep 2
    (0.2–0.5 cm, 3–4° on ep 42). It settles from the reference's frame-0 pose when the simulation starts;
  - at the handle, about 15 cm out, 4° is about 1 cm, more than the 5 mm finger clearance;
  - one finger touches at g − 12 (ep 2) or g − 9 (ep 42), with the jaws still fully open;
  - the planned path is clear of the object at its **reference** pose. The object is not where the open-loop plan
    assumes.
- **H7' (`--reanchor`), a hypothesis:** look, then move.
  - From g − 28 to g − 8, at every frame, the gripper's plan is carried by the rigid correction D = T_sim(object, now) ·
    T_ref(object, g)^-1. T_sim is the object's pose in the simulator, standing in for perceiving the object just
    before grasping.
  - D is frozen when the close starts at g − 8. The hold then follows our reference's motion, carried by the frozen D.
  - Selection is unchanged.
  - **Assumption, stated:** perfect object-pose perception during the approach. A real robot adds its perception error.
  - GT-free: the simulated state, never mocap.
- **H7'a (mechanism):** on ep 2 h0, ep 27 and ep 42 (G1), the exact copy has no jaw–object contact before g − 8, and
  the object moves ≤ 0.5 cm and ≤ 3° between the approach start and g − 8. Required on at least 2 of the 3;
  **falsified otherwise.**
- **H7'b (no harm):** the 6 holds of H7b. **Falsified if G1 with `--reanchor` loses ≥ 3 on-path copies on any.**
- **Descriptive:** G1 on-path copies on all 21 holds; twist after g on the three pots (handle grips may still twist
  out, as in F5).
- **Runs** (2 ms, 8 copies, as above):
  - `R7`: `--arms G1 --reanchor`, 21 holds;
  - `B8R`: `--arms G5 --reanchor`, 22 holds (to choose F6b's configuration; no verdict).
- **Code:** `--reanchor` in `pipeline/franka_grasp.py`, default off. The F6a runs still queued use the same file, in
  which this option is off. Committed with this amendment.
