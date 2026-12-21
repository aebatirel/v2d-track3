"""Predictions for the real pen trace (plan of 21 Dec 2026), from the kit's model and simulated rig. CPU only.

The tool is a printed holder clamped between the jaws, with a sleeve bent 45 deg sideways (towards gripper +y, along
the jaw faces). The pen slides freely in the sleeve and rests on the paper under its own weight plus a clip, so a
height error does not lift it off. The mark it leaves is where the pen's axis meets the paper.

Parts (each writes into --out/pen_predict.json):
  reach   where on the sheet a vertical pen can draw (10 mm grid), and which of the planned lines can be drawn, both
          with the pen vertical (V) and with the pen along the seam test's torch axis (W)
  track   each line drawn on the simulated rig through the kit's Executor (fitted servos, 30 Hz bus, perfect
          calibration): the mark's cross-track error and the speed variation
  mc      calibration: random joint offsets and holder errors, then the corrections the plan compares (rigid fit of
          the sheet, one-point touch-off, two-point, a 9-point quadratic map), with the tracking error added

Usage: python pen_predict.py --v2d-demo <so101-viz>/v2d_demo --out results [--parts reach,track,mc]
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'seam-2026-12-21'))
_argv = sys.argv[:]
sys.argv = [sys.argv[0]] + [x for i, x in enumerate(_argv[1:]) if x in ('--v2d-demo', '--out')
                            or (i > 0 and _argv[i] in ('--v2d-demo', '--out'))]
import seam_test as S  # noqa: E402  (the seam test's kinematics, IK, planner and rig runner)
sys.argv = _argv
import mujoco  # noqa: E402

D2R = np.pi / 180
NECK_DEG = 45.0
X_AXIS = -0.002          # pen axis in the gripper frame: mid-way between the jaw faces at a 12 mm gap (fixed jaw's
                         # inner face x = -0.008, moving jaw's at +0.004)
Z_SLEEVE = -0.1175       # where the sleeve's axis leaves the block: 30 mm beyond the TCP (z = -0.0875), 13 mm past the
                         # fingertips (z = -0.1045)
L_TIP = 0.060            # pen tip 60 mm from there along the sleeve's axis, with the pen pushed up PRELOAD into the
PRELOAD = 0.005          # sleeve: the planned (virtual) tip is PRELOAD below the paper
TOOL_MASS = 0.045        # holder ~15 g + pen ~12 g + clip ~18 g (estimate)
PEN_SPEED = 0.005        # m/s, as the weld travel


def add_pen_tool(spec, beta_deg, contype):
    """The holder and pen on the gripper. Returns (u, virtual tip) in the gripper frame (as seam_test.add_tool)."""
    a0, b = np.array([0, 0, -1.0]), np.array([0, 1.0, 0])
    be = beta_deg * D2R
    u = np.cos(be) * a0 + np.sin(be) * b
    e = np.array([X_AXIS, 0.0, Z_SLEEVE])
    tip = e + (L_TIP + PRELOAD) * u
    body = spec.body('gripper').add_body(name='tool', pos=[0, 0, 0])
    body.explicitinertial = True
    body.mass = TOOL_MASS
    body.ipos = list(e + 0.02 * u)
    body.inertia = [2e-5, 2e-5, 3e-6]
    kw = dict(contype=contype, conaffinity=contype, rgba=[0.2, 0.45, 0.85, 1], group=1)
    body.add_geom(name='tool_block', type=mujoco.mjtGeom.mjGEOM_BOX, size=[0.006, 0.009, 0.029],
                  pos=[X_AXIS, 0, -0.089], **kw)                         # z -0.060 .. -0.118 (jaws and a little past)
    body.add_geom(name='tool_sleeve', type=mujoco.mjtGeom.mjGEOM_CAPSULE, size=[0.007, 0, 0],
                  fromto=list(e) + list(e + 0.035 * u), **kw)
    body.add_geom(name='tool_pen', type=mujoco.mjtGeom.mjGEOM_CAPSULE, size=[0.0045, 0, 0],
                  fromto=list(e + 0.035 * u) + list(e + (L_TIP - 0.012) * u), **kw)
    body.add_geom(name='tool_pen_point', type=mujoco.mjtGeom.mjGEOM_CAPSULE, size=[0.0012, 0, 0],
                  fromto=list(e + (L_TIP - 0.012) * u) + list(e + L_TIP * u), contype=0, conaffinity=0,
                  rgba=[0.1, 0.1, 0.1, 1], group=1)
    body.add_site(name='tooltip', pos=list(tip), size=[0.001] * 3)
    return u, tip


S.add_tool = add_pen_tool          # ToolKin and the rig runner build the tool through this name
Z_PAPER = 0.0001                   # 0.1 mm paper on the table


def mark_of(tip, u):
    """Where the pen's axis meets the paper."""
    s = (Z_PAPER - tip[2]) / u[2]
    return (tip + s * u)[:2]


