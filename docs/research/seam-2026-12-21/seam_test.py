#!/usr/bin/env python3
"""Seam path test (21 Dec 2026): can the SO-101 hold a welding torch or a soldering iron on its seam, what is the best
path, and how closely does the simulated arm follow it?

Everything runs on the kit's own MuJoCo model of the arm (so101-viz v2d_demo/home/rig.py) and its simulated rig with
the servo model fitted to the owner's arm (home/simrig.py, servo='fitted'). Nothing in the kit is changed.

Parts:
 1. Tool mounts. A pen-sized tool (handle in the jaws, then a neck bent by beta = 0, 22, 45 or 90 degrees) is fixed to
    the gripper. The arm's lift, elbow and wrist-flex axes are parallel, so with a straight tool (beta 0) the tool's
    axis always lies in the arm's vertical plane and the wrist roll only spins the tool about itself.
 2. Feasibility. For each mount: five fillet welds on a miniature part (four straight seams facing different ways and
    one round seam around a pipe) and 20 solder pads on a board with two tall parts. The IK solves the tool tip's
    position (3) and the tool axis (2) exactly, within the joint limits, and checks clearance of the arm, gripper and
    tool against the parts (MuJoCo collision, convex hulls). Also with a 10 degree tolerance cone on the tool axis.
 3. Best path. With one mount: the order of the seams or pads, the direction of each weld, the iron's approach
    direction and the IK branch, chosen to minimise the time spent moving between them (exact dynamic programming
    for the welds; 2-opt then dynamic programming for the pads), against the order and choices a plain program would
    take.
 4. Execution. The best paths are streamed at 30 Hz to the simulated rig (fitted servos, gravity sag, a 30 g tool) as
    LeRobot action dicts, with the rig's true joint map (perfect calibration), and the tool tip is measured against
    the seam. Repeated with the real arm's earlier 6 Hz bus and with ideal servos.
 5. Calibration. What constant joint-zero errors of 0.5, 1 and 2 degrees do to the tool tip along the same paths.

Tolerances used to judge the results are typical values, not measured here: fillet weld (short-circuit MIG with
about 1 mm wire) tip within 1 mm of the seam line, contact-tip-to-work distance within 2 mm, work and travel angles
within 10 degrees, travel speed within 10 %; soldering: tip within 0.5 mm of the pad centre, tilt within 15 degrees.

  MUJOCO_GL=egl python seam_test.py --v2d-demo <so101-viz>/v2d_demo --out results
"""
import argparse
import json
import os
import sys
import time

import mujoco
import numpy as np
from scipy.optimize import least_squares

ap = argparse.ArgumentParser()
ap.add_argument('--v2d-demo', required=True)
ap.add_argument('--out', required=True)
ap.add_argument('--mounts', default='0,22,45,90')
ap.add_argument('--best-mount', type=float, default=None, help='mount for parts 3-5 (default: the most feasible)')
a = ap.parse_args()
sys.path.insert(0, a.v2d_demo)
from home.rig import Kin, arm_spec  # noqa: E402
from home.executor import Abort, Executor  # noqa: E402
from home.simrig import REST_POSES, SimRig  # noqa: E402

T0 = time.time()
D2R = np.pi / 180
RNG = np.random.default_rng(0)

# ------------------------------------------------------------------------------------------------ tool and parts
H_HANDLE, L_NECK = 0.03, 0.06            # handle beyond the jaws' TCP, then the neck to the tip (m)
TOOL_MASS = 0.03
CTWD = 0.012                             # welding: contact tip to work distance
TRAVEL = 0.005                           # welding travel speed, m/s
WORK_DEG, PUSH_DEG = 45.0, 10.0          # fillet: work angle (bisects the corner), push travel angle
SOLDER_TILT_DEG = 45.0                   # soldering iron at 45 deg to the board
DWELL_S = 3.0
STEP = 0.002                             # seam sampling (m)
JAW_GAP = 0.012                          # the handle is 12 mm thick
Z_BASE = 0.006                           # weld base plate top
Z_BOARD = 0.012                          # PCB top (in a holder)
OMEGA = 1.0                              # joint speed limit for moves between seams, rad/s (min-jerk)
CLEAR = 0.002                            # required clearance (m)


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def weld_parts():
    """Five fillet welds on a 6 mm base plate. Each vertical plate is 4 mm thick and 25 mm tall. n_v points from the
    plate to the torch side. Returns seams and the geoms (box: centre, half sizes, yaw; cyl: centre, r, half h)."""
    seams, geoms = [], [('box', (0.21, 0.0, Z_BASE / 2), (0.10, 0.13, Z_BASE / 2), 0.0)]

    def straight(name, p0, p1, n_v):
        p0, p1, n_v = np.r_[p0, Z_BASE], np.r_[p1, Z_BASE], unit(np.r_[n_v, 0])
        t = unit(p1 - p0)
        L = np.linalg.norm(p1 - p0)
        c = (p0 + p1) / 2 - n_v * 0.002 + [0, 0, 0.0125]
        geoms.append(('box', tuple(c), (L / 2 + 0.004, 0.002, 0.0125), float(np.arctan2(t[1], t[0]))))
        seams.append(dict(name=name, kind='line', p0=p0, p1=p1, n_v=n_v))

    straight('S1 radial', (0.17, 0.08), (0.23, 0.08), (0, -1))        # plate runs away from the robot, torch inside
    straight('S2 far, facing the robot', (0.285, 0.03), (0.285, -0.03), (-1, 0))
    straight('S3 near, facing away', (0.135, -0.03), (0.135, 0.03), (1, 0))
    straight('S4 diagonal', (0.185, 0.035), (0.225, -0.005), (1, 1))
    pc, rp = np.array([0.22, -0.085]), 0.015
    geoms.append(('cyl', (pc[0], pc[1], Z_BASE + 0.0125), rp, 0.0125))
    seams.append(dict(name='S5 round, pipe', kind='circle', c=np.r_[pc, Z_BASE], r=rp))
    return seams, geoms


