"""The real-arm pen trace (PLAN.md): the arm draws sheet V or W with a pen in the printed holder, you photograph the
sheet, the photo is measured, and the arm draws round 2 with the corrections. Built on the kit (so101-viz v2d_demo,
read only), in the kit's style: run it from v2d_demo/ with the kit's python, like the kit's own programs.

    PEN=<this repo>/docs/research/pen-trace-2026-12-21/pen.py
    $PY $PEN --check                          # packages, files, servos (read only), the photo measurer; no motion
    $PY $PEN --sheet V                        # dry run: plan everything, print the checks; nothing moves
    $PY $PEN --sheet V --execute              # the session: both rounds and both photos (asks before moving)
    $PY $PEN --sheet V --execute --round 1    # round 1 and its photo only
    $PY $PEN --sheet V --execute --round 2 --measured home_calib/runs/<...>/photo1_r1.json   # round 2 later
    $PY $PEN --rest --execute                 # after a stop: pen up, holder out, back to rest, motors off
    $PY $PEN --sheet V --sim [--sim-offsets 2] [--sim-seed 1]   # the same session on the simulated arm

The session, with --execute (each step says what it does and waits for you where it needs you):
  1. The arm must start at rest (folded); it saves home_calib/rest_pose.json for --rest.
  2. It rises to the tool pose (the hand in front of the base, about 27 deg from pointing down) and opens the jaws.
     You put the holder in from below, sleeve pointing forward, its tongue between the fingertips and the fixed
     fingertip on the ledge, and press Enter. The jaws close on the tongue; the gap they stop at is checked (the
     holder's width, 12 mm in the kit's pad-to-pad measure, +-2.5 mm; closing all the way means nothing is there:
     it opens again and asks once more). The gripper's grip is then firmed up (home.rawarm.firm_grip) and held
     HOLD_SQUEEZE_DEG past where it stopped.
  3. The touch-off (skip with --no-touch-off): at two blank spots on the sheet (pen_layout.PROBES, one far from the
     base and one near) the pen comes down 2 mm at a time from above the paper; at each step you say whether its
     tip touches (t) or not (Enter). Where it first touches gives how much higher or lower the real pen is than
     the plan (the joints' zero errors: about 1 cm at this reach for 2 deg; the pen tolerates the arm being lower,
     it slides up, but not 10 mm higher). The plan then puts the pen that much deeper or shallower, varying
     linearly with the distance from the base, and is re-planned; what it can no longer reach is left out. The
     pen goes no deeper than the holder provably clears the table. It leaves a dot at each spot.
  4. Round 1 is planned (pen_kin.plan_round, the joint ranges from your servo calibration less 3.5 deg), checked
     (table, the arm's own links, joint margins) and, when you type yes, drawn: each line with its two end crosses,
     and on sheet V the four corner crosses, at 5 mm/s on the paper, lifting 22 mm along the pen between strokes.
     The arm ends at the park pose (to the robot's left, out of a photo from above).
  5. You photograph the sheet from above, all of it with its four markers, and drag the photo file into the
     terminal. measure.py rectifies it, measures every line and cross and fits the corrections. The round-2
     commands are the two-point correction's (PLAN.md).
  6. Round 2 (yes again): the corrected copies on their cyan lines, and the slip check (an x over two of round 1's
     crosses, commanded to the same points; it flags over 2 mm only: in the simulation the arm's direction-dependent
     errors already put x and + 0.7-1.5 mm apart). Copies the corrections put out of reach are left out. Back to
     park; the second photo is measured (copies against their targets, the slip check).
  7. The arm brings the holder back to the tool pose. You hold it and press Enter; the jaws open; you take it out
     and press Enter; the arm folds back to rest and switches its motors off.
Ctrl-C stops the arm where it is (motors on, the jaw keeps its grip); then --rest (a new run refuses to start
until the arm is back within 8 deg of the saved rest pose). Every run is logged to
home_calib/runs/<time>_pen_<sheet>/ (run.json: every command, reading and answer; the photos' measurements).

--sim runs the same code on the kit's simulated arm (home.simrig.SimRig: the servo model fitted to the owner's arm,
gravity sag, the raw bus's timing), with the holder on the gripper and the prompts answered for you; the photos are
synthetic (synth.py: the true pen marks where the free tip would be on the paper, the sheet placed with a small
random error, seen by a phone camera). --sim-offsets D gives the program's joint map random zero errors of up to
D degrees (a calibration error), so round 2's corrections have something to correct.

Ground truth: none is read by the run. The simulation's true joint positions make its synthetic photos only.
"""
import argparse
import copy
import json
import os
import shutil
import sys
import tempfile
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pen_kin as K  # noqa: E402  (finds the kit and puts it on the path)
import pen_layout as PL  # noqa: E402
from home.executor import Abort  # noqa: E402
from home.kitrun import HoldingExecutor, add_kit_args, missing_setup  # noqa: E402
from home.rig import N_ARM, Clock, JointMap, Kin  # noqa: E402

HOLD_SQUEEZE_DEG = 4.0    # the jaw held this far past where it stopped on the holder's tongue (a squeeze); the slip
                          # check (round 2) says whether it held. Not yet measured on the real arm.
GAP_TOL = 0.0025          # the jaws must stop within this of the holder's width (Holder.jaw_gap)
T_JAW = 1.2               # s to open or close the jaws
FOLD_DIP = 0.005          # a fold path may not take the arm's lowest point this much below its ends'
PROBE_ABOVE = (0.020, 0.016, 0.012)   # touch-off: the free pen tip this high over the paper (by the plan) to come
                                      # and go (the first that can be reached)
PROBE_START = 0.008      # ... the first step this high, then down by PROBE_STEP to PROBE_LOW at most. Each step
PROBE_STEP = 0.002       # without a touch shows the real pen is at least that much higher than the model's, so the
PROBE_LOW = -0.030       # real holder clears the table by at least the model's distance plus that: the next step is
                         # taken only if that stays over CLEAR (sheet W's 45 deg sleeve meets the model table ~8 mm
                         # under the paper)
SIDE_NAMES = {1: '+y (to the robot\'s left)', -1: '-y (to the robot\'s right)'}


class Stop(Exception):
    """The session ends here without an arm fault (cancelled, a failed check)."""


# ------------------------------------------------------------------------------------------------ plans
def jaw_angles(kin, h):
    """Model jaw angles: open (to put the holder in), the holder's width, and the closing target (fully closed: the
    jaws stop on the tongue long before it)."""
    nom = kin.q_for_gap(h.jaw_gap)
    sign = float(np.sign(kin.q_for_gap(0.0) - nom)) or -1.0
    return dict(open=kin.q_for_gap(K.JAW_OPEN_GAP), nominal=nom, close_to=float(kin.rb.jaw_q[0]), sign=sign)