def tip_for(P, ax):
    """The virtual tip to plan for a mark at P (on the paper) with the pen along ax (pointing into the paper)."""
    return np.r_[P[:2], Z_PAPER] + PRELOAD * np.asarray(ax)


VERT = np.array([0, 0, -1.0])


def axis_w(t, n_v):
    """The seam test's torch axis: 45 deg work angle towards n_v, 10 deg push along t."""
    aw = -S.unit(np.array([0, 0, 1.0]) + np.r_[n_v, 0])
    return S.unit(np.cos(S.PUSH_DEG * D2R) * aw + np.sin(S.PUSH_DEG * D2R) * np.r_[t, 0])


# ------------------------------------------------------------------------------------------------ layout
# Robot frame, metres. Two sheets. Sheet V: the pen vertical (a height error then cannot move the mark), four lines
# placed where a vertical pen reaches (16.5 cm or more from the base). Sheet W: the pen along the seam test's torch
# axis (45 deg work angle, 10 deg push), on the three seams the 45 deg neck welded or nearly (S1, S2, S3 positions;
# S4 is out of reach with exact angles). Each line has a cross 6 mm before its start and 6 mm after its end; sheet V
# also has four corner crosses. Each line is drawn once uncorrected (round 1), and once more, corrected, on a copy
# printed 12 mm to one side (round 2).
SHEETS = dict(
    V=dict(L1=((0.18, 0.10), (0.24, 0.10), (0, -1)),          # radial
           L2=((0.29, 0.03), (0.29, -0.03), (-1, 0)),          # far, across
           L3=((0.185, -0.03), (0.185, 0.03), (1, 0)),         # near, across (as near as a vertical pen reaches)
           L4=((0.20, -0.05), (0.24, -0.09), (-1, -1))),       # diagonal
    W=dict(S1=((0.17, 0.08), (0.23, 0.08), (0, -1)),
           S2=((0.285, 0.03), (0.285, -0.03), (-1, 0)),
           S3=((0.135, -0.03), (0.135, 0.03), (1, 0))))
CORNERS_V = [(0.175, -0.13), (0.305, -0.13), (0.305, 0.13), (0.175, 0.13)]
CROSS_GAP = 0.006
COPY_OFF = 0.012


def sheet_lines(sheet, copy_side=0):
    out = []
    for name, (p0, p1, nv) in SHEETS[sheet].items():
        p0, p1 = np.array(p0, float), np.array(p1, float)
        t = S.unit(p1 - p0)
        n = np.array([-t[1], t[0]])
        out.append(dict(name=name, sheet=sheet, p0=p0 + n * copy_side, p1=p1 + n * copy_side, t=t,
                        n_v=np.array(nv, float) / np.linalg.norm(nv)))
    return out


def line_copies():
    """Round-1 lines of both sheets (as drawn uncorrected)."""
    return sheet_lines('V') + sheet_lines('W')


