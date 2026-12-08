# F8c: flat wooden boards. No two-jaw grasp exists where they lie; a 45 mm slide to the table edge would make two of the three development boards graspable (2026-12-06, CPU, $0, feasibility only)

- **Owner:** "go ahead with the tie-break fix and the input fixes" (logged 22:00). The boards are the second input
  problem F6c named: flat wooden pieces with no gripper candidate (development ep 23 h0, ep 24 h0 / h1; eval ep 25 h0 / h1).
- **GT-free:** our reference and scene export only. Development episodes only. Selection only, no rollouts.
- Not pre-registered: this is a feasibility measurement that decides whether a new primitive is worth building.

## Why there is no candidate
- The boards are about 30 × 132 × 229 mm and 0.3 kg. They lie flat on the support disc (top at z = 0.60 m, radius
  0.24–0.30 m), at most about 6 mm over its edge.
- A Franka pinch needs a jaw on each side:
  - across the board's width: 132 mm, more than the 80 mm opening;
  - across its thickness: one jaw would have to be under the board, inside the table.
- So the candidate filter is right to reject everything. This is a capability gap of a parallel gripper, not a bug.

## Feasibility: slide first, then pinch the overhang (`feasibility.txt`)
- The board is shifted D mm toward the nearest disc edge on every frame (`scripts/f8c_shift_ref.py`), then the
  unchanged selection runs.

| Board | Distance to edge | Kept candidates at D = 0 / 15 / 30 / 45 / 60 mm | Squeeze at 45 mm |
|---|---|---|---|
| ep 23 h0 board 1 | 30 mm inside | 0 / 0 / 6 / 43 / 121 | 47 N (F_min_q 23 N) |
| ep 24 h1 board 2 | 29 mm inside | 0 / 0 / 0 / 52 / 230 | 54 N (F_min_q 27 N) |
| ep 24 h0 board 1 | 121 mm inside | 0 at every D up to 60 mm | — |

- About 15 mm of overhang is enough. The load check then asks for a 40–60 N squeeze, within the 70 N cap.
- **Time available before the lift:** ep 23 h0 0.9 s (g = 18 frames at 20 fps); ep 24 h1 1.75 s; ep 24 h0 0.45 s.
  Eval ep 25 h0 has g = 0, so no time at all; ep 25 h1 has 1.75 s.

## Literature
- **Hang, Morgan & Dollar, RA-L 2019**, "Pre-grasp sliding manipulation of thin objects using soft, compliant, or
  underactuated hands":
  - Top-slide a thin object to the support edge, then grasp the overhang from the side. After the slide the object
    is graspable only if (1) enough of it sticks out for the fingertip, (2) its COM stays on the support, and (3)
    the grasp is reachable.
  - Their planner reached > 90 % planning success within 20 s with 2 cm of passive finger compliance. With a rigid
    hand (no compliance) it planned only 2 % of cases within 60 s. Pressing and sliding needs compliance in the
    pressing direction.
- **Zhou & Held, CoRL 2022**, "Learning to grasp the ungraspable with emergent extrinsic dexterity": an RL policy
  pushes the object against a wall and pivots it to expose a grasp; 78 % grasp-and-lift success over eight real
  objects (CMU report).
- Our simulated gripper is driven through a soft weld to a mocap target, so it has some compliance in the pressing
  direction. That is not the same as Hang et al.'s underactuated fingers.

## Proposed primitive (not built; hypothesis H11)
1. When a hold has no kept candidate and the object is flat on the support within S_MAX of its edge, plan a slide of
   (distance to edge + 15 mm). Set the jaws closed, put them on top of the board on the far side of its COM, press
   with about 10 N (mocap target a few mm below the top), move toward the edge at 10 cm/s, then retreat.
2. Re-run the selection at the slid pose and grasp the overhang (horizontal approach, jaws above and below).
3. Carry the board along the reference shifted by the slide, then blend the shift to zero over the first second of
   the lift.
- **Falsifying experiment:**
  - on ep 23 h0 and ep 24 h1: the slide does not reach ≥ 15 mm overhang without tipping the board, or the hold is
    < 6 / 8 on path;
  - on the other 19 development holds: any change (the primitive must not fire there).
- **Known limits, already measured:**
  - ep 24 h0 (121 mm from the edge, 0.45 s) and eval ep 25 h0 (no time) stay out of reach;
  - the carry blend makes early-hold error larger. The on-path metric uses the hold median, so it may tolerate that;
    unmeasured.

## Prior work in this repository (added 2026-12-07; missed when F8c was written)
- The slide-to-edge grasp for these boards was proposed in October. `docs/research/grasp/audit-boards-ep24-sweeper-rack-ep31.md`
  reviews it, with Bimbo et al. and humans' "flip or slide-to-edge grasp". The work log lists boards as a known weak
  class (TODO #24, slide-to-edge primitive; work log, 23–24 Oct).
- What F8c adds is only the Franka feasibility table (the overhang needed and the squeeze), not the idea.

## Files
- `feasibility.txt`: the selection-only table (scalars).
- `../../scripts/f8c_shift_ref.py`: the shifted-reference tool.