def path_to_tool(kin, q_rest, q_tool, jaw_open):
    """From the folded rest to the tool pose (the jaws empty), opening the jaws on the way: the kit's unfold first
    (a hand lying on the shoulder), then one joint move. Returns (Q 100 Hz x 6, lowest point dip in m)."""
    from home.planner import KinRobot, unfold
    rb = KinRobot(kin.m, np.asarray(q_rest, float))
    q = np.asarray(q_rest, float)
    qu = unfold(rb, q)
    if qu is not None:
        rb.move_joints(qu, max(1.5, float(np.abs(qu - q)[:N_ARM].max()) / 0.3), jaw=q[5])
        q = np.asarray(qu, float)
    qt = np.r_[q_tool[:N_ARM], jaw_open]
    rb.move_joints(qt, max(3.0, float(np.abs(qt - q)[:N_ARM].max()) / 0.5), jaw=jaw_open)
    rb.cut('to_tool')
    Q = np.vstack([s[1] for s in rb.segments()])
    low = lambda qq: float(kin.cloud_world(qq)[:, 2].min())
    ends = min(low(Q[0]), low(Q[-1]))
    dip = ends - min(low(x) for x in Q[::5])
    return Q, dip


def jaw_move(q5, j0, j1, T=T_JAW):
    """The arm still at q5 (5 joints), the jaw from j0 to j1 (min-jerk)."""
    n = max(2, int(round(T / 0.01)))
    s = np.arange(n + 1) / n
    r = 10 * s ** 3 - 15 * s ** 4 + 6 * s ** 5
    return np.c_[np.repeat(np.asarray(q5, float)[None, :N_ARM], n + 1, 0), j0 + (j1 - j0) * r]


def air_path(pk, qa, qb):
    """A move with the pen in the air (min-jerk, 5 joints), straight in joint space or by the hover pose; None if
    neither keeps the pen and the arm clear."""
    qa, qb = np.asarray(qa, float)[:N_ARM], np.asarray(qb, float)[:N_ARM]
    if K._air_ok(pk, qa, qb):
        return np.array([qa] + K.min_jerk(qa, qb, K.move_time(qa, qb)))
    hv = K.hover_pose(pk, hint=[qa])
    if hv is not None and K._air_ok(pk, qa, hv) and K._air_ok(pk, hv, qb):
        return np.array([qa] + K.min_jerk(qa, hv, K.move_time(qa, hv)) + K.min_jerk(hv, qb, K.move_time(hv, qb)))
    return None


def pen_up_path(pk, q, up=0.03):
    """From wherever a stop left the pen: straight back up along its axis by `up` (IK every 2 mm), then to the tool
    pose through the air. None if that cannot be planned."""
    q = np.asarray(q, float)[:N_ARM]
    tip, ax = pk.fk(q)
    pts, qq, Q = [], q, [q]
    n = max(2, int(round(up / 0.002)))
    for k in range(1, n + 1):
        q1, pe, an = pk.ik(tip - ax * up * k / n, ax, qq)
        if not pk.ok(pe, an):
            break
        Q.append(q1)
        qq = q1
    Q = np.array(Q)
    # 3 s for the lift whatever its length: slow near the paper
    Qs = np.array([np.interp(np.linspace(0, len(Q) - 1, 301), np.arange(len(Q)), Q[:, j]) for j in range(N_ARM)]).T
    rest = air_path(pk, Qs[-1], K.fixed_pose('tool', pk.h.side))
    return None if rest is None else np.vstack([Qs, rest[1:]])


def plan_session(pk, kin, q_rest, sheet, rounds, jaw, commands2=None, say=print):
    """Everything the session runs, planned and checked before anything moves (round 2 with the nominal copies when
    its commands are not known yet: they come from the first photo)."""
    side = pk.h.side
    q_tool, q_park = K.fixed_pose('tool', side), K.fixed_pose('park', side)
    P = dict(q_tool=q_tool, q_park=q_park, problems=[])
    P['to_tool'], dip = path_to_tool(kin, q_rest, q_tool, jaw['open'])
    P['to_tool_dip_mm'] = round(1000 * dip, 1)
    if dip > FOLD_DIP:
        P['problems'].append(f'the move from rest to the tool pose dips {1000 * dip:.0f} mm toward the table')
    q_from = q_tool
    for r in rounds:
        t0 = time.time()
        pl = K.plan_round(pk, sheet, r, q_from, q_end=q_park, commands=commands2 if r == 2 else None)
        ck = K.check_plan(pk, pl)
        ck['plan_s'] = round(time.time() - t0, 1)
        P[f'round{r}'], P[f'check{r}'] = pl, ck
        for name, err in pl['errors']:
            P['problems'].append(f'round {r}: {name}: {err}')
        if ck['min_clear_mm'] < 1000 * K.CLEAR or ck['min_self_clear_mm'] < 1000 * K.SELF_CLEAR:
            P['problems'].append(f'round {r}: too close (table {ck["min_clear_mm"]} mm, own links '
                                 f'{ck["min_self_clear_mm"]} mm)')
        q_from = q_park
    P['park_to_tool'] = air_path(pk, q_park, q_tool)
    if P['park_to_tool'] is None:
        P['problems'].append('no clear way from the park pose back to the tool pose')
    return P


def summary_of(P, rounds, speed):
    out = [f'to the tool pose: {len(P["to_tool"]) * 0.01 / speed:.0f} s']
    for r in rounds:
        ck = P[f'check{r}']
        out.append(f'round {r}: {ck["n_items"]} strokes and lines, {ck["duration_s"] / speed:.0f} s '
                   f'({ck["touching_s"] / speed:.0f} s on the paper); the arm at least {ck["min_clear_mm"]} mm from the '
                   f'table, the pen {ck["min_self_clear_mm"]} mm from the arm\'s links, the free pen tip at least '
                   f'{ck["min_air_tip_mm"]} mm over the paper between strokes; joint margins (deg) '
                   f'{ck["min_limit_margin_deg"]}; planned in {ck["plan_s"]} s')
    return out


# ------------------------------------------------------------------------------------------------ helpers
def clean_path(s):
    """A path typed or dragged into a terminal: quotes, a trailing space and macOS's backslash-escapes removed."""
    s = s.strip()
    if len(s) > 1 and s[0] == s[-1] and s[0] in '\'"':
        s = s[1:-1]
    return os.path.expanduser(s.replace('\\ ', ' ').replace('\\(', '(').replace('\\)', ')'))


def go_ahead(ask, prompt):
    try:
        return ask(prompt).strip().lower() == 'yes'
    except (KeyboardInterrupt, EOFError):
        return False


