#!/usr/bin/env python3
"""Data for Appendix C of the audit page (review of 18 Dec): writes data/review_2026_12_18.json.

1. The approach snap. Re-runs the kit's pick-and-place test (home.test_in_sim.trial, seeds 1-12, simulated rig,
   CPU) twice: as committed, and with one change applied as a monkeypatch (no kit file is edited): after a joint move
   to a pose that the IK solved for a target p, the planner's p_target is set to p, so the next straight move starts
   from that target (start_point already does this after tracked moves). Records, per seed, the largest change of
   any arm joint's speed between two 10 ms plan samples during the approach, success and placement error; and, for
   seed 1, the fastest arm joint's speed around the join. Also scans the brim-grasp plate plans (plate_sim seeds
   23000-23005) for the same kind of snap.
2. The real plate runs of 13 Dec (side pinch, runs 5-8), from so101-viz branch claude/plate-real-export-2026-12-15,
   folder v2d_demo/results/plate_real_2026-12-13: the plate's height as run (forward kinematics of the measured
   joints, plate in hand by the kit's model) over the share of the carry, as that export's summarize.py computes it
   (operator pause removed), and commanded-vs-measured tracking by segment.

  MUJOCO_GL=egl python make_review.py --v2d-demo <so101-viz>/v2d_demo --export <export folder> --out ../data
"""
import argparse
import csv
import json
import os
import sys
import time

import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('--v2d-demo', required=True)
ap.add_argument('--export', required=True)
ap.add_argument('--out', required=True)
a = ap.parse_args()
sys.path.insert(0, a.v2d_demo)
from home import planner, test_in_sim, plate as plate_prog, plate_sim  # noqa: E402
from home.rig import N_ARM  # noqa: E402

T0 = time.time()
KR = planner.KinRobot
FIX = [False]
ik0, mj0 = KR.ik, KR.move_joints


def ik(self, p, R, q0, *args, **kw):
    q, ep, er = ik0(self, p, R, q0, *args, **kw)
    if FIX[0] and not kw.get('brake'):
        self._solved = getattr(self, '_solved', {})
        self._solved[q[:N_ARM].round(9).tobytes()] = np.array(p, float)
    return q, ep, er


def move_joints(self, q_target, T, jaw=None):
    mj0(self, q_target, T, jaw)
    if FIX[0]:
        p = getattr(self, '_solved', {}).get(np.asarray(q_target)[:N_ARM].round(9).tobytes())
        if p is not None:
            self.p_target = p


KR.ik, KR.move_joints = ik, move_joints
cap = {}
pp0 = planner.plan_pick_place


def wrap_pp(*args, **kw):
    o = pp0(*args, **kw)
    cap['o'] = o
    return o


test_in_sim.plan_pick_place = wrap_pp


def seg_stats(Q):
    Q = np.degrees(np.asarray(Q)[:, :N_ARM])
    v = np.diff(Q, axis=0) / 0.01
    dv = np.abs(np.diff(v, axis=0)).max(1)
    i = int(dv.argmax())
    return float(dv[i]), (i + 1) * 0.01, v


snap = {'seeds': [], 'trace': {}}
for mode in ('base', 'fix'):
    FIX[0] = mode == 'fix'
    for s in range(1, 13):
        cap.clear()
        r = test_in_sim.trial(s)
        segs = cap['o']['segments']
        name, Q = segs[0]
        assert name == 'approach'
        dv, t_at, v = seg_stats(Q)
        snap['seeds'].append(dict(mode=mode, seed=s, success=bool(r.get('success')),
                                  place_err_mm=r.get('place_err_mm', r.get('place_err')),
                                  approach_max_speed_change_deg_s=round(dv, 1), at_plan_t_s=round(t_at, 2)))
        if s == 1:
            sp = np.abs(v).max(1)
            t = (np.arange(len(sp)) + 1) * 0.01
            m = (t >= 2.6) & (t <= 4.6)
            snap['trace'][mode] = dict(t=[round(x, 2) for x in t[m]], fastest_joint_deg_s=[round(float(x), 2) for x in sp[m]])
            if mode == 'base':
                Qd = np.degrees(np.asarray(Q)[:, :N_ARM])
                i = int(round(t_at / 0.01))
                snap['seed1_join'] = dict(t_s=round(t_at, 2), before=[round(float(x), 3) for x in Qd[i - 1]],
                                          after=[round(float(x), 3) for x in Qd[i]],
                                          joints=['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll'])