def crosses_of(line):
    return line['p0'] - CROSS_GAP * line['t'], line['p1'] + CROSS_GAP * line['t']


def samples(line, mode=None):
    mode = mode or line['sheet']
    n = int(round(np.linalg.norm(line['p1'] - line['p0']) / S.STEP))
    ax = VERT if mode == 'V' else axis_w(line['t'], line['n_v'])
    return [dict(P=np.r_[line['p0'] + (line['p1'] - line['p0']) * i / n, Z_PAPER], axis=ax,
                 tip=tip_for(line['p0'] + (line['p1'] - line['p0']) * i / n, ax)) for i in range(n + 1)]


def solve_point(tk, P, ax, hint=None):
    for q in S.branches(tk, tip_for(P, ax), ax, 0.0, hint=hint):
        if tk.clearance(q) >= S.CLEAR:
            return q
    return None


def plan_line(tk, line, mode=None):
    """An IK branch that draws the whole line (warm-started, no flips, clear of the table), or None."""
    smp = samples(line, mode)
    for q0 in S.branches(tk, smp[0]['tip'], smp[0]['axis'], 0.0):
        if tk.clearance(q0) < S.CLEAR:
            continue
        Q, why = S.follow(tk, smp, q0, 0.0)
        if why is None:
            return Q, smp
    return None, smp


def axis_of(line):
    return VERT if line['sheet'] == 'V' else axis_w(line['t'], line['n_v'])


def cross_points(sheet):
    """[(name, point, line or None)] of a sheet's crosses."""
    out = []
    for ln in sheet_lines(sheet):
        c0, c1 = crosses_of(ln)
        out += [(f'{ln["name"]}.start', c0, ln), (f'{ln["name"]}.end', c1, ln)]
    if sheet == 'V':
        out += [(f'corner{i + 1}', np.array(p, float), None) for i, p in enumerate(CORNERS_V)]
    return out


def cross_ok(tk, P, ln, hint=None, half=0.004):
    """A cross is two 8 mm strokes (along the line and across it): all four stroke ends must be reachable."""
    t = ln['t'] if ln is not None else np.array([1.0, 0])
    n = np.array([-t[1], t[0]])
    ax = axis_of(ln) if ln is not None else VERT
    qs = [solve_point(tk, P + k * half * v, ax, hint) for v in (t, n) for k in (-1, 1)]
    return all(q is not None for q in qs), solve_point(tk, P, ax, hint)


# ------------------------------------------------------------------------------------------------ parts
def part_reach(R):
    tk = S.ToolKin(NECK_DEG, [])
    t1 = time.time()
    grid = []
    for x in np.arange(0.10, 0.3201, 0.01):
        for y in np.arange(-0.15, 0.1501, 0.01):
            q = solve_point(tk, np.array([x, y]), VERT)
            grid.append((round(float(x), 3), round(float(y), 3), q is not None))
    R['reach_vertical_grid'] = dict(step_mm=10, points=grid, n_ok=sum(g[2] for g in grid), n=len(grid),
                                    seconds=round(time.time() - t1, 1))
    print('vertical reach', R['reach_vertical_grid']['n_ok'], '/', len(grid), flush=True)


def part_layout(R):
    """Every line, cross and round-2 copy of both sheets: can it be drawn (one IK branch, no flips, clear)?"""
    tk = S.ToolKin(NECK_DEG, [])
    lay = {}
    for sheet in ('V', 'W'):
        for ln in sheet_lines(sheet):
            Q, _ = plan_line(tk, ln)
            ent = dict(line=Q is not None)
            if Q is not None:
                c0, c1 = crosses_of(ln)
                ent['start_cross'] = cross_ok(tk, c0, ln, [Q[0]])[0]
                ent['end_cross'] = cross_ok(tk, c1, ln, [Q[-1]])[0]
            for side in (COPY_OFF, -COPY_OFF):
                cp = sheet_lines(sheet, side)
                cp = [x for x in cp if x['name'] == ln['name']][0]
                if plan_line(tk, cp)[0] is not None:
                    ent['copy_side_mm'] = side * 1000
                    break
            lay[f'{sheet}/{ln["name"]}'] = ent
        if sheet == 'V':
            for i, p in enumerate(CORNERS_V):
                lay[f'V/corner{i + 1}'] = dict(cross=cross_ok(tk, np.array(p, float), None)[0])
    R['layout'] = lay
    print('layout', json.dumps(lay), flush=True)


