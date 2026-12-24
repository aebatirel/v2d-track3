"""Feasibility oracle for corner.py: reads the true poses (run_trials4.py --oracle only, never a model's program).
Pushing has no skill in the kit's actions2 library, so the oracle pushes with the robot API itself: the jaw
closed, the gripper vertical, the pads' side faces (2.8 cm wide together) against the middle of the box's face,
a straight push at 3 cm/s. It pushes the big box towards the back wall, then along it towards the side wall, and
repeats (up to 6 pushes in all) until it is flush against both; then it picks the small box with the actions2
skills and puts it on the middle of the big box's top. It only shows that the task is within this arm's and
gripper's reach."""
import numpy as np

from actions2 import *

PAD_FRONT = 0.008        # the pads' side faces: this far from the TCP along the gripper's y axis
PAD_MID = 0.0049         # the closed pads' middle: this far from the TCP along the closing axis
PUSH_Z = 0.0205          # TCP height while pushing (the pads' bottom 4 mm above the table)
APPROACH = 0.015         # start a push this far in front of the face
OVERSHOOT = 0.002        # push the box this much further than flush
GOOD = 0.003             # done when both gaps are under this (the scorer allows 8 mm)
V_PUSH = 0.03
ORDER = 'back_first'      # or 'benign' (a development variant that did worse: see REPORT.md)


def corner_state(truth, s):
    pb, Rb = truth('big')
    C, e1, e2 = s.frame()
    corners = np.array([pb[:2] + Rb[:2, :2] @ np.array([x, y]) for x in (-s.S / 2, s.S / 2)
                        for y in (-s.S / 2, s.S / 2)])
    a1, a2 = np.sort((corners - C) @ e1), np.sort((corners - C) @ e2)
    return pb, Rb, C, e1, e2, float(a2[1]), float(a1[1])


def face_towards(pb, Rb, s, n):
    """The centre (xy) and outward normal of the box's side face whose normal is closest to n."""
    normals = [Rb[:2, 0], -Rb[:2, 0], Rb[:2, 1], -Rb[:2, 1]]
    k = int(np.argmax([v @ n for v in normals]))
    nv = normals[k] / np.linalg.norm(normals[k])
    return pb[:2] + nv * s.S / 2, nv


def push(r, P, d, dist, z_safe, tag, along=None, s=None):
    """Push at the face point P (xy) along d (unit xy) by dist (m) with the closed pads' side faces. If that start
    is out of reach, try points along the face (unit xy `along`, up to 4 cm either way), the nearer to the base
    first."""
    a = float(np.arctan2(d[1], d[0])) + np.pi / 2           # closing axis square to the push
    best = None
    shifts = [0.0]
    if along is not None:
        sgn = -1.0 if (P + along * 0.01) @ (P + along * 0.01) > P @ P else 1.0     # towards the base first
        shifts += [k * sgn * x for x in (0.01, 0.02, 0.03, 0.04) for k in (1, -1)]
    for sh in shifts:
        for az in (a, a + np.pi):                            # the wrist roll nearer 0
            R = topdown_R(az)
            c = np.array([np.cos(az), np.sin(az)])
            start = np.r_[P + (0 if along is None else along * sh) - d * (PAD_FRONT + APPROACH) - c * PAD_MID, PUSH_Z]
            ok, q = r.reach(start, R)
            if ok and (best is None or abs(q[4]) < abs(best[2][4])):
                best = (az, start, q, R, c)
        if best is not None:
            if sh:
                r.log('push_shifted', tag=tag, shift_mm=round(sh * 1000, 1))
            break
    if best is None:
        r.log('push', tag=tag, failure='unreachable')
        return False
    az, start, q, R, c = best
    end = start + np.r_[d * (APPROACH + dist), 0.0]
    above = start + [0, 0, z_safe - PUSH_Z]
    ok, q_above = r.reach(above, R, q)
    r.move_joints(q_above, 1.2, jaw=r.jaw(0.0))
    r.move_line(start, R, 0.8)
    out = r.move_line(end, R, max(0.6, (APPROACH + dist) / V_PUSH))
    r.hold(0.2)
    r.move_line(r.tcp() - np.r_[d * 0.01, 0.0], R, 0.4)
    r.move_line(r.tcp() + [0, 0, z_safe - PUSH_Z], R, 0.6, w_rot=0.08)
    r.log('push', tag=tag, dist_mm=round(dist * 1000, 1), worst_ik_mm=round(out[1] * 1000, 1))
    return True


