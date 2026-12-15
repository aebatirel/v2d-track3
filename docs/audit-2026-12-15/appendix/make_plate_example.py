"""Data for the audit page's appendix B: putting a plate into a dish rack, followed from the videos to the commands the
home kit sends to the arm, and compared with the one real plate we tracked from a person's video (HD-EPIC).

Reads only so101-viz files: skill_rack.json (made by extract_rack.py from our contest pipeline's tracks of public
episodes 27, 12 and 13; no motion capture), hdepic/results/plate1_*_v1.json (the HD-EPIC plate, tracked with SAM 2
and the dataset's Aria SLAM poses), and runs the home kit's own plate test on the simulated rig
(home.plate_sim.trial, one seed) with the planner, the executor and the arm wrapped so that the plan and every
command are recorded. The simulator's plate pose is read after each command for the diagnostics only: the program
never sees it.

    MUJOCO_GL=egl python make_plate_example.py --v2d-demo <so101-viz>/v2d_demo --out ../data

Needs the same packages as make_example.py.
"""
import argparse
import csv
import json
import os
import sys
import time

import numpy as np

from make_example import conv

VALID = [67] + list(range(80, 95))       # HD-EPIC frames where the plate's outline is whole (hdepic/plate1_numbers.py)


def human(root):
    """The V2D episodes behind skill_rack.json and the HD-EPIC plate, as heights above the dish's own rest position
    in dish heights (a plate standing on its edge: its diameter) against the share of the carry (lift to set-down)."""
    sk = json.load(open(os.path.join(root, 'skill_rack.json')))
    v2d = {}
    for ep in sk['used']:
        e = sk['episodes'][str(ep)]
        D = e['dish_height_m']
        fe = e['frames_events']
        carry = fe['set_down'] - fe['lift']
        v2d[str(ep)] = dict(
            dish=e['dish'], dish_height_m=D, fps=e['fps'], frames_events=fe, carry_s=e['carry_s'],
            s=e['path']['s'], rise_over_D=[round(r / D, 3) for r in e['path']['rise']], turn=e['path']['turn'],
            share=dict(enter_rack=round((fe['enter_rack'] - fe['lift']) / carry, 3),
                       over_spot=round((fe['over_spot'] - fe['lift']) / carry, 3)),
            **{k: e[k] for k in ('turn_deg', 'turn_window_over_carry', 'peak_above_rest_m', 'hover_above_rest_m',
                                 'clearance_at_enter_m', 'peak_clearance_m', 'final_descent_speed_mps', 'last_5cm_s',
                                 'release_wait_s', 'peak_speed_mps', 'rack')})
    H = os.path.join(root, 'hdepic', 'results')
    num = json.load(open(os.path.join(H, 'plate1_numbers_v1.json')))
    tr = json.load(open(os.path.join(H, 'plate1_track3d_v1.json')))
    D = num['plate_diameter_m']['median']
    zr = tr['C_rest'][2]
    t_lift, t_set = num['times_s']['lift_palm'], num['times_s']['set_down']
    sh = lambda t: round((t - t_lift) / (t_set - t_lift), 3)
    pts = [dict(frame=r['k'], t=round(r['t'], 3), share=sh(r['t']), rise_over_D=round((r['C'][2] - zr) / D, 3),
                rise_cm=round((r['C'][2] - zr) * 100, 1))
           for r in tr['track'] if r['k'] in VALID and not r['cut']]
    palm = []
    for r in tr['track']:
        if r.get('palm') is not None and t_lift - 0.2 <= r['t'] <= t_set + 0.6:
            palm.append(dict(t=round(r['t'], 3), share=sh(r['t']), palm_above_rest_cm=round((r['palm'][2] - zr) * 100,
                                                                                            1)))
    hd = dict(source=num['source'], licence='CC BY-NC 4.0 (non-commercial)', diameter_m=D,
              times_s=num['times_s'], carry_s=num['carry_s'], valid_frames=VALID, points=pts, palm=palm,
              over_spot_share=sh(num['times_s']['over_spot']),
              hover_over_D=[round(num['hover_above_rest_m']['low'] / D, 3),
                            round(num['hover_above_rest_m']['high'] / D, 3)],
              **{k: num[k] for k in ('peak_centre_above_rest_m', 'peak_centre_above_rest_over_D', 'peak_speed_mps',
                                     'hover_above_rest_m', 'final_descent_s', 'final_descent_speed_mps',
                                     'release_wait_s', 'not_measured', 'plate2')})
    return dict(skill_main=sk['main'], skill_summary=sk['summary'], v2d=v2d, hdepic=hd)


