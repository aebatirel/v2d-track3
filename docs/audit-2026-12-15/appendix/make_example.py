"""Data for the audit page's appendix: one skill (public episode 11, cup into cup) followed from the video tracks
to the commands the home kit sends to the arm.

Reads only so101-viz files (no ground truth reaches the pipeline): data/ep11_video_outputs.npz (our contest
perception's tracks), demo_ep11.json (the skill file), and runs the home kit's own end-to-end test on the simulated
rig (home.test_in_sim.trial, seed 1) with the arm and the executor wrapped so that every command is recorded.

    MUJOCO_GL=egl python make_example.py --v2d-demo <so101-viz>/v2d_demo --out ../data

Needs mujoco, robot_descriptions, scipy, opencv-python-headless, trimesh (the kit's own requirements) and an
OpenGL library for the simulated webcam (EGL or OSMesa).
"""
import argparse
import csv
import json
import os
import sys
import time

import numpy as np


def conv(o):
    if isinstance(o, np.ndarray):
        return conv(o.tolist())
    if isinstance(o, (np.floating, np.integer, np.bool_)):
        o = o.item()
    if isinstance(o, float) and o != o:
        return None
    if isinstance(o, dict):
        return {k: conv(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [conv(v) for v in o]
    return o


def tracks(root):
    """The curves extract_demo.py finds its events on, recomputed with its own functions and formulas."""
    sys.path.insert(0, root)
    import extract_demo as ed
    z = np.load(os.path.join(root, 'data', 'ep11_video_outputs.npz'))
    fps = float(z['fps'])
    pick, place, J = z['beige_cup'], z['blue_cup'], z['right_joints']
    R, o = ed.task_frame(place, pick)
    to_task = lambda p: (p - o) @ R
    cup = to_task(pick[:, :3, 3])
    tip = to_task(0.5 * (J[:, 4] + J[:, 8]))
    h_rel = cup[:, 2] - cup[:15, 2].mean()
    d_hand = np.linalg.norm(tip - cup, axis=1)
    valid = z['right_valid']
    return dict(fps=fps, arrays={k: [list(z[k].shape), str(z[k].dtype)] for k in z.files if z[k].ndim},
                t=np.round(np.arange(len(cup)) / fps, 3), cup_height_cm=np.round(h_rel * 100, 2),
                hand_to_cup_cm=np.where(valid, np.round(d_hand * 100, 2), np.nan),
                sample_frames={str(f): dict(beige_cup_T=np.round(pick[f], 4), thumb_tip=np.round(J[f, 4], 4),
                                            index_tip=np.round(J[f, 8], 4)) for f in (0, 25, 37)})


def run(root, seed):
    sys.path.insert(0, root)
    from home import executor, planner, test_in_sim
    rec = dict(sends=[], reads=[], segments=[], plan=None, task=None)
    clock = {}

    plan0 = planner.plan_pick_place

    def plan_wrap(*a, **k):
        out = plan0(*a, **k)
        rec['plan'] = dict(det=a[2], place_xy=a[3], rim=k.get('rim', 0.02), out=out)
        rec['task'] = planner.task_from_demo(planner.load_demo())
        return out
    test_in_sim.plan_pick_place = plan_wrap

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

        def read(self):
            r = self.a.read()
            rec['reads'].append((float(self.rig.d.time), dict(r)))
            return r

        def send(self, action):
            g = self.a.send(action)
            rec['sends'].append((float(self.rig.d.time), dict(action), dict(g)))
            return g

    t0 = time.time()
    res = test_in_sim.trial(seed, arm_factory=lambda rig: Rec(rig.arm, rig))
    return res, rec, time.time() - t0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--v2d-demo', required=True)
    ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data'))
    ap.add_argument('--seed', type=int, default=1)
    a = ap.parse_args()
    root = os.path.abspath(a.v2d_demo)
    demo = json.load(open(os.path.join(root, 'demo_ep11.json')))
    tr = tracks(root)
    res, rec, wall = run(root, a.seed)
    p = rec['plan']['out']
    # step 5 only: the plan's segments as the executor streamed them
    segs = [s for s in rec['segments'] if s['name'] in ('approach', 'grasp', 'grasp_hold', 'lift', 'carry',
                                                        'return', 'abort')]
    seg_names = [s['name'] for s in rec['segments']]
    i_start = segs[0]['i0'] if segs else 0
    t_start = rec['sends'][i_start][0]
    stream = []
    for i, (t, action, goal) in enumerate(rec['sends'][i_start:], i_start):
        seg = next((s['name'] for s in rec['segments'] if s['i0'] <= i < s['i1']), '')
        stream.append([round(t - t_start, 3), seg] + [round(action[k], 2) for k in sorted(action)])
    keys = sorted(rec['sends'][i_start][1])
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, 'example_ep11_stream.csv'), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['t_s', 'segment'] + keys)
        w.writerows(stream)
    carry = p.get('carry', {})
    obj = np.array(carry.get('object_path', []))
    out = dict(
        made=time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()), seed=a.seed, wall_s=round(wall, 1),
        tracks=tr, skill={k: demo[k] for k in ('source', 'fps', 'frames', 'cup_height_m', 'container_height_m',
                                                'events_frame', 'events_s', 'grasp', 'lift', 'place', 'phases_s')},
        task=rec['task'], plan=dict(det={k: rec['plan']['det'][k] for k in ('center', 'height', 'width', 'shape',
                                                                              'table_z')},
                                    place_xy=rec['plan']['place_xy'], rim=rec['plan']['rim'], grasp=p.get('grasp'),
                                    checks=p.get('checks'), carry_features=carry.get('features'),
                                    carry_T=carry.get('T'), object_path_z=obj[:, 2] if len(obj) else [],
                                    segments=[[n, len(q)] for n, q in p['segments']]),
        executed=dict(segments=[dict(s, t0=round(s['t0'] - t_start, 3), t1=round(s['t1'] - t_start, 3)) for s in segs],
                      all_segment_names=seg_names, n_commands=len(stream), keys=keys,
                      first=rec['sends'][i_start][1], result={k: res.get(k) for k in (
                          'shape', 'dims', 'object_xy', 'place_xy', 'result', 'success', 'det_err_mm',
                          'place_err_mm', 'tilt_deg', 'max_tracking_err_deg', 'grasp', 'sim_s')}))
    json.dump(conv(out), open(os.path.join(a.out, 'example_ep11.json'), 'w'), allow_nan=False)
    print(json.dumps(conv(out['executed']['result'])), f'wall {wall:.1f} s', len(stream), 'commands', seg_names)


if __name__ == '__main__':
    main()
