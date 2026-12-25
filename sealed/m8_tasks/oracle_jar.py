"""Feasibility oracle for jar.py: reads the true poses (run_trials4.py --oracle only, never a model's program) and
uses the kit's actions2 skills: grasp the cup of beads, tilt it over the jar with the lip pivoting about a point
above the jar (the plan of the kit's programs/v2/pour.py with a plain tilt profile), put the cup back where it
stood; grasp the lid by its knob and set it onto the jar, correcting with the lid's true place in the jaws. It only
shows that the task is within this arm's and gripper's reach."""
import numpy as np

from actions2 import *
from programs.v2.pour import FLOW_START, plan_pour      # the kit's pour plan (lip pivot, 5-axis arm plane)

from sim.lid import LID_T as LID_TOP, SKIRT_H

LIFT = 0.025             # cup bottom this far above the table while carried
LIP_OUT, LIP_CLEAR = 0.6, 0.022   # the lip: this far beyond the jar's centre (in jar radii), this far above its rim
T_POUR = 10.5             # s, the tilt up, hold and back
HOVER = 0.006            # the lid's skirt this far above the rim before the final descent


def tilt_profile(u):
    """Fraction of the peak tilt over the pour's phase u: up by 0.38, hold to 0.72, back by 0.95."""
    return float(np.interp(u, [0, 0.05, 0.22, 0.38, 0.72, 0.95, 1], [0, 0.0, 0.5, 1.0, 1.0, 0.0, 0.0]))


def pour_beads(r, truth, s, peak_deg=None, lip_out=LIP_OUT):
    """peak_deg (tilt no further than this) and lip_out (another place for the lip): for scorer checks only."""
    s_grid = np.linspace(0, 1, 101)
    st = {}

    def find(attempt):
        pc, _ = truth('cup')
        pj, _ = truth('jar')
        c, ct = pc[:2], pj[:2]
        L1 = np.r_[ct + lip_out * s.jar_r * radial(ct), s.jar_h + LIP_CLEAR]
        L0 = np.r_[c - s.cup_r * radial(c), s.cup_h + LIFT]
        best = None
        for sc in ((1, -1) if attempt % 2 == 0 else (-1, 1)):
            for deg in ((100, 98, 96, 94, 92) if peak_deg is None else (peak_deg,)):
                theta = lambda u, pk=np.radians(deg): pk * tilt_profile(u)

                def check(plan, sc=sc, theta=theta):
                    lip_local = plan.ref_local + [0, sc * s.cup_r, s.cup_h]
                    qh = plan.q_at.copy()
                    qh[5] = r.jaw(2 * s.cup_r)
                    _, wp, wr = plan_pour(r, qh, sc, lip_local, L0, L1, theta, s_grid, s.jar_h, s.cup_h, ct, s.jar_r)
                    return wp < 0.004 and wr < 0.06, wp * 100 + wr

                plan = plan_grasp(r, c, 2 * s.cup_r, s.cup_h, az=np.arctan2(c[1], c[0]) + sc * np.pi / 2, check=check,
                                  roll_weight=0.0)
                plan.info.update(sc=sc, deg=deg, theta=theta, L1=L1, c=c, ct=ct)
                if best is None or plan.cost < best.cost:
                    best = plan
                if plan.ok:
                    break
            if best.ok:
                break
        r.log('pour_plan', ok=best.ok, deg=best.info['deg'], side=best.info['sc'])
        return best

    with step(r, 'pick cup') as sp:
        held, why = pick(r, find, retries=1, tag='cup', set_down=0.002, back_up=0.04)
        if held is None:
            return sp.fail(why)
    with step(r, 'pour') as sp:
        i = held.plan.info
        sc, theta, L1, ct = i['sc'], i['theta'], i['L1'], i['ct']
        home_xy = held.where(r)[:2]
        lip_local = held.ref_local + [0, sc * s.cup_r, s.cup_h]
        move_object(r, held, np.r_[home_xy, LIFT], T=0.6)
        L0 = r.tcp() + held.R() @ lip_local
        plan, wp, wr = plan_pour(r, r.q, sc, lip_local, L0, L1, theta, s_grid, s.jar_h, s.cup_h, ct, s.jar_r)
        S, TCP = np.array([p[0] for p in plan]), np.array([p[1] for p in plan])
        PSI, TH = np.array([p[2] for p in plan]), np.array([p[3] for p in plan])
        step_len = np.r_[0.0, np.linalg.norm(np.diff(TCP, axis=0), axis=1)]
        dt = np.maximum(np.r_[0.0, np.diff(S)] * T_POUR, np.where(TH < FLOW_START, step_len / 0.12, 0.0))
        tau, T = np.cumsum(dt) / dt.sum(), float(dt.sum())
        w = lambda u: np.interp(u, tau, S)
        _, worst = r.follow(lambda u: np.array([np.interp(w(u), S, TCP[:, k]) for k in range(3)]),
                            lambda u: tilt_R(np.interp(w(u), S, PSI), np.interp(w(u), S, TH), sc), T, w_rot=0.5)
        sp.note(T=round(T, 2), worst_mm=round(worst * 1000, 1))
        move_object(r, held, np.r_[home_xy, LIFT], T=0.8)
        lower(r, held, np.r_[home_xy, 0.002], T=0.8, settle=0.0)
        r.hold(0.2)
        let_go(r, held, to=np.r_[r.tcp()[:2], s.cup_h + PAD_HALF_H + 0.02], home=False)
    return None