def seam_samples(s, direction=1, theta0=0.0, arc_deg=360.0):
    """Points along a seam with the torch's target axis (pointing into the work) and the tool tip target."""
    out = []
    if s['kind'] == 'line':
        p0, p1 = (s['p0'], s['p1']) if direction > 0 else (s['p1'], s['p0'])
        n = int(round(np.linalg.norm(p1 - p0) / STEP))
        t = unit(p1 - p0)
        for i in range(n + 1):
            P = p0 + (p1 - p0) * i / n
            out.append((P, t, s['n_v']))
    else:
        n = int(round(np.radians(arc_deg) * s['r'] / STEP))
        for i in range(n + 1):
            th = theta0 + direction * np.radians(arc_deg) * i / n
            nv = np.array([np.cos(th), np.sin(th), 0.0])
            t = direction * np.array([-np.sin(th), np.cos(th), 0.0])
            out.append((s['c'] + s['r'] * nv, t, nv))
    res = []
    for P, t, nv in out:
        aw = -unit(np.array([0, 0, 1.0]) + nv) if WORK_DEG == 45 else None
        ax = unit(np.cos(PUSH_DEG * D2R) * aw + np.sin(PUSH_DEG * D2R) * t)
        res.append(dict(P=P, axis=ax, tip=P - CTWD * ax))
    return res


def solder_parts():
    """A 50 x 40 mm board, two header rows of 8 pads (2.54 mm pitch), a capacitor (8 mm, 12 mm tall) and a relay
    (10 x 10 x 15 mm), each with two pads next to it."""
    geoms = [('box', (0.21, 0.0, Z_BOARD / 2), (0.025, 0.02, Z_BOARD / 2), 0.0),
             ('cyl', (0.188, 0.012, Z_BOARD + 0.006), 0.004, 0.006),
             ('box', (0.232, -0.012, Z_BOARD + 0.0075), (0.005, 0.005, 0.0075), 0.0)]
    pads = []
    for row, x in (('J1', 0.200), ('J2', 0.214)):
        for i in range(8):
            pads.append((f'{row}.{i + 1}', np.array([x, -0.0089 + 0.00254 * i, Z_BOARD])))
    pads += [('C1.1', np.array([0.1815, 0.012, Z_BOARD])), ('C1.2', np.array([0.1945, 0.012, Z_BOARD])),
             ('K1.1', np.array([0.232, -0.0205, Z_BOARD])), ('K1.2', np.array([0.2235, -0.012, Z_BOARD]))]
    return pads, geoms


def solder_axis(phi):
    """Iron axis pointing into the pad: tilted 45 deg from the board, its horizontal part pointing along phi."""
    tl = SOLDER_TILT_DEG * D2R
    return np.array([np.cos(tl) * np.cos(phi), np.cos(tl) * np.sin(phi), -np.sin(tl)])


# ------------------------------------------------------------------------------------------------ kinematics
def add_tool(spec, beta_deg, contype):
    m0 = arm_spec().compile()
    tcp = m0.site_pos[m0.site('tcp').id].copy()
    a0, b = np.array([0, 0, -1.0]), np.array([0, 1.0, 0])
    be = beta_deg * D2R
    u = np.cos(be) * a0 + np.sin(be) * b
    e = tcp + H_HANDLE * a0
    tip = e + L_NECK * u
    body = spec.body('gripper').add_body(name='tool', pos=[0, 0, 0])
    body.explicitinertial = True
    body.mass = TOOL_MASS
    body.ipos = list((tcp + e + tip) / 3)
    body.inertia = [2e-5, 2e-5, 2e-6]
    kw = dict(contype=contype, conaffinity=contype, rgba=[0.75, 0.75, 0.78, 1], group=1)
    body.add_geom(name='tool_handle', type=mujoco.mjtGeom.mjGEOM_CAPSULE, size=[0.006, 0, 0],
                  fromto=list(tcp - 0.02 * a0) + list(e), **kw)
    body.add_geom(name='tool_neck', type=mujoco.mjtGeom.mjGEOM_CAPSULE, size=[0.004, 0, 0],
                  fromto=list(e) + list(tip - 0.015 * u), **kw)
    body.add_geom(name='tool_point', type=mujoco.mjtGeom.mjGEOM_CAPSULE, size=[0.0015, 0, 0],
                  fromto=list(tip - 0.015 * u) + list(tip - 0.005 * u), **kw)
    body.add_site(name='tooltip', pos=list(tip), size=[0.001] * 3)
    return u, tip


def add_geoms(spec, geoms, contype, prefix='wp'):
    for k, g in enumerate(geoms):
        kw = dict(contype=contype, conaffinity=contype, rgba=[0.55, 0.55, 0.6, 1], group=1)
        if g[0] == 'box':
            q = [np.cos(g[3] / 2), 0, 0, np.sin(g[3] / 2)]
            spec.worldbody.add_geom(name=f'{prefix}{k}', type=mujoco.mjtGeom.mjGEOM_BOX, pos=list(g[1]),
                                    size=list(g[2]), quat=q, margin=0.004 if contype else 0, **kw)
        else:
            spec.worldbody.add_geom(name=f'{prefix}{k}', type=mujoco.mjtGeom.mjGEOM_CYLINDER, pos=list(g[1]),
                                    size=[g[2], g[3], 0], margin=0.004 if contype else 0, **kw)