def wait_enter(ask, prompt):
    try:
        a = ask(prompt).strip().lower()
    except (KeyboardInterrupt, EOFError):
        raise Stop('stopped by you at a prompt')
    if a in ('q', 'quit', 'stop', 'no'):
        raise Stop('stopped by you at a prompt')
    return a


def run_q(ex, Q6, name):
    ex.run(np.asarray(Q6, float), name)


def check_start(ex, q_plan, what):
    d = float(np.abs(ex.read_q()[:N_ARM] - np.asarray(q_plan)[:N_ARM]).max())
    if d > np.radians(5):
        raise Stop(f'the arm is {np.degrees(d):.0f} deg from where {what} starts: did it move? Nothing more moves.')


def grip_reading(arm, jm, kin):
    q = jm.to_q(arm.read())
    out = dict(q5_deg=round(float(np.degrees(q[5])), 2), gap_mm=round(1000 * float(np.interp(q[5], kin.rb.jaw_q,
                                                                                               kin.rb.jaw_gap)), 1))
    if hasattr(arm, 'gripper'):
        g = arm.gripper()
        out.update(pct=round(g['pct'], 2), load=g['load'], current_ma=g['current_ma'], temp_c=g['temp_c'],
                   overload=g['overload'])
    return out


def near_saved_rest(d, q, tol_deg):
    """Is q within tol_deg (every arm joint) of the rest pose a run started from (rest_pose.json)? None if no run
    has saved one. The kit's at_rest_pose (the arm's lowest point near the table) is also true while the pen
    draws, so a stopped pen run must not be taken for rest by it alone."""
    path = os.path.join(d, 'rest_pose.json')
    if not os.path.exists(path):
        return None
    q_rest = np.array(json.load(open(path))['q'])
    return bool(np.degrees(np.abs(np.asarray(q)[:N_ARM] - q_rest[:N_ARM])).max() <= tol_deg)


# ------------------------------------------------------------------------------------------------ touch-off
TOUCH_TAG = '[touch-off'


def probe_axis(sheet, P):
    """The pen's axis at a touch-off spot: that of the sheet's nearest line (sheet V: vertical)."""
    lns = PL.lines(sheet)
    d = [np.linalg.norm(P - (ln['p0'] + ln['p1']) / 2) for ln in lns]
    return np.asarray(K.axis_for(sheet, lns[int(np.argmin(d))]), float)


def probe_poses(pk, P, ax, q_hint):
    """Model poses with the free pen tip at the touch-off heights over P (vertical, m): one of PROBE_ABOVE, then
    PROBE_START down by PROBE_STEP as far as PROBE_LOW or the last pose IK reaches without a jump; the model holder's
    distance from the table at each (touch_off decides how deep it may really go). The first must be clear and the
    poses must reach at least as deep as the pen draws. Returns (poses, heights, table distances) or None."""
    tip_at = lambda h: np.r_[P, K.Z_PAPER] + (h / ax[2] - pk.h.slack + K.PRELOAD) * ax
    hint = [np.asarray(q_hint, float)[:N_ARM]]
    for h_up in PROBE_ABOVE:
        sols = pk.branches(tip_at(h_up), ax, hint=hint)
        if sols:
            break
    else:
        return None
    Q, hs, q = [sols[0]], [h_up], sols[0]
    for h in np.arange(PROBE_START, PROBE_LOW - 1e-9, -PROBE_STEP):
        q1, pe, an = pk.ik(tip_at(h), ax, q)
        jump = np.abs(q1 - q).max() > np.radians(5) and len(hs) > 1      # a branch flip between 2 mm steps
        if not pk.ok(pe, an) or jump:
            break
        Q.append(q1)
        hs.append(h)
        q = q1
    dist = np.array([pk.table_distance(x) for x in Q])
    draw_h = -pk.h.slack * abs(ax[2])                  # the free tip's height while drawing
    if len(hs) < 3 or hs[-1] > draw_h + 0.0005 or dist[1] < K.CLEAR + PROBE_START:
        return None
    return np.array(Q), np.array(hs), dist


def replan_problems(pl, ck, r):
    """After a re-plan (measured pen height, round 2's corrections): (stop reason or None, skipped items). Items that
    cannot be reached are left out (plan_round skips them); the round is still worth drawing while round 1 keeps a
    line and 3 crosses, round 2 a copy."""
    skipped = [f'{n}: {e}' for n, e in pl['errors']]
    if ck['min_clear_mm'] < 1000 * K.CLEAR:
        return f'the arm {ck["min_clear_mm"]} mm from the table', skipped
    lines = [it for it in pl['items'] if it['kind'] == 'line']
    crosses = {it['cross'] for it in pl['items'] if it.get('cross')}
    if not lines or (r == 1 and len(crosses) < 3):
        return 'too little of it can be reached', skipped
    return None, skipped


