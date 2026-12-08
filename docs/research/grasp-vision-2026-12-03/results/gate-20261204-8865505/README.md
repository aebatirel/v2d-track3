# Step 1 of the redesign: H-gate, plus H7 and a post-hoc diagnostic (2026-12-04, CPU only, $0)

The owner said "go ahead" with step 1 on 2026-12-04. Everything here ran on the cloud VM's CPU from existing outputs:
- WiLoR / HACO run `20261204-gcpP1mano2-717e879`;
- EgoTac run `20261203-gcpP1-7819f8a`;
- our perceived references from October.

Nothing was rented.

| script | status | commit |
|---|---|---|
| `scripts/score_gate.py` (H-gate) | pre-registered | 8865505, before any run |
| `scripts/score_h7_egotac_load.py` (H7) | pre-registered | 0b0d0f0, before its run |
| `scripts/diag_gate_posthoc.py` | **post-hoc**, written after the H-gate verdict; changes no verdict | 0b0d0f0 |

Files here:
- `gate_score_summary.json`: H-gate per hold and per variant. The per-frame version is in the HF store at
  `runs/cpu-20261204-gate-8865505/gate_score.json`.
- `diag_posthoc.json`, `h7_egotac_load.json`;
- the two run logs.

## The question

The MANO-stage hypothesis H-gate says: keep only the HACO contact vertices that lie within 10 mm of our own tracked
object surface after the fit ("gate10"). Then the contacts sit on the true surface, and the physics works more often
than with our MediaPipe contacts.

The test split had to be data that played no part in forming the idea: public episodes 2, 12, 21, 27 and 31. These are
the only other public episodes for which our perceived references exist. They contain 10 holds on a pot, a lid, two
cups, a pitcher and a sweeper.

Episodes 18, 24 and 39 are reported as "dev", without a verdict. On them the new script reproduces the earlier
pre-registered numbers exactly (HACO within 10 mm 0.492, thumb 0.99, LP feasibility 0.772), which checks the code.

## Result (pre-registered, test split)

| contacts | LP feasibility on 608 lifted frames | within 10 mm of the true surface | thumb share, median over 10 holds | contacts / frame |
|---|---|---|---|---|
| MediaPipe (today) | 0.750 | — | **0.833** | 8 |
| HACO, ungated | **0.882** | 0.459 | 0.964 | 73 |
| **gate10** (primary) | 0.862 | **0.840** | 0.505 | 43 |
| prox10 (control: every fitted-hand vertex within 10 mm of our surface, no HACO) | 0.880 | 0.814 | 0.553 | 78 |

**Verdict: H-gate is falsified on (c), the thumb criterion.**
- **(a) physics passes:** 0.862 vs 0.750.
- **(b) placement passes:** 0.84 ≥ 0.50. It is partly true by construction, because our tracking is good on these
  episodes.
- **(c) thumb fails:** 0.505 vs 0.833, a margin of −0.33 where +0.20 was required.
- **Control, by the rule fixed in advance:** prox10 is at least as good as gate10 on both (a) and (c). **HACO's
  contact labels add nothing measurable here** over the geometry of the placed and fitted hand.

Context, chosen after the result (no verdict):
- Pooled over frames instead of taking the median over holds, gate10 and MediaPipe find the thumb equally often:
  0.635 vs 0.637. The hold median is low because short pot and cup holds, where MediaPipe already sees the thumb, count
  as much as the 240-frame sweeper hold (MediaPipe 0.03, gate10 0.97). By either statistic, gate10 does not beat
  MediaPipe on the thumb by 0.20.
- On the thin objects of the dev episodes, MediaPipe finds the thumb in only 0.30 of frames. On the test objects it is
  0.83. So "MediaPipe misses the thumb" holds for thin tools, not for pots and cups.

Exploratory variants (labelled in advance, no verdict; test split):

| variant | LP feasibility | within 10 mm | thumb (hold median) |
|---|---|---|---|
| gate5 / gate15 / gate20 | 0.824 / 0.868 / 0.868 | 0.935 / 0.719 / 0.630 | 0.438 / 0.710 / 0.827 |
| prox5 / prox15 / prox20 | 0.854 / 0.882 / 0.882 | 0.918 / 0.674 / 0.556 | 0.546 / 0.720 / 0.857 |
| HACO prob > 0.3 / > 0.7, gated at 10 mm | 0.877 / 0.859 | 0.834 / 0.845 | 0.553 / 0.553 |
| rigid ICP fit, then gate10 | 0.865 | 0.870 | 0.549 |

The gate distance trades placement for thumb coverage: it is the same trade-off for HACO-gated and plain-proximity
contacts. A rigid fit adds about 0.03 placement and 0.04 thumb.

**The physics comparison depends on the objects.**
- Dev episodes (dust pan, sweeper, boards): every hand-mesh variant reaches 0.77 feasibility, against MediaPipe's
  0.81.
