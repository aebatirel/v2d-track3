# GL pre-registration: grasp-type labels for the 47 G2 holds, by a blinded model (2026-12-07)

**Owner (2026-12-07):** "okay label the 47 hold with you(a vlm) but we gotta know what kind of grasp types are there
first."
Frozen before any label exists. CPU, $0 (model labelling in this session). Public episodes only, no ground truth.

## Why
G2 found no agreement between the pressure map's grasp class and Hands23 (H-G2a AUROC 0.443). Neither side was a
reference, so the failure could not be placed. A careful per-hold label is the missing reference. These labels are
model labels, not ground truth: OpenTouch's GPT-5 grasp labels were about 90 % correct on a human check, and trained
human raters agree at κ 0.54 on the 33 Feix types (Yale) but at κ 0.81 on a 4-class power / precision / intermediate /
non-prehensile scheme (`lit-grasp-type.md` §4–5). So the primary test uses the coarse classes.

## The label set (first, as the owner asked)
`gl_label_guide.md`, frozen with this file and given unchanged to every labeller:
- a factorised label (view, contact type, power class, opposition, thumb), then the closest of Feix's 33 types;
- contact types outside Feix's taxonomy: non-prehensile palm, non-prehensile fingers, and hook (a load hanging from
  curled fingers), because our holds include boards pushed flat and dust pans carried by a slot.

## Material
- The 47 holds of `results/g-20261207/g2_type.json` (39 data B, 8 dev; 15 public episodes; 9 objects).
- Per hold one image sheet from the public `ego_cam_a` video (`scripts/gl_frames.py`): three hand close-ups at 20 / 50 /
  80 % of the hold plus the middle frame in full. Crops are centred on Hands23's hand box (location only); all 47 holds
  got a box crop. Hold ids are shuffled (seed 0).
- The labellers see only: the guide, `holds.json` (object, which hand, seconds) and the sheets. They do not see the
  pressure map, the palm share, Hands23's class, our class, or any result.

## Labellers
- **Pass 1** and **pass 2**: independent fresh model sub-sessions (same model family as the analyst), each told to
  open only the guide, `holds.json` and the sheets. Pass 1 splits the holds H01–H24 / H25–H47 between two sub-sessions;
  pass 2 splits them odd / even. The analyst does not edit labels; malformed output is re-requested once, for that
  hold only, and logged.
- Caveat stated in advance: two passes of one model share its biases, so pass-to-pass agreement overstates
  reliability. Only an owner spot check measures accuracy.
- **Owner (optional):** the owner may label any holds from the same sheets and guide. Reported separately.

## Analysis (`scripts/gl_score.py`, frozen with this file)
- coarse4 per label: `other` if the hand is not visible or the contact is not prehensile, else the power class.
- **Reliability gate:** Cohen's κ, pass 1 vs pass 2, coarse4 over the 47 holds. κ < 0.40 makes H-G2c INVALID.
- **H-G2c:** on tracked holds with a palm share whose consensus (both passes agree) is power, intermediate or
  precision, the pressure map's palm share separates power from the rest: AUROC ≥ 0.65 → not falsified; < 0.65 →
  falsified; INVALID if a class has fewer than 3 holds. Same threshold as H-G2a.
- **Descriptive (no verdict):**
  - what grasp types occur: contact, coarse and Feix counts per pass, consensus per object;
  - per-pass AUROC;
  - agreement with Hands23 (power vs not) and with our class;
  - Feix exact agreement between passes.
- **Owner labels**, if ≥ 10 holds: owner vs model agreement, and H-G2c recomputed on the owner's labels (reported
  next to the model verdict, not replacing it).

## What would change what we do
- H-G2c not falsified: the palm-share class is usable as a weak power / precision flag, e.g. to choose a wrap vs a
  pinch seed (G4).
- Falsified with a valid gate: the minimum-force pressure map does not carry grasp type, even against a careful
  label. Grasp type would have to come from the hand shape, not from the load split.
- INVALID on the gate: model labels are too unstable on these images; only owner labels can settle it.
