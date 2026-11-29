# 27 — Lessons from the RoboEval 2026 winner for our video-to-policy pipeline (2026-11-29)

Owner asked: "look at this vid and see how we can improve our perception to policy model", with
https://www.youtube.com/watch?v=LhbqENZuh1o.

Evidence labels: [P] stated in the paper, [M] measured by us, [E] our estimate, [H] hypothesis (not tested).
No machine was rented and no code was changed for this note.

## 0. Sources and what was actually read
- The video itself could not be watched or transcribed here: YouTube's watch page redirected to a bot check, and
  running `yt-dlp` was blocked in this session. Only its oEmbed metadata was read: title "I Won a Robotics Competition
  at CoRL: RoboEval 1st Place Solution", channel Ilia Larchenko (@ilialarchenko).
- The written version of the same work was read in full (HTML v2, 24 Nov 2026), through a fetch agent:
  I. Larchenko, "Off-Policy RL with Online Inference Tuning: 1st Place Solution to the CoRL 2026 RoboEval Challenge",
  arXiv 2611.11464, https://arxiv.org/html/2611.11464. Code: https://github.com/IliaLarchenko/RoboEvalSolution
  (Apache-2.0). Blog with videos: https://ilialarchenko.com/projects/roboeval2026/
- Our side: `docs/briefing/track3-briefing-2026-10-30.html`, `docs/analysis/h5-20261029/h5_summary.json`,
  notes 01, 14 and 26, `ops/box/fc_v2d_fdr.py`, `ops/box/patch_flashchord_drop.py`, work log 23 Oct.
- If the video says something the paper does not, this note misses it.

## 1. What the winner did [P]
- **Task:** 8 bimanual tasks (two 7-DoF Frankas, parallel grippers, MuJoCo), 5 RGB cameras + proprioception, no
  privileged state at evaluation. Score (RDS) mixes success, stage progress and efficiency, safety and smoothness
  metrics against human demos. Leaderboard: 50 published seeds per task; final ranking on 1,000 hidden seeds per task.
- **Policy:** a pi0.5 VLA (PaliGemma 2B + 300M action expert), fine-tuned with RL. The reward is the official score,
  linearised per step (r_t = grad RDS · delta m_t plus a completion potential). Advantages (GAE, lambda 0.95) drive
  both AWR-style frame sampling and advantage conditioning with classifier-free guidance at inference.
- **Data loop:** 20 MuJoCo workers collect 2,000 episodes per cycle with the newest policy; more than 240k rollouts
  in total, plus about 200k scripted (privileged-state) trajectories trained at advantage 1.0.
- **Recovery branches:** failed episodes are replayed to a branch point (the failure, 2 s before it, or the last
  peak of the predicted value) and continued from there; about 100 full-reward continuations kept per cycle.
- **"Online inference tuning":** each collected episode draws its own values of about 20 inference knobs (flow steps,
  noise temperature, CFG scale, best-of-N, replan/keep lengths, execution speed, gripper threshold, camera-hide
  switches). A per-task Bayesian linear model over those knobs is updated by Thompson sampling on the per-episode
  official score. The same episodes double as RL data, so tuning costs no extra rollouts. "None of them was set by
  hand."
- **Evaluation discipline:** every decision is a paired comparison on fresh random seeds; the 50 official seeds are
  used only for submissions ("one noisy sample, never a measurement to tune against"). An option is adopted only if
  it "won again on seeds that played no part in choosing it". Differences below ±0.02 per-episode RDS count as noise.
  "Selection bias is real at this level."
- **Final model:** a weight average of two checkpoints, 0.65 · theta_48250 + 0.35 · theta_58000 (model soup), with
  per-task knob values. Tuning plus averaging gave "about +0.01 RDS" (0.981 → 0.990 on held-out seeds). Not split.