class ToolKin:
    def __init__(self, beta_deg, geoms):
        spec = arm_spec()
        self.u_g, self.tip_g = add_tool(spec, beta_deg, 1)
        add_geoms(spec, geoms, 1)
        self.m = spec.compile()
        self.d = mujoco.MjData(self.m)
        m = self.m
        self.gid = m.body('gripper').id
        arm_bodies = {m.body(n).id for n in ('upper_arm', 'lower_arm', 'wrist', 'gripper',
                                              'moving_jaw_so101_v1', 'tool')}
        for g in range(m.ngeom):       # the gripper's collision hulls are off in the kit (grasping); on for clearance
            if m.geom_bodyid[g] in arm_bodies and m.geom_group[g] == 3:
                m.geom_contype[g] = m.geom_conaffinity[g] = 1
        m.geom_margin[m.geom('table').id] = 0.004
        self.wp = {g for g in range(m.ngeom) if m.geom(g).name.startswith('wp') or m.geom(g).name == 'table'}
        self.robot = {g for g in range(m.ngeom) if m.geom_bodyid[g] in arm_bodies and m.geom_contype[g]}
        self.lo, self.hi = m.jnt_range[:5, 0] + 0.01, m.jnt_range[:5, 1] - 0.01
        self.jaw = Kin().q_for_gap(JAW_GAP)

    def _set(self, q):
        self.d.qpos[:5] = q
        self.d.qpos[5] = self.jaw
        mujoco.mj_kinematics(self.m, self.d)

    def fk(self, q):
        self._set(q)
        R, p = self.d.xmat[self.gid].reshape(3, 3), self.d.xpos[self.gid]
        return p + R @ self.tip_g, R @ self.u_g

    def clearance(self, q):
        self._set(q)
        mujoco.mj_collision(self.m, self.d)
        dmin = 1.0
        for i in range(self.d.ncon):
            c = self.d.contact[i]
            if (c.geom1 in self.wp and c.geom2 in self.robot) or (c.geom2 in self.wp and c.geom1 in self.robot):
                dmin = min(dmin, float(c.dist))
        return dmin

    def ik(self, p, ax, q0, tol_deg=0.0):
        chord = 2 * np.sin(tol_deg * D2R / 2)

        def res(q):
            tp, u = self.fk(q)
            r = (tp - p) / 0.001
            if tol_deg == 0:
                return np.r_[r, (u - ax) / 0.01745]
            # outside the cone: a full penalty; inside: a weak pull towards the exact axis, so the slack is used
            # only where the exact axis cannot be reached (otherwise the solver drifts along the cone's edge)
            return np.r_[r, max(0.0, np.linalg.norm(u - ax) - chord) / 0.01745, 0.1 * (u - ax) / 0.01745]

        q0 = np.clip(q0, self.lo, self.hi)
        s = least_squares(res, q0, bounds=(self.lo, self.hi), xtol=1e-10, ftol=1e-10, max_nfev=200)
        tp, u = self.fk(s.x)
        ang = np.degrees(np.arccos(np.clip(u @ ax, -1, 1)))
        return s.x, float(np.linalg.norm(tp - p)), float(ang)

    def ok(self, perr, ang, tol_deg):
        return perr < 0.0002 and ang <= tol_deg + 0.5


SEEDS = None


def seeds(tk, n=14):
    global SEEDS
    if SEEDS is None:
        S = [RNG.uniform(tk.lo, tk.hi) for _ in range(n)]
        for roll in (-2.5, -1.2, 0.0, 1.2, 2.5):
            for flex in (0.4, 1.2):
                S.append(np.array([0.0, -0.3, 0.9, flex, roll]))
        SEEDS = S
    return SEEDS


def branches(tk, p, ax, tol_deg, hint=None):
    """All distinct IK solutions (tip at p, axis ax) that are within limits and clear of the parts."""
    sols = []
    pan = -np.arctan2(p[1], p[0])
    starts = []
    for q0 in seeds(tk):
        q0 = q0.copy()
        q0[0] = pan
        starts.append(q0)
    for q0 in (hint or []):
        starts.insert(0, q0)
    for q0 in starts:
        q, pe, an = tk.ik(p, ax, q0, tol_deg)
        if not tk.ok(pe, an, tol_deg):
            continue
        if all(np.abs(q - s_).max() > 0.1 for s_ in sols):
            sols.append(q)
    return sols


def follow(tk, samples, q_start, tol_deg):
    """Track a seam from one IK branch: warm-started IK at each 2 mm sample. Stops at the first sample that is out of
    reach, past a limit, too close to a part, or needs a joint jump over 5 deg."""
    Q, q = [], q_start
    for k, smp in enumerate(samples):
        q1, pe, an = tk.ik(smp['tip'], smp['axis'], q, tol_deg)
        if not tk.ok(pe, an, tol_deg):
            return Q, 'reach or angle'
        if k and np.abs(q1 - q).max() > 5 * D2R:
            return Q, 'joint jump (branch flip)'
        if tk.clearance(q1) < CLEAR:
            return Q, 'collision'
        Q.append(q1)
        q = q1
    return Q, None


def move_time(q0, q1):
    return max(0.3, 1.875 * float(np.abs(np.asarray(q1) - np.asarray(q0)).max()) / OMEGA)


def line_ik(tk, p0, p1, ax, q, n=6, tol_deg=0.0):
    Q = []
    for i in range(1, n + 1):
        q, pe, an = tk.ik(p0 + (p1 - p0) * i / n, ax, q, tol_deg)
        if not tk.ok(pe, an, tol_deg):
            return None
        Q.append(q)
    return Q


Q_SAFE = np.array([0.0, -0.9, 0.5, 1.0, 0.0])


def air(tk, qa, qb):
    """Time to go from retracted pose qa to retracted pose qb: direct if the joint-space path is clear, else via a
    safe pose above the parts."""
    if all(tk.clearance(qa + (qb - qa) * s) >= CLEAR for s in np.linspace(0, 1, 16)):
        return move_time(qa, qb), False
    return move_time(qa, Q_SAFE) + move_time(Q_SAFE, qb), True


