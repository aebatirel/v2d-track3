# Pre-registration: can a CPU-only, no-RL policy replace the GPU recipe? (CPU1; written 2026-12-05 about 20:06 UTC)

- **Owner, about 19:40 UTC:** "go ahead" with the proposal: "a CPU-only policy test: a pressure-map-seeded grasp plus
  CPU search, compared with the RL numbers".
- **Owner, about 20:03 UTC:** asked how this could become a cloud service and what it would cost. The policy stage is
  about 90 % of today's per-episode cost (about $1.10 of $1.20), so this test decides most of that answer.
- **Written before any of the runs below.** The only CPU results already seen are the two single-rollout replays in the
  work log (20:04 UTC): ep39 copied grasp 0.168, GPU-searched grasp 0.805.

## Evidence before the test
- **The simulator runs here on CPU:** FlashCHORD from the store's env snapshot, warp 1.14 / newton 1.2.0 / mujoco 3.8.1.
  A warm replay takes 20 s for 15.8 s of video (1 world, 4 threads).
- **The GPU recipe** (2026-10-24, `runs/20261024-ev3-2c1e4dd`) does three things:
  - copied grasp (grasp lock + wrist ILC);
  - a robust GPU grasp search: CMA-ES with 64 candidates × 4 jittered copies (jitter 0.005), 20 generations per hold,
    the best edit baked into the reference;
  - a 70M-step RL fine-tune.
  - Its official sim_vs_ref is **ep39 0.999** (AUC vs mocap 0.958) and **ep18 0.992** (AUC 0.957).
  - Before RL, the ep18 search windows reached only 0.50 / 0.58.
- **Open-loop grasps are chaotic.**
  - On 2026-10-24 a CPU-found ep39 grasp scored 0.877 exactly, but a mean of 0.46 under 1 cm jitter.
  - On ep18, a 1e-5 jitter moved one grasp from 0.58 to between 0.18 and 0.44.
  - The official evaluator scores one rollout, and GPU nondeterminism acts like a small perturbation. So the expected
    score of an open-loop grasp is its mean over perturbations.
- **The pressure map has already been tested as a grasp seed, in effect.**
  - The robot-side form is `grasp_lock.py --force_design 1`: a squeeze shaped by a contact-force LP. In October it gave
    no gain over a uniform squeeze (ep35 0.501 vs 0.521; ep3 0.309 vs 0.658). Minimal-force squeezes are too light in
    this simulator.
  - The human pressure map (`scripts/pressure_map.py`) has a second use: it names the carrying hand. On ep39 and ep18
    it agrees with grasp lock's hold phases (ep39 right hand on the pan from frame 70; ep18 left hand on the pan, right
    hand on the sweeper). So it would not change the grasp lock seed on these episodes.
  - Re-seeding the wrist from the pressure map's contact locations needs a new contact-to-robot-hand IK. That is not
    built, so it is not part of this test (see "Next").

## Arms (development episodes ep39 and ep18; GT-free; `tools/grasp_evolve.py` on CPU, `EMB=sharpa_hands_mid DEV=cpu`)
- **copied:** `results/glock_public/ep<N>/evolve/ref_before_evolve.parquet`. This is the grasp lock + ILC reference
  before the GPU search.
- **gpu-searched:** `refs/glock/ep<N>/.../ref_gl_ilc.parquet`. This is the same reference with the GPU search's edits
  baked in, i.e. the recipe without RL.
- **cpu-searched:** the GPU recipe's search, run on CPU with a smaller population, from **copied**:
  - `--pop 32 --robust 4 --jitter 0.005 --gens 20 --sigma_pos 0.03 --sigma_fin 0.3 --all_objects --keep_env --seed 0`,
    `--bake`.
  - That is 8 candidates per generation instead of the GPU's 64. Everything else is the recipe's.
  - On ep18, phase 0 is searched first and baked, then phase 1, as the recipe does.

## Measurement (the same for every arm)
- **Rescore:** `grasp_evolve.py REF GL.json OUT --phase k --rescore 8 --theta_zero --pop 8 --jitter 0.005 --from0
  --f1 <last frame> --all_objects --seed 1`.
  - This gives 8 copies of the reference's own grasp: one exact and seven with Gaussian noise of 0.005 m / 0.005 rad on
    that hold's wrist and finger edit.
  - The window runs from frame 0 to the end, as in the evaluator.
  - The score is the kit's ADD AUC of the simulated objects against OUR reference (sim_vs_ref).
- **Reported per arm and hold:** the mean, the CVaR of the worst 25 % (2 of 8), the exact copy, and the CPU time.
- **On ep18** each phase is rescored separately; the other phase stays exact.

## Hypotheses
- **H-C1 (a CPU search finds what the GPU search finds):** for every hold, the cpu-searched arm's 8-copy mean is at
  least the gpu-searched arm's mean minus 0.05.
  - Falsified by any hold below that.
- **H-C2 (no RL is needed):** the better of the two searched arms has an 8-copy mean of at least 0.95 on every hold.
  - RL reached sim_vs_ref 0.999 / 0.992 on the GPU evaluator.
  - Falsified by any hold below 0.95.
  - Prediction from the evidence above: **falsified**. The ep18 searches reached 0.50–0.58 before RL.
- **Descriptive:**
  - copied vs searched (what the search adds);
  - CPU vs GPU physics for the same grasp (exact-copy rescore vs the stored GPU windows; device differences are not
    separated from window differences);
  - CPU seconds per arm, converted to cost at an assumed $0.04 per vCPU-hour [E].

## What the outcomes mean
- **H-C1 and H-C2 both hold:** a CPU-only policy is viable on these episodes. Next, the held-out check on their eval
  twins (eval 38 and eval 19, GT-free) under its own pre-registration.
- **H-C1 holds, H-C2 fails:** a CPU search can replace the GPU search, but the RL fine-tune is still needed. The cheap
  path then becomes:
  - a CPU search;
  - a shorter GPU fine-tune (curve: ep39 0.885 at 10M, 0.998 at 30M; ep18 0.854 only at 40M);
  - or a non-learned closed-loop controller.
  - [H] Feedback on the object pose closes most of the gap. Falsified if a PD correction of the wrist toward the
    reference object path, on CPU, does not raise the 8-copy mean by more than 0.05 over the searched arm.
- **H-C1 fails:** CPU search at this population size is too small. Report the CPU time a 64-candidate search would
  need.
- **Next for the pressure map either way:** contact-location seeding needs IK from the essential pressure-map contacts
  to the Sharpa fingertips, as its own build and test.

## Cost
- CPU in this container: $0.
- No rental.