- **Numbers:** the generic loop alone reached ≈ 0.85 RDS in ≈ 2 days on one GPU; scripted data first dipped, then
  raised it to ≈ 0.97–0.99. Final 0.987 on the official seeds. Run-to-run noise of a 50-seed evaluation ≈ ±0.005.
  About 600 trainer GPU-hours (H200, then 8 × B300) plus one RTX PRO 6000 collecting.
- **Trade-off they report:** after switching to cleaner scripted data the policy "visibly lost some of the
  recoveries (regrasps, retries)" (not measured).
- **Perception:** none as a separate stage. The VLA reads the camera pixels directly (SigLIP, whole tower trained,
  camera dropout in training, per-task camera-hide switches at inference).

## 2. What does not carry over
- **The architecture.** FlashCHORD's official evaluator only plays FlashSAC or PPO checkpoints (track3-requirements),
  so a VLA is out, and their ≈ 600 trainer GPU-hours are ≈ 2.4× our 246 GPU-hours to date.
- **Their inference knobs.** Our evaluator plays `tanh(mean)` from exact frame 0 with VOC 0 (note 01,
  `harness.py:457-465`). There is no temperature, best-of-N or guidance to tune. Picking the best of several
  official draws is also out: our own rule is to keep the first evaluation of each checkpoint (note 26).
- **Their reward-is-the-score loop.** They can score any rollout with the official metric in simulation. We can
  only score the policy against our own reference (sim_vs_ref). That is blind to reference error, which is ≈ 0.10 of
  our 0.19 AUC gap [E] (briefing). Ground truth exists only on the 20 public episodes.
- **Perception.** The paper has nothing on depth, detection, tracking or meshes.

## 3. What does carry over, mapped to our losses
Our losses at pack 7 (briefing): policy does not follow our reference 0.083 [M] (eval 10 alone 0.027); reference
differs from the truth ≈ 0.10 [E]; and the packed draws were lucky (10-draw mean 0.8755 vs packed 0.9164 [M]).
H5 per-episode spread [M]: eval 1 sd 0.239 (worst 0.15), 30 sd 0.255 (worst 0.26), 14 sd 0.199, 33 sd 0.137
(fixed 30 Oct), 25 sd 0.099, 16 sd 0.077. Their policy varies ≈ ±0.005 per 50-seed run; ours swings 0.26–0.92 on
one episode. That gap is the main lesson.

### 3.1 A cheap, validated stand-in for the official draw distribution (enabler)
- **Why:** they tune and select only on fresh draws from the official distribution, many at a time. Our official
  draws run one world at a time, and the training box does not reproduce them: 0/10 bad draws there vs 5/22 on the
  official evaluator for the same checkpoints [M] (PLAN 30 Oct).
- **Idea:** evaluate a checkpoint in a few hundred worlds at once, each started from frame 0 with a tiny
  perturbation of the start state (object ±1–3 mm / ±1°, finger joints ±0.01 rad). Read out the bad-draw rate and
  the 20th percentile of sim_vs_ref. This is for selection only; the scored rollout stays one official evaluation.
- **H-C [H]:** the perturbed-batch p20 ranks the 20 H5 checkpoints like their official 10-draw p20.
- **Falsifier (pre-register before running):** Spearman < 0.5 against H5's p20, or it fails to flag at least 2 of
  evals 1, 14 and 30 as high-variance. The ground truth side already exists (H5), so the test costs one box.
- **Cost:** ≈ $2–4 [E], one box, after a CPU-tested patch (same pattern as `patch_flashchord_drop.py`).
- **Value:** if it passes, every choice below (seeds, checkpoints, soups) can be screened for about cents per
  candidate instead of 10 sequential official draws, as their Thompson tuner does.

### 3.2 Checkpoint weight averaging (no training)
- **Why:** their submitted model was a soup of two nearby checkpoints of one run [P]. We keep checkpoints every
  10M steps in the HF store.