# ------------------------------------------------------------------------------------------------ part 2
def weld_feasibility(beta, tol_deg):
    seams, geoms = weld_parts()
    tk = ToolKin(beta, geoms)
    out, items = [], []
    for s in seams:
        if s['kind'] == 'line':
            best = None
            for dr in (1, -1):
                smp = seam_samples(s, dr)
                for q0 in branches(tk, smp[0]['tip'], smp[0]['axis'], tol_deg):
                    Q, why = follow(tk, smp, q0, tol_deg)
                    cov = len(Q) / len(smp)
                    if best is None or cov > best['coverage']:
                        best = dict(coverage=cov, why=why)
                    if why is None:
                        items.append(dict(seam=s['name'], dir=dr, Q=Q, smp=smp))
            out.append(dict(seam=s['name'], coverage=0.0 if best is None else best['coverage'],
                            stop=('no IK solution at the start' if best is None else best['why'])))
        else:
            arcs = []          # (start deg, direction, arc deg reached, Q, samples)
            starts_ok = set()
            for th0 in range(0, 360, 30):
                for dr in (1, -1):
                    smp = seam_samples(s, dr, np.radians(th0), 360)
                    for q0 in branches(tk, smp[0]['tip'], smp[0]['axis'], tol_deg):
                        if tk.clearance(q0) >= CLEAR:
                            starts_ok.add(th0)
                        Q, why = follow(tk, smp, q0, tol_deg)
                        if len(Q) > 1:
                            arcs.append((th0, dr, 360.0 * (len(Q) - 1) / (len(smp) - 1), Q, smp[:len(Q)]))
            best = max([x[2] for x in arcs], default=0.0)
            cover = circle_cover(arcs)
            out.append(dict(seam=s['name'], coverage=best / 360.0, longest_arc_deg=round(best, 1),
                            segments_to_close=None if cover is None else len(cover),
                            torch_poses_ok_at_deg=sorted(starts_ok)))
            if cover:
                for k, (th0, dr, arc, Q, smp) in enumerate(cover):
                    items.append(dict(seam=f'{s["name"]} part {k + 1}', dir=dr, Q=Q, smp=smp, arc=(th0, dr, arc)))
    return out, items, tk, seams


def circle_cover(arcs):
    """Fewest arcs (start, direction, length) that cover the whole circle (greedy, from each start)."""
    iv = []
    for th0, dr, arc, Q, smp in arcs:
        lo = th0 if dr > 0 else th0 - arc
        iv.append((lo % 360, arc, (th0, dr, arc, Q, smp)))
    if not iv:
        return None
    best = None
    for lo0, arc0, x0 in iv:
        if arc0 >= 359.9:
            return [x0]
        chosen, end = [x0], lo0 + arc0
        while end < lo0 + 360 - 0.5:
            cand = [(((lo - lo0) % 360) + lo0, arc, x) for lo, arc, x in iv]
            cand = [c for c in cand if c[0] <= end + 0.5 and c[0] + c[1] > end + 0.5]
            if not cand:
                chosen = None
                break
            nx = max(cand, key=lambda c: c[0] + c[1])
            chosen.append(nx[2])
            end = nx[0] + nx[1]
            if len(chosen) > 12:
                chosen = None
                break
        if chosen and (best is None or len(chosen) < len(best)):
            best = chosen
    return best


def solder_feasibility(beta, tol_deg):
    pads, geoms = solder_parts()
    tk = ToolKin(beta, geoms)
    out, opts = [], {}
    for name, P in pads:
        o, prev = [], []
        for k in range(24):
            phi = k * 15 * D2R
            ax = solder_axis(phi)
            sols = branches(tk, P, ax, tol_deg, hint=prev)
            prev = sols[:3]
            for q in sols:
                if tk.clearance(q) < CLEAR:
                    continue
                Qa = line_ik(tk, P, P - 0.010 * ax, ax, q, 4, tol_deg)       # the retract line, pad to 10 mm out
                if Qa is None or any(tk.clearance(x) < CLEAR for x in Qa):
                    continue
                o.append(dict(phi_deg=k * 15, q=q, q_out=Qa[-1], Q_line=Qa, ax=ax))
        if len(o) > 8:                                    # keep 8, spread over the azimuths
            o = [o[int(i)] for i in np.linspace(0, len(o) - 1, 8)]
        opts[name] = o
        out.append(dict(pad=name, n_azimuths=len({x['phi_deg'] for x in o}), azimuths=sorted({x['phi_deg'] for x in o})))
    return out, opts, tk, pads


