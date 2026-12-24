"""Feasibility oracle for stove.py: reads the true poses (run_trials4.py --oracle only, never a model's program)
and uses the kit's actions2 skills: pick the pot, carry it onto the burner (over the knob), let go; grasp the
knob's grip bar from above and turn the gripper about the knob's axis until the pointer faces the mark; let go.
It only shows that the task is within this arm's and gripper's reach."""
import numpy as np

from actions2 import *

from sim.stove import BURNER_H, SKIRT_H        # the oracle may use the task module's geometry

HOVER = 0.012            # the pot's bottom this far above the burner before the final descent
SEAT = 0.001             # ... and this far above it when the jaw opens


def stove_frame(truth):
    p, R = truth('stove')
    return p, R, float(np.arctan2(R[1, 0], R[0, 0]))


def knob_state(truth, s):
    """(axis xy, the knob's angle from OFF (rad, CCW), the grip bar's world azimuth)."""
    pk, Rk = truth('knob')
    _, _, ys = stove_frame(truth)
    yk = float(np.arctan2(Rk[1, 0], Rk[0, 0]))
    return pk[:2], float(wrap(yk - ys - np.pi)), yk


def via_above(r, plan, z=0.075):
    """Come in from above: go first to the pre-grasp's xy at TCP height z (if reachable), so the joint-space move
    from the folded arm does not sweep low over the stove and the pot."""
    if not plan.ok:
        return
    p = np.r_[plan.above[:2], max(z, plan.above[2])]
    ok, q = r.reach(p, plan.R, plan.q_pre)
    if ok:
        r.move_joints(q, 1.4, jaw=r.jaw(plan.gap_open))


def place_pot(r, truth, s, target_xy=None):
    """Pick the pot and put it down with its bottom centre at target_xy (default: the burner's centre)."""
    st = {}

    def find(attempt):
        pp, _ = truth('pot')
        bc = s.burner_world() if target_xy is None else np.r_[target_xy, s.H + BURNER_H]
        target = np.r_[bc[:2], bc[2] + SEAT]
        st.update(target=target)
        plan = plan_grasp(r, pp[:2], 2 * s.pot_r, pp[2] + s.pot_h, floor=pp[2], ref=pp,
                          later=[pose(target + [0, 0, HOVER + 0.02]), pose(target)], first_ok=False,
                          flip=attempt % 2 == 1)
        via_above(r, plan)
        return plan

    with step(r, 'pick pot') as sp:
        held, why = pick(r, find, retries=2, tag='pot', set_down=0.002)
        if held is None:
            return sp.fail(why)
    with step(r, 'pot onto burner') as sp:
        target = st['target']
        kxy, _, _ = knob_state(truth, s)
        clear = [(kxy, s.knob_r + s.pot_r + 0.015, s.H + SKIRT_H + s.bar_h),
                 (s.to_world((s.D / 2, 0.0)), np.hypot(s.D, s.W) / 2 + s.pot_r, s.H + BURNER_H)]
        carry(r, held, target + [0, 0, HOVER], clear=clear, margin=0.012)
        if not check_holding(r, held)['ok']:
            return sp.fail('dropped')
        lower(r, held, target, speed=0.02)
        r.hold(0.2)
        let_go(r, held, relax=True, up=0.04)
    return None


def turn_knob(r, truth, s, target=None, tag='turn knob'):
    """Grasp the grip bar and turn the knob to `target` (rad from OFF; default: the mark)."""
    target = s.target if target is None else target
    st = {}

    def find(attempt):
        kxy, th, yk = knob_state(truth, s)
        dth = float(target - th)                     # within the end stops: never the long way round
        z0 = s.H + SKIRT_H
        ref = np.r_[kxy, z0]
        st.update(dth=dth, ref=ref)
        az = [yk + np.pi / 2, yk - np.pi / 2]
        if attempt % 2 == 1:
            az = az[::-1]
        plan = plan_grasp(r, kxy, s.bar_t, z0 + s.bar_h, floor=z0, ref=ref, az=az,
                          later=[pose(ref, turn=dth / 2), pose(ref, turn=dth)], first_ok=False, open_extra=0.012)
        via_above(r, plan)
        return plan

    with step(r, tag) as sp:
        held, why = pick(r, find, retries=2, tag='knob', lift=0.0, track_max=None)
        if held is None:
            return sp.fail(why)
        dth = st['dth']
        move_object(r, held, st['ref'], turn=dth, T=max(1.5, abs(dth) / np.radians(60)))
        r.hold(0.3)
        for _ in range(2):                           # correct with the knob's true angle (the oracle's privilege)
            _, th, _ = knob_state(truth, s)
            err = float(target - th)
            if abs(err) < np.radians(2):
                break
            move_object(r, held, st['ref'], turn=held.turn + err, T=0.8)
            r.hold(0.3)
        _, th, _ = knob_state(truth, s)
        sp.note(knob_deg=round(np.degrees(th), 1), target_deg=round(np.degrees(target), 1))
        let_go(r, held, open_to=s.bar_t + 0.025, up=0.03)
    return None


def run(r, sk, truth=None, scene=None):
    s = scene
    fail = place_pot(r, truth, s)
    if fail:
        return fail
    return turn_knob(r, truth, s)