- Test episodes (pots, cups, pitcher): 0.82–0.88, against 0.75.
- So C2's failure on the dev episodes does not carry over to these objects.

**Weak point found on the way.** Placement B falls back to WiLoR's monocular depth whenever our stereo hand has no
depth in a frame. It did so in 51 of 70 frames of the first episode 2 lid hold, 35 of 68 of the second episode 2 pot
hold and 33 of 52 of the episode 12 left-cup hold. Those three holds have the lowest ungated HACO placement (0.19–0.20)
and the lowest oracle ceilings below (0.28–0.41).

## Post-hoc diagnostic (after the verdict; Q1 is the literature review's H1)

**Q1: does the hand's pose limit placement, or HACO's choice of vertices?**
- With as many vertices as HACO marks, the best possible choice on the same placed hand (an oracle that sees the
  truth) gets 0.665 within 10 mm on test and 0.568 on dev. HACO gets 0.459 and 0.492.
- **Both limit:**
  - the placed hand's pose cannot bring that many vertices onto the surface;
  - HACO's choice among them costs another 0.08–0.21.
- Per hold the oracle ranges from 0.28 to 0.88. The three lowest are the holds with the most monocular fallback (above).

**Q2: why is the thumb lost?**
- **The placed hand's thumb is usually close to the object anyway.**
  - Its nearest point to the true surface is at a median of 4.4 mm (test) and 5.7 mm (dev), within 10 mm in 71 % and
    63 % of hold frames.
  - That is nearly the same whether or not MediaPipe marks a thumb contact.
- **So gating loses the thumb mainly where HACO's thumb vertices are not the near ones.** Proximity alone (prox10)
  keeps the thumb in about the same frames as gate10.

## H7: does EgoTac's force follow the load? (pre-registered)

- **Measured:** over 28 lifts of ≥ 20 frames on the 20 public episodes, Spearman ρ between EgoTac's total force and
  the load per unit mass |a − g| has a median of **0.08** (interquartile −0.09 to 0.19). 14 % of lifts exceed 0.3.
  With the best lag of ±3 frames, chosen after the fact, the median is 0.18.
- **H7 is falsified.** Per the rule fixed in advance, EgoTac is not used for force magnitude or timing.
- **Caveat:** in these gentle lifts the load varies only about ±15 % around gravity (median range 8.5–11.0 m/s²), and
  mocap acceleration is noisy. So this is a weak test of any force predictor. Together with P3 (ρ −0.25) and force vs
  speed (ρ 0.05), there is still no sign that EgoTac's force carries information on this footage.

## What this means

1. **Gating works for placement but does not beat MediaPipe on the thumb** in the test's terms. HACO's labels add
   nothing measurable over the geometry of a well-placed MANO hand. The useful part of the MANO stage is the hand
   placement: WiLoR's mesh + our stereo wrist + a fit to the tracked object. HACO's contact classifier is not.
2. **The remaining error is in the hand's pose and placement,** not in contact labelling. Shown by:
   - the oracle ceiling of 0.57–0.67;
   - the worst holds being the ones with monocular fallback.
   The next improvement is a better hand fit: articulated, stereo-anchored, fitted to the scan (`lit-modify.md` H3 / H5).
3. **Force:** EgoTac is out. Force has to come from physics, the LP lower bound, with object masses and a human grip /
   load margin (Flanagan & Wing: about 2–3).
4. **A fair test of any new fit needs fresh episodes.** Episodes 2, 12, 21, 27 and 31 have now been looked at. The 12
   public episodes without references (0, 11, 13, 22, 23, 26, 40–45) would need our perception run on a GPU first.

## Reproduce

Inputs are in the scratchpad, from the HF store:
- references: `runs/20261024-e3-e49e83d/{refs/perc2mck,perc2}/ep2`, `runs/20261024-e2-e49e83d/{refs/perc2mck,perc2}/ep21|ep31`,
  `runs/20261024-w2-37cc551/{refs/perc2mc,perc2m}/ep12|ep27`;
- WiLoR / HACO: `runs/20261204-gcpP1mano2-717e879/results/gcp_p1_mano/wilor_haco/ep*.npz`;
- the public parquets and scans of `nvidia/video_to_data_challenge`.

```bash
python docs/research/grasp-vision-2026-12-03/scripts/score_gate.py --box WILOR_HACO_DIR --test inputs_test.json --dev inputs_dev.json --gt T3_PUBLIC --meshes MESH_ROOT --out gate_score.json
```

`diag_gate_posthoc.py` takes the same arguments.

```bash
python docs/research/grasp-vision-2026-12-03/scripts/score_h7_egotac_load.py --egotac EGOTAC_T3_DIR --t3 T3_PUBLIC --out h7.json
```

Run times: about 8 min for H-gate and 8 min for the diagnostic on 4 CPUs; H7 under 1 min.