# ------------------------------------------------------------------------------------------------ part 3
def weld_best_path(tk, items, seams):
    """Items: each a seam (or part of the round seam) in one direction on one IK branch. Pick one item per seam piece,
    and the order, to minimise the time between welds (retract 15 mm, move, approach 15 mm)."""
    if not items:
        return None, []
    keys = sorted({it['seam'] for it in items}, key=lambda s: s)
    for it in items:
        ax0, ax1 = it['smp'][0]['axis'], it['smp'][-1]['axis']
        # approach and retract along the torch axis: 15 mm, or 10 mm where 15 is out of reach (v2, 21 Dec: near the
        # base the wrist is close to its flex limit, and v1 dropped such seams from the path)
        Qi = Qo = None
        for L in (0.015, 0.010):
            Qi = Qi or line_ik(tk, it['smp'][0]['tip'], it['smp'][0]['tip'] - L * ax0, ax0, it['Q'][0], 4)
            Qo = Qo or line_ik(tk, it['smp'][-1]['tip'], it['smp'][-1]['tip'] - L * ax1, ax1, it['Q'][-1], 4)
        it['q_in'] = None if Qi is None else Qi[-1]
        it['q_out'] = None if Qo is None else Qo[-1]
    items = [it for it in items if it['q_in'] is not None and it['q_out'] is not None]
    keys = [k for k in keys if any(it['seam'] == k for it in items)]
    n = len(keys)
    by = {k: [i for i, it in enumerate(items) if it['seam'] == k] for k in keys}
    cache = {}

    def cost(i, j):
        if (i, j) not in cache:
            cache[(i, j)] = air(tk, items[i]['q_out'], items[j]['q_in'])[0] + 2 * 0.6
        return cache[(i, j)]

    q_home = Q_SAFE
    start = {i: move_time(q_home, items[i]['q_in']) for i in range(len(items))}
    # exact DP over (set of seams done, last item)
    INF = 1e9
    dp = {}
    for k_i, k in enumerate(keys):
        for i in by[k]:
            dp[(1 << k_i, i)] = (start[i], None)
    for mask in range(1, 1 << n):
        for k_i, k in enumerate(keys):
            if not mask & (1 << k_i):
                continue
            for i in by[k]:
                if (mask, i) not in dp:
                    continue
                c0 = dp[(mask, i)][0]
                for k_j, k2 in enumerate(keys):
                    if mask & (1 << k_j):
                        continue
                    for j in by[k2]:
                        nm = mask | (1 << k_j)
                        c = c0 + cost(i, j)
                        if c < dp.get((nm, j), (INF,))[0]:
                            dp[(nm, j)] = (c, (mask, i))
    full = (1 << n) - 1
    end = min((dp[(full, i)][0], i) for i in range(len(items)) if (full, i) in dp)
    seq, st = [], (full, end[1])
    while st is not None:
        seq.append(st[1])
        st = dp[st][1]
    seq = seq[::-1]
    # the plain program: seams in drawing order, each as drawn (direction +1 where possible), the branch nearest home
    naive = []
    for k in keys:
        c = [i for i in by[k] if items[i]['dir'] == 1] or by[k]
        naive.append(min(c, key=lambda i: np.abs(items[i]['q_in'] - q_home).max()))

    def total(sq):
        t = start[sq[0]] + sum(cost(sq[x], sq[x + 1]) for x in range(len(sq) - 1))
        travel = sum(float(np.abs(items[sq[x + 1]]['q_in'] - items[sq[x]]['q_out']).sum()) for x in range(len(sq) - 1))
        via = sum(air(tk, items[sq[x]]['q_out'], items[sq[x + 1]]['q_in'])[1] for x in range(len(sq) - 1))
        return dict(between_welds_s=round(t, 2), joint_travel_deg=round(np.degrees(travel), 1), via_safe_pose=int(via))

    weld_s = sum(len(items[i]['Q']) - 1 for i in seq) * STEP / TRAVEL
    return dict(order_best=[f'{items[i]["seam"]} ({"as drawn" if items[i]["dir"] == 1 else "reversed"})' for i in seq],
                order_plain=[f'{items[i]["seam"]} ({"as drawn" if items[i]["dir"] == 1 else "reversed"})' for i in naive],
                best=total(seq), plain=total(naive), welding_s=round(weld_s, 1)), [items[i] for i in seq]


def solder_best_path(tk, opts, pads):
    names = [n for n, _ in pads if opts[n]]
    if len(names) < 2:
        return None, []
    q_home = Q_SAFE
    cache = {}

    def c(o1, o2):
        k = (id(o1), id(o2))
        if k not in cache:
            cache[k] = move_time(o1['q_out'], o2['q_out']) + 2 * 0.5
        return cache[k]

    def dp_opts(order):
        """Best option per pad for a fixed order (shortest path through layers)."""
        lay = [opts[n] for n in order]
        best = [(move_time(q_home, o['q_out']), None) for o in lay[0]]
        back = []
        for L in range(1, len(lay)):
            nb = []
            for o in lay[L]:
                v = min((best[i][0] + c(lay[L - 1][i], o), i) for i in range(len(lay[L - 1])))
                nb.append(v)
            back.append(nb)
            best = nb
        i = min(range(len(best)), key=lambda k: best[k][0])
        tot = best[i][0]
        ch = [i]
        for L in range(len(back) - 1, -1, -1):
            i = back[L][i][1]
            ch.append(i)
        ch = ch[::-1]
        return tot, [lay[L][ch[L]] for L in range(len(lay))]

    def cmin(n1, n2):
        return min(c(o1, o2) for o1 in opts[n1][:8] for o2 in opts[n2][:8])

    # order: nearest neighbour from the first pad, then 2-opt on the best-pair costs, then the option DP
    order = [names[0]]
    rest = names[1:]
    while rest:
        nx = min(rest, key=lambda n: cmin(order[-1], n))
        order.append(nx)
        rest.remove(nx)
    improved = True
    while improved:
        improved = False
        for i in range(1, len(order) - 1):
            for j in range(i + 1, len(order)):
                new = order[:i] + order[i:j + 1][::-1] + order[j + 1:]
                if dp_opts(new)[0] < dp_opts(order)[0] - 1e-6:
                    order, improved = new, True
    tb, chosen = dp_opts(order)

    # the plain program: drawing order, the iron pointing away from the robot where possible, the branch nearest home
    def plain_opt(n, P):
        phi = np.degrees(np.arctan2(P[1], P[0])) % 360
        return min(opts[n], key=lambda o: (min(abs(o['phi_deg'] - phi), 360 - abs(o['phi_deg'] - phi)),
                                           np.abs(o['q'] - q_home).max()))

    plain = [plain_opt(n, P) for n, P in pads if opts[n]]
    def checked(seq):
        return move_time(q_home, seq[0]['q_out']) + sum(air(tk, seq[i]['q_out'], seq[i + 1]['q_out'])[0] + 1.0
                                                        for i in range(len(seq) - 1))
    tp = checked(plain)
    tb = checked(chosen)
    dwell = DWELL_S * len(names)

    def travel(seq):
        return round(float(np.degrees(sum(np.abs(seq[i + 1]['q_out'] - seq[i]['q_out']).sum()
                                          for i in range(len(seq) - 1)))), 1)

    return dict(order_best=order, azimuths_best=[o['phi_deg'] for o in chosen],
                best=dict(between_pads_s=round(tb, 2), joint_travel_deg=travel(chosen)),
                plain=dict(between_pads_s=round(tp, 2), joint_travel_deg=travel(plain)),
                dwell_s=dwell), list(zip(order, chosen))


# ------------------------------------------------------------------------------------------------ part 4
def min_jerk(q0, q1, T, dt=0.01):
    n = max(1, int(round(T / dt)))
    s = np.arange(1, n + 1) / n
    r = 10 * s ** 3 - 15 * s ** 4 + 6 * s ** 5
    return [q0 + (q1 - q0) * x for x in r]