def touch_off(ex, pk, sheet, q_jaw, ask, say, res):
    """Before round 1: at two blank spots (far, near; PL.PROBES) the pen comes down PROBE_STEP at a time and you say
    when its tip touches the paper. Where it touches gives how much higher (or lower) the real pen is than the plan
    thinks (the joints' zero errors); the plan then puts the pen that much deeper (or shallower) along its axis,
    varying linearly with the distance from the base. Returns the pose the arm is in (above the near spot)."""
    out = res.setdefault('touch_off', [])
    q = ex.read_q()[:N_ARM]
    deltas, radii = [], []
    say(f'\ntouch-off: at two blank spots the pen comes down {1000 * PROBE_STEP:.0f} mm at a time; watch its tip')
    for k, pg in enumerate(PL.PROBES[sheet]):
        P = PL.robot_of(np.array(pg))
        ax = probe_axis(sheet, P)
        pp = probe_poses(pk, P, ax, q)
        if pp is None:
            raise Stop(f'touch-off spot {k + 1} (page {pg} mm) cannot be reached')
        Qp, hs, dist = pp
        path = air_path(pk, q, Qp[0])
        if path is None:
            raise Stop(f'no clear way to touch-off spot {k + 1}')
        Q6 = lambda Q: np.c_[Q, np.full(len(Q), q_jaw)]
        run_q(ex, Q6(path), f'probe{k + 1}_to')
        touched = None
        deepest = None
        for i in range(1, len(Qp)):
            # no touch at the step before: the real pen is more than -hs[i-1] higher than the model's, so the real
            # holder is at least dist[i] - hs[i-1] over the table at step i
            if dist[i] - hs[i - 1] < K.CLEAR:
                deepest = hs[i - 1]
                break
            seg = np.array([Qp[i - 1]] + K.min_jerk(Qp[i - 1], Qp[i], 1.2 if i == 1 else 0.6))
            run_q(ex, Q6(seg), f'probe{k + 1}_down')
            ex.hold(0.4, 'probe_hold')
            a = wait_enter(ask, f'{TOUCH_TAG} {k + 1}/2] by the plan the pen tip is {1000 * hs[i]:+.0f} mm over the '
                                f'paper. Does it touch the paper? (Enter: no, {1000 * PROBE_STEP:.0f} mm lower; t: it '
                                f'touches; q: stop) ')
            if a == 't':
                touched = i
                break
        if touched is None:
            low = hs[-1] if deepest is None else deepest
            raise Stop(f'the pen did not reach the paper at spot {k + 1} even {1000 * -low:.0f} mm below it by the '
                       f'plan (as deep as the holder can go there): the arm is that much higher than it thinks (joint '
                       f'zeros?), or the pen sticks in the sleeve or its clip is set too high. Nothing drawn.')
        if touched == 1:
            raise Stop(f'the pen touched at the first step ({1000 * hs[1]:.0f} mm over the paper by the plan): the arm '
                       f'is lower than it thinks by more than that. Check the sheet lies flat on the table and the '
                       f'clip setting (PLAN.md), then run again.')
        delta = -(hs[touched] + hs[touched - 1]) / 2       # the real pen this much higher than the plan's
        r = float(np.hypot(*P))
        deltas.append(delta)
        radii.append(r)
        out.append(dict(spot=k + 1, page_mm=list(pg), reach_mm=round(1000 * r, 1), touched_at_plan_mm=round(
            1000 * hs[touched], 1), higher_mm=round(1000 * delta, 1), steps=touched))
        say(f'  spot {k + 1}: the pen is {1000 * delta:+.0f} mm higher than the plan (+- {500 * PROBE_STEP:.0f} mm)')
        up = np.array([Qp[touched]] + K.min_jerk(Qp[touched], Qp[0], 1.0))
        run_q(ex, Q6(up), f'probe{k + 1}_up')
        q = Qp[0]
    (d1, d2), (r1, r2) = deltas, radii
    slope = (d2 - d1) / (r2 - r1)
    pk.depth = lambda xy: d1 + slope * (float(np.hypot(*xy)) - r1)
    res['depth_model'] = dict(higher_mm_at=[[round(1000 * r1, 1), round(1000 * d1, 1)],
                                            [round(1000 * r2, 1), round(1000 * d2, 1)]],
                              slope_mm_per_100mm=round(100 * 1000 * slope / 1000, 2))
    if max(abs(d1), abs(d2)) > 0.6 * pk.h.slack + 0.006:
        say(f'  note: that is a large height error ({1000 * max(abs(d1), abs(d2)):.0f} mm): the joint calibration may be '
            f'off; the plan corrects for it, linearly across the sheet')
    return q


# ------------------------------------------------------------------------------------------------ the session
def take_holder(ex, arm, jm, kin, pk, jaw, ask, say, res, sim=False):
    """At the tool pose with the jaws open: the holder in, the jaws closed on it, the grip checked and firmed.
    Returns the jaw angle to hold while drawing."""
    q_tool = K.fixed_pose('tool', pk.h.side)
    if sim:
        say('(simulation: the holder is part of the model; the jaws close to its width)')
        run_q(ex, jaw_move(q_tool, jaw['open'], jaw['nominal']), 'close')
        res['grip'] = dict(sim=True)
        return jaw['nominal']
    for attempt in (1, 2):
        wait_enter(ask, f'\nPut the holder in: from below, sleeve pointing forward (toward you), the tongue between '
                        f'the fingertips, the fixed fingertip on the ledge between the two lips; hold it there and '
                        f'press Enter (the jaws close in {T_JAW:.0f} s). ')
        run_q(ex, jaw_move(q_tool, jaw['open'], jaw['close_to']), f'close{attempt}')
        ex.hold(0.5, 'close_hold')
        g = grip_reading(arm, jm, kin)
        res[f'grip_try{attempt}'] = g
        gap = g['gap_mm'] / 1000
        if abs(gap - pk.h.jaw_gap) <= GAP_TOL:
            break
        if gap < pk.h.jaw_gap - GAP_TOL:
            say(f'the jaws closed to {g["gap_mm"]:.1f} mm: nothing between them (the holder is {1000 * pk.h.jaw_gap:.0f}'
                f' mm in this measure). Opening again.')
        else:
            say(f'the jaws stopped at {g["gap_mm"]:.1f} mm, wider than the holder ({1000 * pk.h.jaw_gap:.0f} mm): '
                f'is it in crooked? Opening again.')
        run_q(ex, jaw_move(q_tool, jaw['close_to'], jaw['open']), f'open{attempt}')
    else:
        raise Stop('the holder was not gripped at its width twice: check how it sits (and pen_holder.json\'s '
                   'jaw_gap), then run again')
    if hasattr(arm, 'firm_grip'):
        res['firm_grip'] = arm.firm_grip(True)
    q_stop = np.radians(g['q5_deg'])
    q_hold = float(np.clip(q_stop + jaw['sign'] * np.radians(HOLD_SQUEEZE_DEG), kin.rb.jaw_q[0], kin.rb.jaw_q[-1]))
    run_q(ex, jaw_move(q_tool, jaw['close_to'], q_hold, 0.5), 'squeeze')
    res['hold_q5_deg'] = round(float(np.degrees(q_hold)), 2)
    say(f'holding the holder: the jaws stopped at {g["gap_mm"]:.1f} mm' + (f', gripper load {g["load"]:.0f} %'
                                                                         if 'load' in g else ''))
    wait_enter(ask, 'Let go of it; check the pen slides freely in the sleeve and its clip is set (PLAN.md: the tip '
                    f'{1000 * pk.h.tip_out:.0f} mm out of the sleeve); press Enter. ')
    return q_hold


def draw_round(ex, plan, q_jaw, say, res):
    Q6 = np.c_[plan['Q'], np.full(len(plan['Q']), q_jaw)]
    check_start(ex, Q6[0], f'round {plan["round"]}')
    n0 = len(ex.log)
    t0 = time.time()
    try:
        for k, (name, i0, i1) in enumerate(plan['segments']):
            say(f'  {name}' if name != 'back' else '  to park')
            run_q(ex, Q6[i0:i1 + 1], name)
    finally:
        res['executor'] = ex.log[n0:]
        res['wall_s'] = round(time.time() - t0, 1)


def ask_photo(ask, say, what, photo_source=None):
    if photo_source is not None:
        return photo_source(what)
    while True:
        try:
            ans = ask(f'\n{what}\nDrag the photo file into this window and press Enter (or type skip): ')
        except (KeyboardInterrupt, EOFError):
            return None
        if ans.strip().lower() == 'skip':
            return None
        p = clean_path(ans)
        if os.path.isfile(p):
            return p
        say(f'no file at {p!r}: try again')