def cover(r, truth, s, target_xy=None):
    """The lid onto the jar (or at target_xy: for scorer checks only)."""
    def goal():
        pj, _ = truth('jar')
        return np.r_[pj[:2] if target_xy is None else np.asarray(target_xy, float)[:2], pj[2] + s.jar_h]

    def find(attempt):
        pl, Rl = truth('lid')
        top = pl[2] + LID_TOP + s.knob_h
        g = goal()
        plan = plan_grasp(r, pl[:2], 2 * s.knob_r, top, floor=pl[2] + LID_TOP, ref=pl,
                          later=[pose(g + [0, 0, SKIRT_H + HOVER], loose=True, tol=0.004), pose(g, loose=True)],
                          first_ok=False, flip=attempt % 2 == 1)
        if plan.ok:                                             # come in from above
            ok, q = r.reach(np.r_[plan.above[:2], 0.085], plan.R, plan.q_pre, loose=True)
            if ok:
                r.move_joints(q, 1.3, jaw=r.jaw(plan.gap_open))
        return plan

    with step(r, 'pick lid') as sp:
        held, why = pick(r, find, retries=2, tag='lid')
        if held is None:
            return sp.fail(why)
    with step(r, 'lid on jar') as sp:
        g = goal()
        up = g + [0, 0, SKIRT_H + HOVER]
        now = held.where(r)
        move_object(r, held, np.r_[now[:2], up[2]], T=0.8, w_rot=0.08)
        move_object(r, held, up, w_rot=0.08)
        if not check_holding(r, held)['ok']:
            return sp.fail('dropped')
        r.hold(0.3)
        pl, _ = truth('lid')
        err = pl[:2] - held.where(r)[:2]                        # the lid's true place in the jaws (the oracle's privilege)
        move_object(r, held, np.r_[g[:2] - err, up[2]], T=0.6, w_rot=0.08)
        r.hold(0.2)
        sp.note(err_mm=np.round(err * 1000, 1))
        move_object(r, held, np.r_[g[:2] - err, g[2] + 0.0005], T=1.0, w_rot=0.08)
        r.hold(0.3)
        let_go(r, held, relax=False, up=0.03)
    return None




def run(r, sk, truth=None, scene=None):
    s = scene
    return pour_beads(r, truth, s) or cover(r, truth, s)