def weld_trajectory(tk, seq):
    """100 Hz joint samples with a label per sample: ('air' | 'approach' | 'weld' | 'retract', seam index)."""
    q = Q_SAFE.copy()
    Q, lab, ref = [], [], []
    dt = 0.01

    def put(qs, l, r=None):
        for x in qs:
            Q.append(x)
            lab.append(l)
            ref.append(r)

    for k, it in enumerate(seq):
        tq = air(tk, q, it['q_in'])
        if tq[1]:
            put(min_jerk(q, Q_SAFE, move_time(q, Q_SAFE)), ('air', k))
            put(min_jerk(Q_SAFE, it['q_in'], move_time(Q_SAFE, it['q_in'])), ('air', k))
        else:
            put(min_jerk(q, it['q_in'], move_time(q, it['q_in'])), ('air', k))
        put(min_jerk(it['q_in'], it['Q'][0], 0.6), ('approach', k))
        put([it['Q'][0]] * 30, ('settle', k))          # 0.3 s still before the arc starts
        per = STEP / TRAVEL
        for i in range(len(it['Q']) - 1):
            n = int(round(per / dt))
            for j in range(1, n + 1):
                s = j / n
                put([it['Q'][i] + (it['Q'][i + 1] - it['Q'][i]) * s], ('weld', k), (i + s))
        put(min_jerk(it['Q'][-1], it['q_out'], 0.6), ('retract', k))
        q = it['q_out']
    return np.array(Q), lab, ref


def solder_trajectory(tk, seq):
    q = Q_SAFE.copy()
    Q, lab = [], []
    for k, (name, o) in enumerate(seq):
        tq = air(tk, q, o['q_out'])
        mv = [min_jerk(q, Q_SAFE, move_time(q, Q_SAFE)), min_jerk(Q_SAFE, o['q_out'], move_time(Q_SAFE, o['q_out']))] \
            if tq[1] else [min_jerk(q, o['q_out'], move_time(q, o['q_out']))]
        for part in mv:
            Q += part
            lab += [('air', k)] * len(part)
        line = o['Q_line'][::-1][1:] + [o['q']]                 # 10 mm out -> pad, along the iron's axis
        part = []
        prev = o['q_out']
        for x in line:
            part += min_jerk(prev, x, 0.5 / len(line))
            prev = x
        Q += part
        lab += [('approach', k)] * len(part)
        Q += [o['q']] * int(DWELL_S / 0.01)
        lab += [('dwell', k)] * int(DWELL_S / 0.01)
        part = []
        prev = o['q']
        for x in o['Q_line']:
            part += min_jerk(prev, x, 0.5 / len(o['Q_line']))
            prev = x
        Q += part
        lab += [('retract', k)] * len(part)
        q = o['q_out']
    return np.array(Q), lab


def run_on_rig(beta, geoms, Q, servo, bus, mode='executor', seed=7):
    """Run Q (100 Hz plan, full speed) on the simulated rig with its true joint map (perfect calibration).
    mode 'executor': the kit's Executor (30 Hz, reads the encoders every tick, adds back the gravity sag with its
    integral term on slow joints, slows the plan if ticks come too slowly). mode 'stream': the plan sent at 30 Hz with
    no correction. Returns the arm's true joints at 100 Hz, the plan index at each of those samples, and any abort."""

    def scene(spec, rng, clear):
        add_tool(spec, beta, 0)
        add_geoms(spec, geoms, 0)
        ob = spec.worldbody.add_body(name='object', pos=[-0.15, 0.25, 0.016])
        ob.explicitinertial = True
        ob.mass, ob.inertia = 0.02, [3e-6, 3e-6, 3e-6]
        ob.add_freejoint()
        ob.add_geom(type=mujoco.mjtGeom.mjGEOM_BOX, size=[0.015] * 3, rgba=[0.8, 0.2, 0.2, 1], mass=0.02)
        return dict(obj_xy=(-0.15, 0.25), dims=dict(height=0.03, width=0.03, length=0.03), shape='box',
                    colour='red', mu_grip=0.8, sticker_ok=lambda p: True)

    jaw = Kin().q_for_gap(JAW_GAP)
    rig = SimRig(seed, scene=scene, servo=servo, bus=bus, rest=np.r_[Q[0], jaw])
    rec = []
    t0 = rig.clock.now()
    rig.on_step.append(lambda r: rec.append((r.d.time - t0, r.d.qpos[:5].copy()))
                       if int(round(r.d.time / r.m.opt.timestep)) % 5 == 0 else None)
    aborted = None
    if mode == 'executor':
        ex = Executor(rig.arm, rig.truth, rig.clock, rig.kin, hz=30.0, speed=1.0)
        try:
            ex.run(np.c_[Q, np.full(len(Q), jaw)], 'plan')
        except Abort as e:
            aborted = str(e)
        # plan index of each log entry: the sample matching its target (ties, while the plan holds still, go to
        # where the clock says the plan is)
        tl, il, i_prev, t_prev = [], [], 0, 0.0
        for e in ex.log:
            qd = np.array(e['q_des'])[:5]
            pred = i_prev + (e['t'] - t_prev) / 0.01
            lo, hi = int(i_prev), min(len(Q) - 1, int(pred) + 3)
            dd = np.abs(Q[lo:hi + 1] - qd).max(1)
            cand = np.flatnonzero(dd <= dd.min() + 2e-4) + lo
            i_now = float(cand[np.argmin(np.abs(cand - pred))])
            tl.append(e['t'])
            il.append(i_now)
            i_prev, t_prev = i_now, e['t']
    else:
        T = len(Q) * 0.01
        t = 0.0
        tl, il = [], []
        while t < T:
            i = min(int(t / 0.01), len(Q) - 1)
            rig.arm.send(rig.truth.to_action(np.r_[Q[i], jaw]))
            tl.append(rig.clock.now() - t0)
            il.append(float(i))
            t = max(t + 1 / 30, rig.clock.now() - t0)
            rig.clock.sleep_until(t0 + t)
    rig.clock.sleep_until(rig.clock.now() + 0.5)
    ts = np.array([x[0] for x in rec])
    qs = np.array([x[1] for x in rec])
    ip = np.interp(ts, tl, il)
    return ts, qs, ip, aborted