PHOTO_HOW = ('Photograph the sheet from straight above, the whole sheet in the picture with its four black markers, '
             'sharp, evenly lit, no shadow of the arm or your hand on it (the arm is parked out of the way). '
             'Use the phone\'s main camera (1x), no zoom.')


def session(arm, clock, jm, kin, pk, q0, sheet, rounds, opts, ask=None, say=print, log=None, photo_source=None,
            measured=None):
    """The whole session from rest to rest (see the module docstring). log: filled as it goes. Returns log."""
    ask = ask or (lambda p: input(p))           # looked up at call time (tests replace input)
    import measure as M
    log = {} if log is None else log
    speed, run_dir = opts['speed'], opts['run_dir']
    jaw = jaw_angles(kin, pk.h)
    commands2 = None
    if measured:
        R1 = json.load(open(measured))
        if R1.get('sheet') != sheet or R1.get('round') != 1:
            raise Stop(f'{measured} is not a round-1 measurement of sheet {sheet}')
        commands2 = {k: tuple(np.array(v) for v in vv) for k, vv in R1['corrections']['round2_commands'].items()}
        log['measured_from'] = os.path.abspath(measured)
    t0 = time.time()
    P = plan_session(pk, kin, q0, sheet, rounds, jaw, commands2)
    log['plan'] = dict(s=round(time.time() - t0, 1), to_tool_dip_mm=P['to_tool_dip_mm'], problems=P['problems'],
                       **{f'check{r}': P[f'check{r}'] for r in rounds},
                       **{f'items{r}': [it['name'] for it in P[f'round{r}']['items']] for r in rounds})
    say(f'planned sheet {sheet}, round{"s" if len(rounds) > 1 else ""} {" and ".join(map(str, rounds))} '
        f'({log["plan"]["s"]} s), pen leaning to {SIDE_NAMES[pk.h.side]}:')
    for line in summary_of(P, rounds, speed):
        say('  ' + line)
    if 2 in rounds and commands2 is None:
        say('  (round 2 planned with the copies uncorrected: its real commands come from the first photo)')
    if P['problems']:
        log['result'] = 'no_plan'
        for p in P['problems']:
            say(f'  PROBLEM: {p}')
        say('not run: see the problems above')
        return log
    if not opts['execute']:
        log['result'] = 'dry_run'
        say('dry run: nothing moved. Add --execute to run it.')
        return log
    if not (opts['yes'] or go_ahead(ask, f'\nStart: the arm rises to the tool pose and opens its jaws for the holder '
                                         f'({speed:.0%} speed). [type yes] ')):
        log['result'] = 'cancelled'
        say('cancelled: nothing moved')
        return log
    ex = opts.get('executor') or HoldingExecutor(arm, jm, clock, kin, speed=speed)
    res = log.setdefault('execution', {})
    state = log.setdefault('state', {})
    try:
        say('to the tool pose')
        check_start(ex, P['to_tool'][0], 'the move to the tool pose')
        run_q(ex, P['to_tool'], 'to_tool')
        state['holder'] = 'going_in'
        q_hold = take_holder(ex, arm, jm, kin, pk, jaw, ask, say, res, sim=opts.get('sim', False))
        state['holder'] = 'in'
        if opts.get('on_holder_in'):
            opts['on_holder_in']()
        if opts.get('touch_off', True):
            q_now = touch_off(ex, pk, sheet, q_hold, ask, say, res)
            r0 = rounds[0]
            pl = K.plan_round(pk, sheet, r0, q_now, q_end=P['q_park'], commands=commands2 if r0 == 2 else None)
            ck = K.check_plan(pk, pl)
            stop, skipped = replan_problems(pl, ck, r0)
            P[f'round{r0}'], P[f'check{r0}'] = pl, ck
            log['plan'][f'check{r0}_after_touch_off'] = dict(ck, skipped=skipped)
            if stop:
                raise Stop(f'round {r0}, re-planned for the measured pen height, cannot be drawn: {stop} ('
                           + '; '.join(skipped) + ')')
            if skipped:
                say(f'round {r0}, re-planned for the measured pen height, leaves out what it cannot reach: '
                    + '; '.join(skipped))
        for r in rounds:
            if r == 2 and 1 in rounds:
                R1 = log.get('photo1')
                if not R1 or 'round2_commands' not in R1.get('corrections', {}):
                    say('no round-1 measurement: round 2 needs one (its copies are drawn where the corrections put '
                        'them). Stopping after round 1.')
                    break
                commands2 = {k: tuple(np.array(v) for v in vv) for k, vv in
                             R1['corrections']['round2_commands'].items()}
                q_from = P['q_park']
                pl = K.plan_round(pk, sheet, 2, q_from, q_end=P['q_park'], commands=commands2)
                ck = K.check_plan(pk, pl)
                stop, skipped = replan_problems(pl, ck, 2)
                P['round2'], P['check2'] = pl, ck
                log['plan']['check2_corrected'] = dict(ck, skipped=skipped)
                if stop:
                    say(f'round 2 with the corrections cannot be drawn: {stop} (' + '; '.join(skipped) + ')')
                    break
                if skipped:
                    say('round 2 leaves out what the corrections put out of reach: ' + '; '.join(skipped))
            pl = P[f'round{r}']
            say(f'\nround {r}: {P[f"check{r}"]["duration_s"] / speed:.0f} s')
            if not (opts['yes'] or go_ahead(ask, f'Draw round {r} of sheet {sheet}? The arm will move. [type yes] ')):
                say(f'round {r} not drawn')
                break
            rr = res.setdefault(f'round{r}', {})
            draw_round(ex, pl, q_hold, say, rr)
            state['at'] = 'park'
            say(f'round {r} drawn; the arm is parked')
            photo = ask_photo(ask, say, f'Photo {r}: ' + PHOTO_HOW, photo_source)
            if photo is None:
                say('no photo: measure it later with measure.py' + (' (round 2 needs it: stopping here)'
                                                                     if r == 1 and 2 in rounds else ''))
                if r == 1:
                    break
                continue
            kept = os.path.join(run_dir, f'photo{r}{os.path.splitext(photo)[1].lower() or ".jpg"}')
            if os.path.abspath(photo) != os.path.abspath(kept):
                shutil.copy2(photo, kept)                # the photo kept with the run (measured from this copy)
            log[f'photo{r}_original'] = os.path.abspath(photo)
            photo = kept
            log[f'photo{r}_path'] = kept
            try:
                R = M.measure(photo, sheet, r, opts.get('ruler_mm', 100.0),
                              round1=log.get('photo1_json') or measured, out_dir=run_dir, say=say)
            except SystemExit as e:              # measure.py's own refusals (markers not seen, ...)
                say(f'the photo could not be measured: {e}')
                R = None
            except Exception as e:
                say(f'the photo could not be measured: {type(e).__name__}: {e}')
                R = None
            if R is None:
                if r == 1:
                    break
                continue
            log[f'photo{r}'] = {k: v for k, v in R.items() if k not in ('lines',)}
            log[f'photo{r}_json'] = R['_paths']['json']
            if r == 1 and R['corrections'].get('crosses_found', 0) < 3:
                say('fewer than 3 crosses found: no corrections; look at the overlay ' + R['_paths']['overlay'])
                break
        # the holder back out
        say('\nback to the tool pose with the holder')
        check_start(ex, P['park_to_tool'][0], 'the move back to the tool pose')
        run_q(ex, np.c_[P['park_to_tool'], np.full(len(P['park_to_tool']), q_hold)], 'park_to_tool')
        give_back(ex, arm, jm, kin, pk, jaw, q_hold, ask, say, res, sim=opts.get('sim', False))
        state['holder'] = 'out'
        if opts.get('on_holder_out'):
            opts['on_holder_out']()
        say('folding back to rest')
        Q = P['to_tool'][::-1]
        check_start(ex, Q[0], 'the fold back to rest')
        run_q(ex, Q, 'to_rest')
        log['result'] = 'done'
    except Abort as e:
        say(f'\nSTOPPED: {e}')
        log['result'] = 'stopped'
        res['reason'] = str(e)
    except Stop as e:
        say(f'\n{e}')
        log['result'] = 'stopped_check'
        res['reason'] = str(e)
    except (KeyboardInterrupt, EOFError):
        ex.stop_here()
        say('\nSTOPPED: stopped by you (Ctrl-C); the arm holds its position')
        log['result'] = 'stopped'
        res['reason'] = 'Ctrl-C'
    finally:
        log['executor_other'] = [e for e in ex.log if e['seg'] in ('to_tool', 'park_to_tool', 'to_rest')][::5]
    return log