def push_into_corner(r, truth, s, walls=('back', 'side')):
    """Each push goes towards one wall, at the middle of the box's face nearest square to it: towards the back
    wall until flush (it lines the box up), then along it towards the side wall; repeated while either gap is over
    3 mm (6 pushes at most)."""
    with step(r, 'push into corner') as sp:
        z_safe = s.Hbig + 0.03
        n = 0
        for _ in range(6):
            pb, Rb, C, e1, e2, back, side = corner_state(truth, s)
            if (back < GOOD or 'back' not in walls) and (side < GOOD or 'side' not in walls):
                break
            Pb, nb = face_towards(pb, Rb, s, e2)
            Ps, ns = face_towards(pb, Rb, s, e1)
            cands = []
            if back >= GOOD and 'back' in walls:
                dist = float((pb[:2] - C) @ e2) - s.S / 2 + OVERSHOOT
                cands.append((float(-nb @ e1) if side >= GOOD else -1.0, back, Pb, -e2, dist, 'back'))
            if side >= GOOD and 'side' in walls:
                dist = float((pb[:2] - C) @ e1) - s.S / 2 + OVERSHOOT
                cands.append((float(-ns @ e2) if back >= GOOD else -1.0, side, Ps, -e1, dist, 'side'))
            if ORDER == 'benign' and n == 0:  # first the push whose sideways slide goes towards the other wall
                cands.sort(key=lambda c: (c[0] > -0.03, -c[1]))
            elif ORDER == 'benign':           # then the larger gap
                cands.sort(key=lambda c: -c[1])
            for slide, gap, P, d, dist, tag in cands:
                along = np.array([-d[1], d[0]])
                if push(r, P, d, max(dist, 0.004), z_safe, tag, along=along):
                    n += 1
                    break
            else:
                return sp.fail('unreachable')
        pb, Rb, C, e1, e2, back, side = corner_state(truth, s)
        sp.note(pushes=n, back_mm=round(back * 1000, 1), side_mm=round(side * 1000, 1))
        r.home()
    return None


def stack_small(r, truth, s):
    st = {}

    def find(attempt):
        ps, Rs = truth('small')
        pb, Rb = truth('big')
        goal = np.r_[pb[:2], pb[2] + s.Hbig + 0.001]
        ys = float(np.arctan2(Rs[1, 0], Rs[0, 0]))
        az = [ys + k * np.pi / 2 for k in range(4)]
        plan = plan_grasp(r, ps[:2], s.c, ps[2] + s.c, floor=ps[2], ref=ps, az=az,
                          later=[pose(goal + [0, 0, 0.02]), pose(goal)], first_ok=False, flip=attempt % 2 == 1)
        st.update(goal=goal)
        return plan

    with step(r, 'pick small box') as sp:
        held, why = pick(r, find, retries=2, tag='small', set_down=0.002)
        if held is None:
            return sp.fail(why)
    with step(r, 'small box on top') as sp:
        pb, _ = truth('big')
        goal = st['goal']
        carry(r, held, goal + [0, 0, 0.008], clear=[(pb[:2], s.S * 0.75 + 0.02, s.Hbig)], margin=0.012)
        if not check_holding(r, held)['ok']:
            return sp.fail('dropped')
        lower(r, held, goal, speed=0.02)
        r.hold(0.2)
        let_go(r, held, relax=True, up=0.03)
    return None


def run(r, sk, truth=None, scene=None):
    s = scene
    return push_into_corner(r, truth, s) or stack_small(r, truth, s)