- **Idea:** average the actor weights of the last 2–3 checkpoints of the same run (and check how the observation
  normaliser is stored; use one run's statistics, not an average across runs). Start with evals 1, 14, 25, 30.
- **H-D [H]:** the averaged actor has a lower official-draw sd at an equal mean.
- **Falsifier:** over 10 official draws, sd not lower by ≥ 25 %, or mean lower by > 0.01.
- **Cost:** evaluation only; ≈ $1–2 per episode with official draws [E], near zero if 3.1 passes.
- **Rule note:** a weight average is not the direct output of one training call. It is a standard training
  technique (SWA, model soups), but it should be declared in the technical report. Owner decides.

### 3.3 Train with the noise the evaluator will add (robustness)
- **Why:** their policy saw a wide state distribution (randomised seeds, 240k rollouts, recovery branches). Ours
  sees one reference with no randomisation at all (scene config: scale 1.0, friction 1.0; note 01), then the
  evaluator's GPU contact noise pushes it off that narrow path.
- **Idea:** training-only perturbations through an inert-by-default patch read from `TRAIN_ENV`, like the drop
  starts: small reset jitter of objects and fingers (the size in 3.1), small random pushes on held objects, a few
  percent action noise. **Not** physics parameters: config keys replay in the evaluator, and note 26 rules out
  object scale and delay.
- **How it differs from what failed:** the 23 Oct drop starts opened the fingers and moved objects 3–8 cm. That is
  a large, off-path state that did not help (ep12 0.869 ± 0.052 vs 0.886 ± 0.039; ep18 0.220) [M]. This is
  millimetre-scale noise around the policy's own path.
- **H-A [H]:** millimetre-scale perturbed training lowers the official-draw sd without lowering the mean.
- **Falsifier:** on public twins of the unstable evals (ep2 ↔ eval 1, ep31 ↔ eval 30), 2 seeds each, with and
  without; 10 official draws each: sd not lower by ≥ 30 %, or mean against mocap lower by > 0.01. Check first that
  ep2 / ep31 policies are unstable at all; if not, use eval 1 / 30 by sim_vs_ref (GT-free, allowed).
- **Cost:** 4 policies × $2.4–3.3 plus draws ≈ $12–16 [E].

### 3.4 Branch-from-failure starts (their recovery branches)
- **Idea:** H5 already holds failing official draws (eval 30's 0.26, eval 1's 0.15). Find where a bad draw departs
  from the good ones, take the simulated state 1–2 s earlier (20–40 policy steps), and start 10–20 % of the worlds
  of a short fine-tune from such states.
- **Open question:** the rollout files must hold enough state (hand joints, object poses; velocities could come from
  finite differences). Check before building anything.
- **H-B [H]:** fine-tuning from branch states lowers the bad-draw rate (< 0.70 sim_vs_ref) on evals 1 and 30.
- **Falsifier:** 20 official draws each, bad-draw count not lower than a same-length control fine-tune.
- **Cost:** ≈ $1–2 per fine-tune plus draws [E]. Do it after 3.3, since it is more code.

### 3.5 Keep the plan in the buffer for eval 10 (largest single loss, 0.027)
- **Why:** their scripted demos, trained at advantage 1.0, took the score "without a ceiling" after an initial dip
  [P]. Our open-loop plan scores 0.663 with zero action on eval 10, but every learner learns to avoid the stack
  within ≈ 1M steps [M].
- **Idea:** FlashSAC is off-policy, so plan transitions (zero residual, with their rewards) can sit in the replay
  buffer as a fixed share of every batch, as in RLPD's symmetric sampling (Ball et al., ICML 2023; from my
  knowledge, not re-checked this session). Optionally add a small BC term pulling the residual to zero in the nest
  phase only.
- **H-E [H]:** with plan transitions in every batch the learner keeps the stack.
- **Falsifier:** the existing gate: public twin ep11 must gain ≥ +0.05 against mocap on 2 seeds.
- **Caveat [P]:** their cleaner demos cost recoveries, so watch the draw spread too.
- **Cost:** 2 policies on ep11 ≈ $5–7 [E]; code change in the learner (training-only).