def give_back(ex, arm, jm, kin, pk, jaw, q_hold, ask, say, res, sim=False):
    q_tool = K.fixed_pose('tool', pk.h.side)
    if hasattr(arm, 'firm_grip'):
        arm.firm_grip(False)
    if not sim:
        wait_enter(ask, '\nHold the holder (it drops out when the jaws open) and press Enter: the jaws open. ')
    run_q(ex, jaw_move(q_tool, q_hold, jaw['open']), 'open_out')
    if not sim:
        wait_enter(ask, 'Take the holder out and press Enter when the jaws are empty: the arm then folds to rest. ')
        if hasattr(arm, 'gripper'):
            g = grip_reading(arm, jm, kin)
            res['grip_after_out'] = g
            if g['gap_mm'] < 1000 * K.JAW_OPEN_GAP - 6:
                raise Stop(f'the jaws are at {g["gap_mm"]:.0f} mm, not open: is the holder still in? The arm stays '
                           f'here; take it out, then --rest')


# ------------------------------------------------------------------------------------------------ --rest
def pen_rest(a, jm, kin, pk, d, say=print, ask=None, arm=None, clock=None):
    """From wherever a stop left the arm: the pen up along its axis and to the tool pose (if the holder is in), the
    holder out, then the fold back to rest (the same path as the session's), motors off."""
    from home.auto import open_arm
    ask = ask or (lambda p: input(p))
    path = os.path.join(d, 'rest_pose.json')
    if not os.path.exists(path):
        raise SystemExit(f'no rest pose saved yet ({path} is written by a run that starts at rest)')
    q_rest = np.array(json.load(open(path))['q'])
    a.execute = True
    own = arm is None
    arm = arm or open_arm(a)
    clock = clock or Clock()
    try:
        q = jm.to_q(arm.read())
        if near_saved_rest(d, q, 4.0):
            say('the arm is at rest')
            if hasattr(arm, 'release'):
                arm.release()
            return 0
        jaw = jaw_angles(kin, pk.h)
        ex = HoldingExecutor(arm, jm, clock, kin, speed=0.5)
        q_tool = K.fixed_pose('tool', pk.h.side)
        # the holder still in? The jaws near its width, or squeezing something (a stop keeps the squeeze; a closed
        # program softens it, so the gap decides, not the load alone). Unsure: treat it as in (the pen goes up
        # first, which is safe either way).
        g = grip_reading(arm, jm, kin)
        near_width = abs(g['gap_mm'] / 1000 - pk.h.jaw_gap) <= GAP_TOL + 0.0015
        squeezing = g.get('load', 0) > 5 and g['gap_mm'] < 1000 * K.JAW_OPEN_GAP - 6
        held = near_width or squeezing or not hasattr(arm, 'gripper')
        say(f'the jaws are at {g["gap_mm"]:.1f} mm' + (f', load {g["load"]:.0f} %' if 'load' in g else '')
            + (': the holder is taken to be in' if held else ': the jaws are empty'))
        if held:
            Q = pen_up_path(pk, q)
            if Q is None:
                raise SystemExit('cannot plan the pen up and back to the tool pose from here: hold the holder, '
                                 'switch the motors off (unplug the arm\'s power) and fold it by hand')
            say(f'pen up and to the tool pose ({len(Q) * 0.01 / ex.speed:.0f} s, slowly)')
            run_q(ex, np.c_[Q, np.full(len(Q), q[5])], 'rest_pen_up')
            give_back(ex, arm, jm, kin, pk, jaw, q[5], ask, say, {})
            q = jm.to_q(arm.read())
        Q, dip = path_to_tool(kin, q_rest, q_tool, jaw['open'])
        if np.abs(q[:N_ARM] - Q[-1][:N_ARM]).max() > np.radians(5):
            Q2 = air_path(pk, q, q_tool)
            if Q2 is None:
                raise SystemExit('no clear way to the tool pose from here: move the arm near it by hand (motors off)')
            run_q(ex, np.c_[Q2, np.full(len(Q2), q[5])], 'rest_to_tool')
        say('folding back to rest')
        run_q(ex, Q[::-1], 'to_rest')
        if hasattr(arm, 'release'):
            arm.release()
        say('at rest: motors off')
        return 0
    finally:
        if own:
            arm.disconnect()