def gripper_pose(tk, q):
    tk._set(q)
    return tk.d.xmat[tk.gid].reshape(3, 3).copy(), tk.d.xpos[tk.gid].copy()


def mark_q(tk, q, d_tool=np.zeros(3), d_ang=np.zeros(2)):
    """The mark for joints q, with the holder's axis moved by d_tool (gripper frame, m) and tilted by d_ang (rad,
    about gripper x and y)."""
    Rg, pg = gripper_pose(tk, q)
    u = tk.u_g
    if np.any(d_ang):
        ca, sa, cb, sb = np.cos(d_ang[0]), np.sin(d_ang[0]), np.cos(d_ang[1]), np.sin(d_ang[1])
        Rx = np.array([[1, 0, 0], [0, ca, -sa], [0, sa, ca]])
        Ry = np.array([[cb, 0, sb], [0, 1, 0], [-sb, 0, cb]])
        u = Ry @ Rx @ u
    e = np.array([X_AXIS, 0, Z_SLEEVE]) + d_tool
    tip = pg + Rg @ (e + (L_TIP + PRELOAD) * u)
    return mark_of(tip, Rg @ u)


def part_track(R, keep):
    tk = S.ToolKin(NECK_DEG, [])
    out = {}
    S.TRAVEL = PEN_SPEED
    for ln in line_copies():
        key = f'{ln["sheet"]}/{ln["name"]}'
        Q, smp = plan_line(tk, ln)
        if Q is None:
            continue
        up = 0.015
        Qi = S.line_ik(tk, smp[0]['tip'], smp[0]['tip'] - up * smp[0]['axis'], smp[0]['axis'], Q[0], 4)
        Qo = S.line_ik(tk, smp[-1]['tip'], smp[-1]['tip'] - up * smp[-1]['axis'], smp[-1]['axis'], Q[-1], 4)
        if Qi is None or Qo is None:
            out[key] = dict(error='no 15 mm lift-off')
            continue
        Qp, lab, _ = S.weld_trajectory(tk, [dict(Q=Q, smp=smp, q_in=Qi[-1], q_out=Qo[-1])])
        ts, qs, ip, ab = S.run_on_rig(NECK_DEG, [], Qp, 'fitted', 'raw_sync', 'executor')
        ii = np.clip(np.round(ip).astype(int), 0, len(Qp) - 1)
        idx = [j for j in range(len(qs)) if lab[ii[j]] == ('weld', 0)]
        n2 = np.array([-ln['t'][1], ln['t'][0]])
        M = np.array([mark_of(*tk.fk(qs[j])) for j in idx])
        ct, along = (M - ln['p0']) @ n2, (M - ln['p0']) @ ln['t']
        sp = (along[100:] - along[:-100]) / 1.0
        sp2 = (along[20:] - along[:-20]) / 0.2
        out[key] = dict(aborted=ab, cross_track_mm=dict(median=round(1000 * float(np.median(np.abs(ct))), 3),
                                                        p95=round(1000 * float(np.percentile(np.abs(ct), 95)), 3),
                                                        max=round(1000 * float(np.abs(ct).max()), 3)),
                        speed_cv_pct=dict(w0_2s=round(100 * float(sp2.std() / sp2.mean()), 1),
                                          w1s=round(100 * float(sp.std() / sp.mean()), 1)))
        keep[key] = (along, ct)
        print('track', key, out[key], flush=True)
    R['tracking'] = out