### 3.6 Choose and confirm on disjoint draws (already our practice)
- Pre-registration, the 10-draw confirmation (eval 33) and "keep the first evaluation" already match their
  discipline. One addition: when 3.1 or 3.2 picks a winner from several candidates, confirm it on fresh draws that
  played no part in the choice. Picking the best of k candidates on the same draws inflates its score.

### 3.7 Perception: replace hand-switched fixes with tuned, triggered knobs
- **Why:** "none of them was set by hand" [P]. Our re-detection, track guard, identity rule, arc foot and carves
  were switched on per eval episode after forensics. The sponsor's held-out evaluation runs only defaults
  (briefing).
- **Idea:** make each fix a knob with a GT-free trigger and a threshold. Tune the thresholds jointly against the
  kit's AUC on 10 public episodes; confirm on the other 10 (their fresh-seed rule, applied to our split). A
  Thompson or Bayesian search over the thresholds is their tuner in our setting.
- **Same rule for reference knobs:** tune the timing advance and any smoother against mocap on public episodes,
  never on sim_vs_ref, which cannot see reference error. S2 (0.545-frame advance, +0.006 on 20 public episodes,
  17/20 better [M]) is adopted on public data but not yet in the eval references.
- **H-F [H]:** default-on triggered fixes keep ≥ 95 % of the hand-applied gain on the 8 public twins.
- **Falsifier:** any public episode drops > 0.02, or the held-out half gains < half of the tuning half.
- **Cost:** CPU only, $0.

## 4. Cost view (owner, 2026-11-29: "This is not about the leaderboard this is about having a better cheaper pipeline")
Goal: less money per video and no hand-applied fixes, at equal or better accuracy. Sections 1–3 stay as written;
this section re-ranks them by cost.

### 4.1 Where the money goes today
- $376 over 135 boxes and 246 GPU-hours [M, briefing].
- **Trainings ≈ 63 % of GPU-hours [E].** 69 full 250M runs at ≈ 1.65 GPU-h each (two per GPU) ≈ 114 GPU-h, plus 89
  fine-tunes of 40–130M ≈ 41 GPU-h.
- **The remaining ≈ 37 % [E]** is box setup (image pull, environment), perception, evaluation draws and idle time.
  Box setup alone may be 12–21 % at 15–25 min per box [E]. The store's box logs would measure it; not done yet.
- **Trainings per video:** 158 trainings over 40 episodes ≈ 4 per video [M]. The reasons: seeds 42 + 43, two learners
  below the 0.9 gate, and retrains after forensics. One video in production costs ≈ $5–13 in trainings alone [E].
- **Perception is cheap:** the eval depth job is ≈ $2–4 for 20 videos [E]. It matters for accuracy (≈ half the
  error), not for cost.

### 4.2 Shorter trainings alone save little (measured on existing data)
- **Data:** `docs/research/work/checkpoint-sweeps-2026-10-22.json`: 111 rows (29 distinct runs), sim_vs_ref at
  100 / 150 / 200M, plus the best checkpoint. These are single draws of the 21–22 Oct recipe [M].
- **Replay of "stop at step S, keep the best checkpoint so far":**

  | stop at | steps saved | mean loss, 111 rows | mean loss, 29 distinct | loss > 0.05 (distinct) |
  |---|---|---|---|---|
  | 200M | 20 % | 0.009 | 0.019 | 14 % |
  | 150M | 40 % | 0.025 | 0.046 | 28 % |
  | 100M | 60 % | 0.044 | 0.078 | 45 % |

- The best checkpoint is the 250M one in 41–43 %. This agrees with note 23: a blind cut is not safe.
- A per-run plateau signal from 3.1 could do better than a fixed cut, but not by much.
- **The big multipliers are the number of trainings per video and their length from scratch.**