# ------------------------------------------------------------------------------------------------ --check
def pen_check(a, d, holder_path):
    ok = True

    def line(good, what, note=''):
        nonlocal ok
        ok &= bool(good)
        print(f'  [{"ok" if good else "!!"}] {what}' + (f': {note}' if note else ''))
    print('python packages:')
    for mod in ('numpy', 'cv2', 'scipy', 'mujoco', 'scservo_sdk'):
        try:
            __import__(mod)
            line(True, mod)
        except Exception as e:
            line(False, mod, f'{type(e).__name__}: {e}')
    try:
        import cv2
        cv2.aruco.ArucoDetector
        line(True, 'cv2.aruco (the photo\'s markers)')
    except Exception as e:
        line(False, 'cv2.aruco', f'{e} (pip install opencv-contrib-python, or opencv-python >= 4.7)')
    print('files:')
    for what, how in [m for m in missing_setup(a) if 'camera.json' not in m[0]]:
        line(False, what, how)
    line(True, holder_path, 'there' if os.path.exists(holder_path) else 'written with defaults on the first run: '
                                                                        'edit it if the print or the pen differ')
    for s in ('V', 'W'):
        p = os.path.join(HERE, 'sheets', f'sheet_{s}.pdf')
        line(os.path.exists(p), p)
    print('the photo measurer (a synthetic photo of a perfect drawing):')
    try:
        import measure as M
        import synth
        rng = np.random.default_rng(0)
        ink = [PL.page_of(np.linspace(ln['p0'], ln['p1'], 100)) for ln in PL.lines('V')]
        img, _ = synth.photo('V', ink, rng)
        tmp = tempfile.mkdtemp()
        import cv2
        p = os.path.join(tmp, 'check.jpg')
        cv2.imwrite(p, img)
        R = M.measure(p, None, 1, say=lambda s: None)
        e = max(R['lines'][k].get('max_abs_mm', 9) for k in R['lines'])
        line(e < 0.1 and R['sheet'] == 'V', f'sheet found from its markers, lines measured (worst {e:.3f} mm)')
    except SystemExit as e:
        line(False, 'measure.py', str(e))
    except Exception as e:
        line(False, 'measure.py', f'{type(e).__name__}: {e}')
    if not os.path.exists(a.port) or not os.path.exists(os.path.join(d, 'joint_map.json')):
        print('not ready: see the [!!] lines')
        return 1
    print('arm (read only):')
    from home.auto import at_rest_pose, open_arm
    arm = None
    try:
        a.execute = False
        jm = JointMap.load(os.path.join(d, 'joint_map.json'))
        kin = Kin()
        arm = open_arm(a)
        q = jm.to_q(arm.read())
        line(True, f'all 6 servos answer on {a.port}')
        rest = at_rest_pose(kin, q) and near_saved_rest(d, q, 8.0) is not False
        line(rest, 'the arm is at rest', '' if rest else 'a stopped run left it out: --rest --execute (or fold it onto '
                                                         'its rest stops by hand, motors off)')
        if hasattr(arm, 'gripper'):
            g = arm.gripper()
            line(g['temp_c'] < 50, f'gripper at {g["pct"]:.1f} %, {g["temp_c"]} C')
    except Exception as e:
        line(False, f'servos on {a.port}', f'{type(e).__name__}: {e}')
    finally:
        if arm is not None:
            arm.disconnect()
    print('all good: next the dry run (--sheet V)' if ok else 'not ready: see the [!!] lines')
    return 0 if ok else 1


# ------------------------------------------------------------------------------------------------ --sim
def sim_world(pk, seed, offsets_deg, sheet, rest=None):
    """The kit's simulated rig with the holder on the gripper, the program's joint map (the rig's true one, with
    random zero errors of up to offsets_deg), and a photo source that renders what the pen drew."""
    import mujoco
    from home.simrig import REST, SimRig
    import synth

    def scene(spec, rng, clear):
        K.add_pen_tool(spec, pk.h, 0)
        ob = spec.worldbody.add_body(name='object', pos=[-0.15, 0.25, 0.016])
        ob.explicitinertial = True
        ob.mass, ob.inertia = 0.02, [3e-6, 3e-6, 3e-6]
        ob.add_freejoint()
        ob.add_geom(type=mujoco.mjtGeom.mjGEOM_BOX, size=[0.015] * 3, rgba=[0.8, 0.2, 0.2, 1], mass=0.02)
        return dict(obj_xy=(-0.15, 0.25), dims=dict(height=0.03, width=0.03, length=0.03), shape='box', colour='red',
                    mu_grip=0.8, sticker_ok=lambda p: True)
    rig = SimRig(seed, scene=scene, servo='fitted', bus='raw_sync', rest=REST if rest is None else rest)
    rng = np.random.default_rng(1000 + seed)
    jm = copy.deepcopy(rig.truth)
    off = rng.uniform(-offsets_deg, offsets_deg, N_ARM) if offsets_deg else np.zeros(N_ARM)
    jm.zero_deg = (np.array(jm.zero_deg) + off).tolist()
    # where the sheet really lies: a small placement error (the owner tapes it to marks by eye)
    place = dict(dx=rng.normal(0, 0.0015), dy=rng.normal(0, 0.0015), rot_deg=rng.normal(0, 0.5))
    rec = []
    rig.on_step.append(lambda r: rec.append(r.d.qpos[:N_ARM].copy())
                       if int(round(r.d.time / r.m.opt.timestep)) % 5 == 0 else None)
    out_dir = tempfile.mkdtemp(prefix='pen_sim_')

    def to_sheet(xy):
        """A point in the robot frame -> where it is in the sheet's own (nominal) frame."""
        c = np.radians(place['rot_deg'])
        Rm = np.array([[np.cos(c), -np.sin(c)], [np.sin(c), np.cos(c)]])
        o = np.array([PL.NEAR_X + 0.105, 0.0])
        return (np.asarray(xy) - o - [place['dx'], place['dy']]) @ Rm + o

    def ink_strokes():
        strokes, cur = [], []
        for q in rec[info.get('rec_from', 0):info.get('rec_to')]:
            if pk.free_tip_z(q, model=True) <= 0:
                cur.append(to_sheet(pk.mark(q)))
            elif cur:
                strokes.append(np.array(cur))
                cur = []
        if cur:
            strokes.append(np.array(cur))
        return [PL.page_of(s) for s in strokes if len(s) > 1]

    def photo_source(what):
        import cv2
        strokes = ink_strokes()
        z = [pk.free_tip_z(q, model=True) for q in rec[info.get('rec_from', 0):info.get('rec_to'):10]]
        info.setdefault('photo_ink', []).append(dict(samples=len(rec), strokes=len(strokes),
                                                     min_free_tip_mm=round(1000 * min(z), 1) if z else None))
        img, _ = synth.photo(sheet, strokes, rng)
        n = len([f for f in os.listdir(out_dir) if f.endswith('.jpg')]) + 1
        p = os.path.join(out_dir, f'sim_photo{n}.jpg')
        cv2.imwrite(p, img, [cv2.IMWRITE_JPEG_QUALITY, 92])
        return p
    info = dict(seed=seed, offsets_deg=np.round(off, 3).tolist(), sheet_placement=place, photos=out_dir)

    def holder_in():                         # the model carries the holder from the start; ink counts from here
        info['rec_from'] = len(rec)

    def holder_out():                        # ... to here (the model keeps it on through the fold)
        info['rec_to'] = len(rec)

    def owner(prompt):
        """You, at the prompts: a touch-off step answered from the pen's true height (you see it touch)."""
        if prompt.startswith(TOUCH_TAG):
            return 't' if pk.free_tip_z(rig.d.qpos[:N_ARM], model=True) <= 0 else ''
        return ''
    info_hooks = dict(holder_in=holder_in, holder_out=holder_out, rec=rec, ask=owner)
    return rig, jm, photo_source, info, info_hooks