def weld_errors(tk, Q, lab, ref, seq, qs, ip):
    """Per weld: cross-track error (tip to the planned tip path), CTWD error, axis error, and travel speed.
    qs: the arm's joints at 100 Hz; ip: the plan index at each of those samples."""
    out = []
    ii = np.clip(np.round(ip).astype(int), 0, len(Q) - 1)
    for k, it in enumerate(seq):
        idx = [j for j in range(len(qs)) if lab[ii[j]] == ('weld', k)]
        path = np.array([s['tip'] for s in it['smp'][:len(it['Q'])]])
        axes = np.array([s['axis'] for s in it['smp'][:len(it['Q'])]])
        ct, ctw, ang, along = [], [], [], []
        for j in idx:
            tip, u = tk.fk(qs[j])
            dd = np.linalg.norm(path - tip, axis=1)
            m = int(dd.argmin())
            seg = path[min(m + 1, len(path) - 1)] - path[max(m - 1, 0)]
            tdir = seg / (np.linalg.norm(seg) + 1e-12)
            v = tip - path[m]
            ax = axes[m]
            along.append(m * STEP + v @ tdir)
            v_perp = v - (v @ tdir) * tdir
            ctw.append(abs(v_perp @ ax))
            ct.append(float(np.linalg.norm(v_perp - (v_perp @ ax) * ax)))
            ang.append(np.degrees(np.arccos(np.clip(u @ ax, -1, 1))))
        along = np.array(along)
        win = 20                               # speed over 0.2 s windows
        sp = (along[win:] - along[:-win]) / (win * 0.01)
        out.append(dict(seam=it['seam'], cross_track_mm=dict(median=round(1000 * float(np.median(ct)), 2),
                                                               max=round(1000 * float(np.max(ct)), 2)),
                        ctwd_error_mm=dict(median=round(1000 * float(np.median(ctw)), 2),
                                           max=round(1000 * float(np.max(ctw)), 2)),
                        axis_error_deg=dict(median=round(float(np.median(ang)), 2), max=round(float(np.max(ang)), 2)),
                        speed_mm_s=dict(mean=round(1000 * float(sp.mean()), 2),
                                        cv_pct=round(100 * float(sp.std() / max(sp.mean(), 1e-9)), 1))))
    return out


def solder_errors(tk, Q, lab, seq, qs, ip):
    out = []
    ii = np.clip(np.round(ip).astype(int), 0, len(Q) - 1)
    for k, (name, o) in enumerate(seq):
        idx = [j for j in range(len(qs)) if lab[ii[j]] == ('dwell', k)][50:]      # after 0.5 s
        P = tk.fk(o['q'])[0]
        e, an = [], []
        for j in idx:
            tip, u = tk.fk(qs[j])
            e.append(np.linalg.norm(tip - P))
            an.append(np.degrees(np.arccos(np.clip(u @ o['ax'], -1, 1))))
        out.append(dict(pad=name, tip_error_mm=round(1000 * float(np.mean(e)), 2),
                        tilt_error_deg=round(float(np.mean(an)), 2)))
    return out


# ------------------------------------------------------------------------------------------------ part 5
def calibration(tk, Qs, sigmas=(0.5, 1.0, 2.0), n=300):
    rng = np.random.default_rng(1)
    base = [tk.fk(q) for q in Qs]
    out = {}
    for sg in sigmas:
        worst, angs = [], []
        for _ in range(n):
            dq = rng.normal(0, sg * D2R, 5)
            e = [np.linalg.norm(tk.fk(q + dq)[0] - b[0]) for q, b in zip(Qs[::5], base[::5])]
            worst.append(max(e))
            u0 = base[0][1]
            angs.append(np.degrees(np.arccos(np.clip(tk.fk(Qs[0] + dq)[1] @ u0, -1, 1))))
        out[f'{sg}'] = dict(tip_error_mm_median=round(1000 * float(np.median(worst)), 2),
                            tip_error_mm_p95=round(1000 * float(np.percentile(worst, 95)), 2),
                            axis_error_deg_median=round(float(np.median(angs)), 2))
    return out


# ------------------------------------------------------------------------------------------------ part 6
def turntable(beta, step=30):
    """The part on a turntable turning about a vertical axis through its centre (0.21, 0): for each straight seam,
    the turntable angles at which the whole seam can be welded (exact angles, clear of the parts). The round seam is
    the classic case for a rotator: the torch stays still and the pipe turns, so any reachable torch pose on it will
    do (torch_poses_ok_at_deg in part 2)."""
    seams, geoms = weld_parts()
    c0 = np.array([0.21, 0.0])
    out = []
    for si, s in enumerate(seams):
        if s['kind'] != 'line':
            continue
        ok = []
        for psi in range(0, 360, step):
            ps = np.radians(psi)
            Rz = np.array([[np.cos(ps), -np.sin(ps)], [np.sin(ps), np.cos(ps)]])
            rot = lambda v: np.r_[c0 + Rz @ (np.asarray(v[:2]) - c0), v[2]]
            g2 = []
            for g in geoms:
                if g[0] == 'box':
                    g2.append(('box', tuple(rot(np.array(g[1]))), g[2], g[3] + ps))
                else:
                    g2.append(('cyl', tuple(rot(np.array(g[1]))), g[2], g[3]))
            s2 = dict(s, p0=rot(s['p0']), p1=rot(s['p1']), n_v=np.r_[Rz @ s['n_v'][:2], 0.0])
            tk = ToolKin(beta, g2)
            good = False
            for dr in (1, -1):
                smp = seam_samples(s2, dr)
                for q0 in branches(tk, smp[0]['tip'], smp[0]['axis'], 0.0):
                    if tk.clearance(q0) < CLEAR:
                        continue
                    Q, why = follow(tk, smp, q0, 0.0)
                    if why is None:
                        good = True
                        break
                if good:
                    break
            if good:
                ok.append(psi)
        out.append(dict(seam=s['name'], turntable_deg_ok=ok))
    return out