### 4.3 Re-ranked by saving per video
1. **One training per video instead of ≈ 4 (saves up to ≈ 75 % of training [E]).**
   - What it needs:
     - (a) the in-box stand-in from 3.1, validated against H5, to pick checkpoints and to kill a failing run early;
     - (b) robustness, so one seed is enough: 3.2 weight averaging and 3.3 millimetre noise;
     - (c) a default learner from the object-type rule that already exists (grasp lock for rigid graspables and the
       spoon, standard learner for tools and boards). The second learner is trained only when the stand-in says the
       first one failed.
   - The paper's matching lessons: "exploration and tuning in one go" (the same rollouts serve as data and as trials)
     and "none of them was set by hand".
   - **Falsifier:** on the 20 public episodes, one training per episode (default learner, one seed, stand-in
     selection) scores more than 0.02 below today's best-of-≈ 4 against mocap.
2. **Warm starts from earlier policies (saves up to ≈ 75 % of steps per training [H]; never tested).**
   - History: proposed on 4 Oct (note 09 K3b: Pan_Solo ep41 → ep44 at 25 % budget) and set aside on 22–23 Oct.
   - The paper starts from pretrained pi0.5 weights [P]. The dexterous-tracking literature uses the same pattern:
     ManipTrans (CVPR 2025, arXiv 2503.21860) pre-trains a generalist hand-motion imitator, then fine-tunes a residual
     per skill. DexTrack (ICLR 2025, arXiv 2502.09614) trains one generalist controller from per-sequence RL
     demonstrations through a data flywheel.
   - **Mechanics:** FlashCHORD resumes from `state_<step>` files (`training.resume=true training.checkpoint_path=...`,
     runbook). A warm start onto a new reference needs a small patch that resets the step counter and the curriculum
     stage while keeping the weights, and an observation layout that matches (same object count).
   - **Test pair:** ep39 → ep40 (Dustpan_Solo, one object). ep39 already has a trained standard-learner policy
     (0.80), so no parent run is needed. Child: warm start at 25 % of the step budget vs scratch at 100 %, 2 seeds
     each, against mocap.
   - **Falsifier:** warm-start AUC more than one seed sd below scratch (note 09's kill rule).
   - **Cost:** ≈ 4 GPU-h ≈ $6–9 [E]. If it holds, the next step is a cross-task parent, then a generalist tracker
     trained on all our references.
3. **Fewer, longer-lived boxes (saves part of the ≈ 37 % overhead [E]; not from the paper).**
   - The paper ran one continuous collector. We paid setup on each of 135 boxes.
   - A box could take jobs from a queue until the queue is empty and then destroy itself. The rule "destroy when the
     work ends" still holds.
   - **First step:** measure setup minutes per box from the store logs (CPU, $0).
4. **Automatic triggers in place of hand-switched fixes (3.7).**
   - Saves the forensics rounds that preceded most retrains, and lets the pipeline run unattended on new videos.
   - CPU, $0.
5. **Early stop on a per-run plateau** (≈ 20 % of steps at ≈ 0.01–0.02 [M, single draws, old recipe]).
   - Only worth it once 3.1 exists. Low priority.

## 5. Suggested order (needs the owner's go-ahead before any rental)
1. CPU, $0:
   - the perturbed-start / evaluator-condition patch (3.1 and 3.3 share it; inert unless set);
   - the soup tool (3.2);
   - the warm-start patch (4.3-2);
   - measure box setup minutes from the store logs (4.3-3);
   - trigger tuning on public episodes (3.7).
2. One box, ≈ $2–4: validate the stand-in against H5 (3.1); score soups on the same box.
3. ≈ $6–9: warm-start test ep39 → ep40 (4.3-2).
4. ≈ $12–16: millimetre-noise training A/B (3.3). This tests whether one seed is enough.
5. If 2–4 pass: one public end-to-end run at one training per episode (4.3-1) against today's numbers. ≈ $50 for
   20 episodes at full length [E], less with warm starts.

Steps 2–4 total ≈ $20–29 [E]. Eval 10's plan-in-buffer test (3.5) is optional for this goal.