def fit_rigid(P, D):
    """Least-squares rotation + translation taking P (n x 2) to D."""
    cp, cd = P.mean(0), D.mean(0)
    H = (P - cp).T @ (D - cd)
    U, _, Vt = np.linalg.svd(H)
    Rm = Vt.T @ U.T
    if np.linalg.det(Rm) < 0:
        Vt[-1] *= -1
        Rm = Vt.T @ U.T
    return lambda p: (np.asarray(p) - cp) @ Rm.T + cd


def fit_quad(P, D):
    def feats(p):
        p = np.atleast_2d(p)
        x, y = p[:, 0] - 0.21, p[:, 1]
        return np.c_[np.ones_like(x), x, y, x * x, x * y, y * y]
    C, *_ = np.linalg.lstsq(feats(P), D - P, rcond=None)
    return lambda p: np.atleast_2d(p) + feats(p) @ C


def fit_two(p0, p1, d0, d1):
    """Similarity (rotation, scale, translation) taking p0 -> d0 and p1 -> d1."""
    a, b = complex(*(p1 - p0)), complex(*(d1 - d0))
    z = b / a
    def f(p):
        w = complex(*(np.asarray(p) - p0)) * z
        return d0 + np.array([w.real, w.imag])
    return f


def part_mc(R, keep, n_draw=400, sig_meas=0.00015, sig_tool=0.0005, sig_tool_deg=1.0):
    """Random joint offsets (sigma per joint), holder errors and photo-measurement noise. For each round-1 line: the
    error along it (drawn uncorrected), and what is left after each correction estimated from the crosses, plus the
    simulated tracking error. Corrections: rigid (the sheet's position and turn fitted to all its crosses), one_point
    (shift by the error at the start cross), two_point (shift, turn and stretch from the start and end crosses),
    map (sheet V: a quadratic correction fitted to the crosses of the other lines and the corners)."""
    tk = S.ToolKin(NECK_DEG, [])
    rng = np.random.default_rng(5)
    plans, crosses = {}, {}
    for sheet in ('V', 'W'):
        cq = []
        for ln in sheet_lines(sheet):
            Q, smp = plan_line(tk, ln)
            if Q is None:
                continue
            plans[f'{sheet}/{ln["name"]}'] = (ln, Q[::2], np.array([x['P'][:2] for x in smp][::2]))
        for name, P, ln in cross_points(sheet):
            hint = None
            if ln is not None and f'{sheet}/{ln["name"]}' in plans:
                Qn = plans[f'{sheet}/{ln["name"]}'][1]
                hint = [Qn[0] if name.endswith('start') else Qn[-1]]
            q = solve_point(tk, P, axis_of(ln) if ln is not None else VERT, hint)
            if q is not None:
                cq.append((name, P, q))
        crosses[sheet] = cq
    out = {}
    for sg in (0.5, 1.0, 2.0, 4.0):
        res = {k: {} for k in plans}
        resid = {'V': [], 'W': []}
        for _ in range(n_draw):
            dq = rng.normal(0, sg * D2R, 5)
            dt = rng.normal(0, sig_tool, 3)
            da = rng.normal(0, sig_tool_deg * D2R, 2)
            drawn = {sh: {name: mark_q(tk, q + dq, dt, da) + rng.normal(0, sig_meas, 2) for name, P, q in cq}
                     for sh, cq in crosses.items()}
            printed = {sh: {name: P for name, P, q in cq} for sh, cq in crosses.items()}
            fits = {}
            for sh in ('V', 'W'):
                names = list(printed[sh])
                Pp = np.array([printed[sh][n] for n in names])
                Dd = np.array([drawn[sh][n] for n in names])
                fits[sh] = fit_rigid(Pp, Dd)
                resid[sh].append(float(np.median(np.linalg.norm(Dd - fits[sh](Pp), axis=1))))
            for key, (ln, Q, Ps) in plans.items():
                sh, nm = ln['sheet'], ln['name']
                E = np.array([mark_q(tk, q + dq, dt, da) for q in Q]) - Ps
                E = E + rng.normal(0, sig_meas, E.shape)
                n2 = np.array([-ln['t'][1], ln['t'][0]])
                c0, c1 = crosses_of(ln)
                d0, d1 = drawn[sh].get(f'{nm}.start'), drawn[sh].get(f'{nm}.end')
                corr = dict(none=np.zeros_like(Ps), rigid=fits[sh](Ps) - Ps)
                if d0 is not None:
                    corr['one_point'] = np.tile(d0 - c0, (len(Ps), 1))
                if d0 is not None and d1 is not None:
                    f2 = fit_two(c0, c1, d0, d1)
                    corr['two_point'] = np.array([f2(p) for p in Ps]) - Ps
                if sh == 'V':
                    others = [n for n in printed['V'] if not n.startswith(nm + '.')]
                    fq = fit_quad(np.array([printed['V'][n] for n in others]), np.array([drawn['V'][n] for n in others]))
                    corr['map'] = fq(Ps) - Ps
                along = (Ps - Ps[0]) @ ln['t']
                trk = np.interp(along, *keep[key]) if key in keep else 0.0
                for c, Ce in corr.items():
                    ct = (E - Ce) @ n2 + trk
                    res[key].setdefault(c, []).append((float(np.median(np.abs(ct))), float(np.abs(ct).max())))
        o = {}
        for key, d in res.items():
            o[key] = {c: dict(median_mm=round(1000 * float(np.median([x[0] for x in v])), 2),
                              max_mm_median=round(1000 * float(np.median([x[1] for x in v])), 2),
                              max_mm_p90=round(1000 * float(np.percentile([x[1] for x in v], 90)), 2))
                      for c, v in d.items()}
        o['cross_rigid_residual_mm_median'] = {sh: round(1000 * float(np.median(v)), 2) for sh, v in resid.items()}
        out[f'{sg}'] = o
        print('mc sigma', sg, json.dumps(o), flush=True)
    R['mc'] = dict(n_draw=n_draw, sigma_meas_mm=sig_meas * 1000, sigma_tool_mm=sig_tool * 1000,
                   sigma_tool_deg=sig_tool_deg, by_sigma=out)


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--v2d-demo', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--parts', default='reach,layout,track,mc')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, 'pen_predict.json')
    R = json.load(open(path)) if os.path.exists(path) else {}
    R['setup'] = dict(neck_deg=NECK_DEG, axis_x_mm=X_AXIS * 1000, sleeve_z_mm=Z_SLEEVE * 1000, tip_mm=L_TIP * 1000,
                      preload_mm=PRELOAD * 1000, tool_mass_g=TOOL_MASS * 1000, speed_mm_s=PEN_SPEED * 1000,
                      sheets={sh: {k: dict(p0=v[0], p1=v[1], n_v=v[2]) for k, v in d.items()} for sh, d in
                              SHEETS.items()}, corners_v=CORNERS_V, cross_gap_mm=CROSS_GAP * 1000,
                      copy_offset_mm=COPY_OFF * 1000)
    keep = {}
    t0 = time.time()
    parts = a.parts.split(',')
    if 'reach' in parts:
        part_reach(R)
        json.dump(R, open(path, 'w'), indent=1, default=float)
    if 'layout' in parts:
        part_layout(R)
        json.dump(R, open(path, 'w'), indent=1, default=float)
    if 'track' in parts or 'mc' in parts:
        part_track(R, keep)
        json.dump(R, open(path, 'w'), indent=1, default=float)
    if 'mc' in parts:
        part_mc(R, keep)
    R['wall_s'] = round(time.time() - t0, 1)
    json.dump(R, open(path, 'w'), indent=1, default=float)
    print('wall', R['wall_s'], 's')