# ------------------------------------------------------------------------------------------------ run
if __name__ == '__main__':
    os.makedirs(a.out, exist_ok=True)
    R = dict(tolerances=dict(weld=dict(cross_track_mm=1.0, ctwd_mm=2.0, angle_deg=10.0, speed_pct=10.0),
                             solder=dict(tip_mm=0.5, tilt_deg=15.0)),
             setup=dict(tool=f'handle {H_HANDLE * 1000:.0f} mm beyond the jaws, neck {L_NECK * 1000:.0f} mm, '
                             f'{TOOL_MASS * 1000:.0f} g', ctwd_mm=CTWD * 1000, travel_mm_s=TRAVEL * 1000,
                        work_deg=WORK_DEG, push_deg=PUSH_DEG, solder_tilt_deg=SOLDER_TILT_DEG, dwell_s=DWELL_S,
                        clearance_mm=CLEAR * 1000, omega_rad_s=OMEGA))
    mounts = [float(x) for x in a.mounts.split(',')]
    R['feasibility'] = {}
    keep = {}
    for beta in mounts:
        for tol in (0.0, 10.0):
            t1 = time.time()
            wf, items, tkw, seams = weld_feasibility(beta, tol)
            sf, opts, tks, pads = solder_feasibility(beta, tol)
            R['feasibility'][f'{beta:g}/{tol:g}'] = dict(weld=wf, solder=sf,
                                                         solder_pads_ok=sum(1 for x in sf if x['n_azimuths']),
                                                         seconds=round(time.time() - t1, 1))
            keep[(beta, tol)] = (items, tkw, seams, opts, tks, pads)
            print(f'mount {beta:g} deg, tol {tol:g}: welds', [(w['seam'][:2], round(w['coverage'], 2),
                                                               w.get('segments_to_close')) for w in wf],
                  'pads ok', R['feasibility'][f'{beta:g}/{tol:g}']['solder_pads_ok'], '/', len(sf),
                  f'({time.time() - t1:.0f} s)', flush=True)
    json.dump(R, open(os.path.join(a.out, 'seam_results.json'), 'w'), indent=1, default=float)

    def score(beta):
        f = R['feasibility'][f'{beta:g}/0']
        return sum(w['coverage'] for w in f['weld']) + f['solder_pads_ok'] / 20
    best = a.best_mount if a.best_mount is not None else max(mounts, key=score)
    R['best_mount_deg'] = best
    items, tkw, seams, opts, tks, pads = keep[(best, 0.0)]
    wp, wseq = weld_best_path(tkw, items, seams)
    sp_, sseq = solder_best_path(tks, opts, pads)
    R['best_path'] = dict(weld=wp, solder=sp_)
    print('best path weld', wp, '\nsolder', sp_ and {k: v for k, v in sp_.items() if k != 'order_best'}, flush=True)
    json.dump(R, open(os.path.join(a.out, 'seam_results.json'), 'w'), indent=1, default=float)

    # part 4: execution
    _, wgeoms = weld_parts()
    _, sgeoms = solder_parts()
    Qw, lw, rw = weld_trajectory(tkw, wseq) if wseq else (None, None, None)
    Qs, ls = solder_trajectory(tks, sseq) if sseq else (None, None)
    R['execution'] = {}
    for tag, servo, bus, mode in (('kit executor, fitted servos, 30 Hz bus', 'fitted', 'raw_sync', 'executor'),
                                  ('kit executor, fitted servos, 6 Hz bus (the real raw backend until 13 Dec)',
                                   'fitted', 'raw_serial', 'executor'),
                                  ('kit executor, ideal servos, 30 Hz bus', None, 'raw_sync', 'executor'),
                                  ('plain 30 Hz stream, no sag correction, fitted servos', 'fitted', 'raw_sync',
                                   'stream')):
        t1 = time.time()
        we = se = []
        ab = []
        if wseq:
            ts, qs, ip, abw = run_on_rig(best, wgeoms, Qw, servo, bus, mode)
            we = weld_errors(tkw, Qw, lw, rw, wseq, qs, ip)
            ab.append(abw)
        if sseq:
            ts2, qs2, ip2, abs_ = run_on_rig(best, sgeoms, Qs, servo, bus, mode)
            se = solder_errors(tks, Qs, ls, sseq, qs2, ip2)
            ab.append(abs_)
        R['execution'][tag] = dict(weld=we, solder=se, aborted=[x for x in ab if x], plan_s=dict(weld=None if Qw is None else round(len(Qw) * 0.01, 1),
                                                                    solder=None if Qs is None else round(len(Qs) * 0.01, 1)),
                                   wall_s=round(time.time() - t1, 1))
        print(tag, 'weld', [(w['seam'][:2], w['cross_track_mm']['max'], w['axis_error_deg']['max'],
                             w['speed_mm_s']['cv_pct']) for w in we],
              'solder tip mm', [s['tip_error_mm'] for s in se], f'({time.time() - t1:.0f} s)', flush=True)
        json.dump(R, open(os.path.join(a.out, 'seam_results.json'), 'w'), indent=1, default=float)
    # the planned commands themselves (interpolated between 2 mm samples) against the seam
    R['plan_interpolation'] = weld_errors(tkw, Qw, lw, rw, wseq, Qw, np.arange(len(Qw), dtype=float)) if wseq else []
    # part 5
    allq = [q for it in wseq for q in it['Q']]
    R['calibration'] = dict(weld=calibration(tkw, allq) if allq else None,
                            solder=calibration(tks, [o['q'] for _, o in sseq]) if sseq else None)
    print('calibration', R['calibration'], flush=True)
    json.dump(R, open(os.path.join(a.out, 'seam_results.json'), 'w'), indent=1, default=float)
    R['turntable'] = turntable(best)
    R['wall_s'] = round(time.time() - T0, 1)
    json.dump(R, open(os.path.join(a.out, 'seam_results.json'), 'w'), indent=1, default=float)
    print('turntable', R['turntable'], '\nwall', R['wall_s'], 's')