def run(root, seed):
    sys.path.insert(0, root)
    from home import executor, plate as plate_prog, plate_sim
    from home.planner import KinRobot
    from sim import rack as simrack
    rec = dict(sends=[], segments=[], plan=None, plate=[])
    clock = {}

    plan0 = plate_prog.plan_plate

    def plan_wrap(kin, jm, q0, ps, c, rs, sk, **k):
        out = plan0(kin, jm, q0, ps, c, rs, sk, **k)
        # the plate's centre as planned: the TCP pose by forward kinematics, the plate held at `loc` in the gripper
        rb = KinRobot(kin.m, np.asarray(q0, float))
        loc = np.asarray(out['loc'], float)
        rows = []
        t = 0.0
        for name, Q in out['segments']:
            for q in Q:
                p, R = rb.fk(q)
                n = R[:, 2]                                          # the plate's axis (it lies in the gripper's x-y)
                rows.append((round(t, 2), name, *(p + R @ loc).round(4), round(float(np.degrees(np.arccos(
                    min(1.0, abs(n[2]))))), 1)))
                t += 0.01
        rec['plan'] = dict(ps=plate_prog.spec_dict(ps), rs=plate_prog.spec_dict(rs), c=list(map(float, c)),
                           sk=sk, out={k: out.get(k) for k in ('ok', 'reason', 'checks', 'carry_clearance_mm',
                                                                'turn_up_out_mm', 'insert_tilt_deg', 'tilts_tried',
                                                                'expected_gap_mm', 'gap_open_mm', 'grasp', 'loc')},
                           segments=[[n, len(Q)] for n, Q in out['segments']], centre=rows)
        return out
    plate_prog.plan_plate = plan_wrap

    run0 = executor.Executor.run

    def run_wrap(self, Q, name, *a, **k):
        i0, t0 = len(rec['sends']), clock['t']()
        try:
            return run0(self, Q, name, *a, **k)
        finally:
            rec['segments'].append(dict(name=name, t0=t0, t1=clock['t'](), i0=i0, i1=len(rec['sends']),
                                        n_plan=len(Q)))
    executor.Executor.run = run_wrap

    class Rec:
        def __init__(self, arm, rig):
            self.a, self.rig = arm, rig
            clock['t'] = lambda: float(rig.d.time)

        def __getattr__(self, n):
            return getattr(self.a, n)

        def send(self, action):
            g = self.a.send(action)
            rig = self.rig
            rec['sends'].append((float(rig.d.time), dict(action), dict(g)))
            s = rig.scene_info['rack_scene']
            P, Rm = rig.object_pose()                                 # diagnostics only
            st = simrack.plate_state(s, P, Rm)
            rec['plate'].append((round(float(rig.d.time), 3), *np.round(st['centre'], 4), round(st['lean'], 1)))
            return g

    class RecRig(plate_sim.SimRig):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self.arm = Rec(self.arm, self)
    plate_sim.SimRig = RecRig
    t0 = time.time()
    res = plate_sim.trial(seed)
    return res, rec, time.time() - t0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--v2d-demo', required=True)
    ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data'))
    ap.add_argument('--seed', type=int, default=23000)
    a = ap.parse_args()
    root = os.path.abspath(a.v2d_demo)
    hum = human(root)
    res, rec, wall = run(root, a.seed)
    P = rec['plan']
    D = P['ps']['diameter']
    C = np.array([r[2:5] for r in P['centre']], float)
    names = [r[1] for r in P['centre']]
    tp = np.array([r[0] for r in P['centre']])
    tilt = np.array([r[5] for r in P['centre']])
    # the carry, as for the people: from the lift (the turn-up starts) to the set-down (the end of the insert's
    # descent, before the wait); heights above where the plate's centre ends up (seated) in plate diameters
    i_lift = names.index('turn_up')
    ins = [i for i, n in enumerate(names) if n == 'insert']
    z_seat = C[ins[-1], 2]
    i_set = next(i for i in ins if C[i, 2] <= z_seat + 0.0005)
    sh = (tp - tp[i_lift]) / (tp[i_set] - tp[i_lift])
    keep = np.arange(i_lift, i_set + 1)
    step = max(1, len(keep) // 120)
    sel = np.r_[keep[::step], i_set]
    seg_edges = {}
    for i, n in enumerate(names):
        seg_edges.setdefault(n, [i, i])[1] = i
    plan_path = dict(share=sh[sel].round(3), rise_over_D=((C[sel, 2] - z_seat) / D).round(3),
                     rise_cm=((C[sel, 2] - z_seat) * 100).round(1), turn=(np.clip(tilt[sel] / 90, 0, 1)).round(3),
                     segment=[names[i] for i in sel], t_s=(tp[sel] - tp[i_lift]).round(2))
    seg_share = {n: [round(float(sh[i0]), 3), round(float(sh[i1]), 3)] for n, (i0, i1) in seg_edges.items()
                 if i1 >= i_lift and i0 <= i_set}
    seg_t = {n: [round(float(tp[i0]), 2), round(float(tp[i1] + 0.01), 2)] for n, (i0, i1) in seg_edges.items()}
    turn_done = float(sh[next(i for i in keep if tilt[i] >= 0.9 * tilt[i_set])])
    # executed: the commands from the approach on, and the simulated plate (diagnostic)
    segs = [s for s in rec['segments'] if s['name'] in ('approach', 'grasp', 'turn_up', 'carry', 'hover', 'insert',
                                                       'release', 'return', 'abort')]
    i_start = segs[0]['i0']
    t_start = rec['sends'][i_start][0]
    keys = sorted(rec['sends'][i_start][1])
    stream = []
    for i, (t, action, goal) in enumerate(rec['sends'][i_start:], i_start):
        seg = next((s['name'] for s in rec['segments'] if s['i0'] <= i < s['i1']), '')
        stream.append([round(t - t_start, 3), seg] + [round(action[k], 2) for k in keys])
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, 'example_plate_stream.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['t_s', 'segment'] + keys)
        w.writerows(stream)
    sim_all = np.array([r for r in rec['plate'] if r[0] >= t_start], float)
    sim_plate = [dict(t=round(r[0] - t_start, 2), z_cm=round(r[3] * 100, 1), lean_deg=r[4]) for r in sim_all[::10]]
    # the simulated plate over the same carry (diagnostic): the executor runs the plan at half speed, so the set-down
    # comes twice the plan's descent time after the insert segment starts; heights above where it finally stood
    ex_seg = {s['name']: s for s in segs}
    speed = 0.5
    te0 = ex_seg['turn_up']['t0'] + t_start
    te1 = ex_seg['insert']['t0'] + t_start + (tp[i_set] - seg_t['insert'][0]) / speed
    z_rest = float(np.median(sim_all[sim_all[:, 0] > ex_seg['release']['t1'] + t_start - 0.5, 3]))
    m = (sim_all[:, 0] >= te0) & (sim_all[:, 0] <= te1)
    sh_e = (sim_all[m, 0] - te0) / (te1 - te0)
    rz_e = (sim_all[m, 3] - z_rest) / D
    rz_p = np.interp(sh_e, sh[keep], (C[keep, 2] - z_seat) / D)
    se = np.r_[np.arange(0, m.sum(), max(1, m.sum() // 120)), m.sum() - 1]
    sim_path = dict(share=sh_e[se].round(3), rise_over_D=rz_e[se].round(3), rest_z_m=round(z_rest, 4),
                    max_diff_from_plan_mm=round(float(np.abs(rz_e - rz_p).max() * D * 1000), 1),
                    median_diff_from_plan_mm=round(float(np.median(np.abs(rz_e - rz_p)) * D * 1000), 1),
                    carry_s=round(float(te1 - te0), 2))
    # a timing offset makes big height differences where the path is steep: the shift (run seconds) that fits best
    fit = []
    for lag in np.arange(-1.0, 1.01, 0.1):
        d_ = np.abs(rz_e - np.interp(sh_e - lag / (te1 - te0), sh[keep], (C[keep, 2] - z_seat) / D)) * D * 1000
        fit.append((round(float(lag), 1), round(float(d_.max()), 1), round(float(np.median(d_)), 1)))
    best = min(fit, key=lambda f: f[1])
    sim_path.update(best_shift_s=best[0], max_diff_at_best_shift_mm=best[1], median_diff_at_best_shift_mm=best[2])
    sk = P['sk']
    ck = P['out']['checks'] or {}
    rs = P['rs']
    used = dict(
        clearance_at_enter_over_dish_height=dict(
            value=sk['clearance_at_enter_over_dish_height'], becomes='carry height: the plate\'s lowest point this '
            'far over the rack\'s top (x the plate\'s diameter; 35, 20 or 12 mm if out of reach)',
            here_mm=P['out']['carry_clearance_mm'], wanted_mm=round(sk['clearance_at_enter_over_dish_height'] * D * 1000)),
        hover_clearance_over_dish_height=dict(
            value=sk['hover_clearance_over_dish_height'], becomes='hover: the plate\'s lowest point this far over the '
            'fins (x diameter, at least 8 mm), then a wait', here_mm=round(max(0.008, sk['hover_clearance_over_dish_height']
                                                                               * D) * 1000, 1)),
        final_descent_speed_mps=dict(value=sk['final_descent_speed_mps'], becomes='insert speed, halved in the plan '
                                     '(TIME_SCALE 2), halved again by the executor at speed 0.5',
                                     plan_mps=round(sk['final_descent_speed_mps'] / 2, 4),
                                     run_mps=round(sk['final_descent_speed_mps'] / 4, 4)),
        release_wait_s=dict(value=sk['release_wait_s'], becomes='wait in the slot before opening, x2 in the plan',
                            plan_s=round(sk['release_wait_s'] * 2, 2), run_s=round(sk['release_wait_s'] * 4, 2)))
    not_used = ['peak_clearance_over_dish_height', 'turn_start_over_carry', 'turn_end_over_carry',
                'turn_done_before_final_descent_min', 'last_5cm_s', 'peak_speed_mps']
    out = dict(
        made=time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()), seed=a.seed, wall_s=round(wall, 1), **hum,
        plan=dict(plate=P['ps'], rack=rs, plate_xy=P['c'], skill_used=used, skill_not_used=not_used,
                  checks=ck, carry_clearance_mm=P['out']['carry_clearance_mm'], insert_tilt_deg=P['out']['insert_tilt_deg'],
                  segments=P['segments'], segment_share=seg_share, segment_t=seg_t, path=plan_path,
                  carry_s=round(float(tp[i_set] - tp[i_lift]), 2), turn_done_share=round(turn_done, 3),
                  start_over_D=round(float((C[i_lift, 2] - z_seat) / D), 3),
                  peak_over_D=round(float((C[keep, 2].max() - z_seat) / D), 3),
                  peak_share=round(float(sh[keep[np.argmax(C[keep, 2])]]), 3),
                  hover_over_D=round(float((C[seg_edges['hover'][1], 2] - z_seat) / D), 3),
                  seat_centre_z_m=round(float(z_seat), 4), rack_top_over_floor_mm=round((rs['top'] - rs['floor']) * 1000)),
        executed=dict(segments=[dict(s, t0=round(s['t0'] - t_start, 3), t1=round(s['t1'] - t_start, 3)) for s in segs],
                      all_segment_names=[s['name'] for s in rec['segments']], n_commands=len(stream), keys=keys,
                      first=rec['sends'][i_start][1], sim_plate=sim_plate, sim_path=sim_path,
                      result={k: res.get(k) for k in ('success', 'failure', 'slot', 'lean_deg', 'bottom_mm',
                                                      'plate_err_mm', 'zero_err_deg', 'focal_err_pct', 'slot_free',
                                                      'plan_plate_from_tcp_mm', 'scene')},
                      program_result=(res.get('program') or {}).get('result'),
                      trace=res.get('plate_trace')))
    json.dump(conv(out), open(os.path.join(a.out, 'example_plate.json'), 'w'), allow_nan=False)
    print(json.dumps(conv(out['executed']['result'])), f'wall {wall:.1f} s', len(stream), 'commands',
          out['executed']['all_segment_names'])
    print(json.dumps(conv({k: v for k, v in out['plan'].items() if k not in ('path', 'checks', 'rack', 'plate')})))


if __name__ == '__main__':
    main()