# ------------------------------------------------------------------------------------------------ main
def main(argv=None):
    try:
        return _main(argv)
    except KeyboardInterrupt:
        print('\nstopped by you (Ctrl-C) before the arm moved')
        return 1


def _main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_kit_args(ap, speed=1.0)
    ap.add_argument('--sheet', choices=['V', 'W'], default=None)
    ap.add_argument('--round', choices=['1', '2', 'both'], default='both')
    ap.add_argument('--measured', default=None, help='with --round 2: the round-1 measurement (json from measure.py)')
    ap.add_argument('--ruler-mm', type=float, default=100.0, help='what the printed 100 mm ruler measures')
    ap.add_argument('--no-touch-off', dest='touch_off', action='store_false',
                    help='skip the touch-off (the pen height as planned)')
    ap.add_argument('--sim', action='store_true', help='on the simulated arm (no hardware)')
    ap.add_argument('--sim-seed', type=int, default=1)
    ap.add_argument('--sim-offsets', type=float, default=0.0, help='--sim: joint zero errors up to this (deg)')
    a = ap.parse_args(argv)
    d = a.calib_dir
    if a.sim:
        d = a.calib_dir = tempfile.mkdtemp(prefix='pen_sim_calib_')
    h = K.load_holder(d, write=not a.check)
    holder_path = os.path.join(d, 'pen_holder.json')
    if a.check:
        return pen_check(a, d, holder_path)
    if not a.rest and a.sheet is None:
        raise SystemExit('say which sheet: --sheet V or --sheet W')
    rounds = [1, 2] if a.round == 'both' else [int(a.round)]
    if rounds == [2] and not a.measured:
        raise SystemExit('--round 2 needs --measured <the round-1 json from measure.py> (the sheet must not have moved)')
    kin = Kin()
    limits = None
    if not a.sim:
        miss = [m for m in missing_setup(a) if 'camera.json' not in m[0]]
        if miss:
            raise SystemExit('not ready:\n' + '\n'.join(f'  - missing {w}: {how}' for w, how in miss))
        jm = JointMap.load(os.path.join(d, 'joint_map.json'))
        from home import rimgrasp
        limits = rimgrasp.real_limits(jm, a.robot_id)
    pk = K.PenKin(h, limits)
    stamp = time.strftime('%Y%m%d_%H%M%S')
    run_dir = os.path.join(d, 'runs', f'{stamp}_pen_{a.sheet or "rest"}')
    log = dict(args=vars(a), t=time.strftime('%Y-%m-%d %H:%M:%S'), holder=json.load(open(holder_path))
               if os.path.exists(holder_path) else None, hold_squeeze_deg=HOLD_SQUEEZE_DEG)
    if a.sim:
        from home.simrig import REST
        rig, jm, photo_source, info, hooks = sim_world(pk, a.sim_seed, a.sim_offsets, a.sheet)
        log['sim'] = info
        os.makedirs(run_dir, exist_ok=True)
        print(f'simulation: seed {a.sim_seed}, joint zero errors {info["offsets_deg"]} deg, sheet placed '
              f'{1000 * info["sheet_placement"]["dx"]:.1f}, {1000 * info["sheet_placement"]["dy"]:.1f} mm, '
              f'{info["sheet_placement"]["rot_deg"]:.2f} deg off')
        q0 = jm.to_q(rig.arm.read())
        json.dump(dict(q=q0.tolist(), t=log['t']), open(os.path.join(d, 'rest_pose.json'), 'w'))
        opts = dict(speed=a.speed, execute=True, yes=True, run_dir=run_dir, ruler_mm=a.ruler_mm, sim=True,
                    on_holder_in=hooks['holder_in'], on_holder_out=hooks['holder_out'], touch_off=a.touch_off)
        try:
            session(rig.arm, rig.clock, jm, kin, pk, q0, a.sheet, rounds, opts, ask=hooks['ask'], log=log,
                    photo_source=photo_source, measured=a.measured)
        finally:
            json.dump(log, open(os.path.join(run_dir, 'run.json'), 'w'), indent=1,
                      default=lambda o: np.asarray(o).tolist())
            print(f'log: {run_dir}/run.json')
        return 0 if log.get('result') == 'done' else 1
    from home.auto import at_rest_pose, lock_arm, open_arm
    _lock = lock_arm(d)  # noqa: F841 (held until the program ends)
    if a.rest:
        return pen_rest(a, jm, kin, pk, d)
    arm = None
    os.makedirs(run_dir, exist_ok=True)
    try:
        arm = open_arm(a)
        q0 = jm.to_q(arm.read())
        if not at_rest_pose(kin, q0) or near_saved_rest(d, q0, 8.0) is False:
            raise SystemExit('the arm is not at rest (a run stopped it partway?): --rest --execute first')
        if a.execute:
            json.dump(dict(q=q0.tolist(), t=log['t']), open(os.path.join(d, 'rest_pose.json'), 'w'))
        opts = dict(speed=a.speed, execute=a.execute, yes=a.yes, run_dir=run_dir, ruler_mm=a.ruler_mm,
                    touch_off=a.touch_off)
        session(arm, Clock(), jm, kin, pk, q0, a.sheet, rounds, opts, log=log, measured=a.measured)
        if log.get('result') in ('done', 'cancelled', 'no_plan') and a.execute and a.backend == 'raw':
            arm.release()
            print('motors off')
        elif log.get('result') in ('stopped', 'stopped_check'):
            where = log.get('state', {}).get('holder')
            if where == 'in':
                print('The arm holds where it is (motors on, the holder gripped). Next: --rest --execute (it lifts '
                      'the pen, brings the holder to you, opens, and folds back).')
            elif where == 'going_in':
                print('The arm holds at the tool pose (motors on); the holder is not gripped: take it out if it is in '
                      'the jaws. Next: --rest --execute (it folds back).')
            elif where == 'out':
                print('The arm holds where it is (motors on, the jaws empty). Next: --rest --execute (it folds back).')
    finally:
        json.dump(log, open(os.path.join(run_dir, 'run.json'), 'w'), indent=1,
                  default=lambda o: np.asarray(o).tolist())
        print(f'log: {run_dir}/run.json')
        if arm is not None:
            arm.disconnect()
    return 0 if log.get('result') in ('done', 'dry_run') else 1


if __name__ == '__main__':
    sys.exit(main())