FIX[0] = False
qp0 = plate_prog.plan_plate


def wrap_plate(*args, **kw):
    o = qp0(*args, **kw)
    cap['p'] = o
    return o


plate_prog.plan_plate = wrap_plate
snap['plate_seeds'] = []
for s in range(23000, 23006):
    cap.clear()
    r = plate_sim.trial(s)
    worst = max(seg_stats(Q)[0] for _, Q in cap['p']['segments']) if cap.get('p') and cap['p'].get('segments') else None
    snap['plate_seeds'].append(dict(seed=s, result='placed' if r.get('success') else r.get('failure'),
                                    worst_speed_change_deg_s=None if worst is None else round(worst, 1)))
snap['wall_s'] = round(time.time() - T0, 1)


# ---- real plate runs
def rows(p):
    with open(p) as f:
        return list(csv.DictReader(f))


RUNS = [('20261213_002036', 5), ('20261213_003942', 6), ('20261213_004659', 7), ('20261213_004945', 8)]
num = {(r['run_id'], r['kind']): r for r in rows(os.path.join(a.export, 'numbers.csv'))}
ev = {r['run_id']: r for r in rows(os.path.join(a.export, 'events.csv'))}
real = []
for rid, k in RUNS:
    m = json.load(open(os.path.join(a.export, f'run_{rid}_metrics.json')))
    D = m['plate_spec']['diameter']
    seat = m['numbers']['planned']['seat_centre_z_mm'] / 1000
    n = m['numbers']['as_run']
    arm = rows(os.path.join(a.export, f'run_{rid}_arm.csv'))
    xs, ys, segs = [], [], {}
    for r in arm:
        t = float(r['t_s'])
        if n['lift_t'] <= t <= n['setdown_t'] and r['plate_in_hand'] == '1':
            tt = t - n['lift_t'] - ((n.get('operator_pause_at_hover_s') or 0) if r['segment'] in ('insert', 'shift') else 0)
            xs.append(round(tt / n['carry_s'], 4))
            ys.append(round((float(r['plate_meas_z_m']) - seat) / D, 4))
            segs.setdefault(r['segment'], xs[-1])
    seg = {}
    for r in arm:
        e = 1000 * np.linalg.norm([float(r[f'tcp_cmd_{c}_m']) - float(r[f'tcp_meas_{c}_m']) for c in 'xyz'])
        seg.setdefault(r['segment'], []).append(e)
    nr = num[(rid, 'as run')]
    real.append(dict(
        run=k, run_id=rid, diameter_m=D, share=xs, height_D=ys, segment_start_share=segs,
        peak_D=float(nr['peak_height_D']), turned_90_share=float(nr['turned_up_90pct_at_share']),
        hover_D=float(nr['hover_height_D']), carry_s=float(nr['carry_s']),
        pause_s=float(nr['operator_pause_s']),
        release_lowest_minus_floor_mm=float(nr['plate_lowest_minus_floor_at_release_mm']),
        after=ev[rid]['plate_after_release'],
        tracking_mm={s: dict(median=round(float(np.median(v)), 1), max=round(float(np.max(v)), 1), n=len(v))
                     for s, v in seg.items()}))
out = dict(snap=snap, real=real, so101_viz_commit='86b9dcc',
           export_branch='claude/plate-real-export-2026-12-15 (7e407e1)')
os.makedirs(a.out, exist_ok=True)
p = os.path.join(a.out, 'review_2026_12_18.json')
json.dump(out, open(p, 'w'), indent=1)
print('wrote', p, f'{os.path.getsize(p):,} bytes in {time.time() - T0:.0f} s')
for r in snap['seeds']:
    print(r)
print(snap['plate_seeds'])
for r in real:
    print(r['run'], r['peak_D'], r['release_lowest_minus_floor_mm'], r['after'], len(r['share']))
