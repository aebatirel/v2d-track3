"""Feasibility oracle for sorter.py: reads the true poses (run_trials4.py --oracle only, never a model's program)
and uses the kit's actions2 skills: for each piece, grasp it high, carry it over its hole (the cube turned to line
up with the square hole), correct the position and turn with the piece's true pose in the jaws, lower it part of
the way into the hole and let go. It only shows that the task is within this arm's and gripper's reach."""
import numpy as np

from actions2 import *

GRIP_ABOVE = 0.014       # the pads' bottom this far above the piece's bottom
HOVER = 0.008            # the piece's bottom this far above the lid before going down
INSERT = 0.009           # ... and this far below the lid's top when the jaw opens


def hole_xy(truth, s, which):
    pb, Rb = truth('sorter')
    xr, xs = s.hole_centres()
    x = xr if which == 'cyl' else xs
    return (pb + Rb @ np.array([x, 0.0, 0.0]))[:2], float(np.arctan2(Rb[1, 0], Rb[0, 0]))


def fold90(a):
    """Angle folded to [-pi/4, pi/4) (a square's symmetry)."""
    return (a + np.pi / 4) % (np.pi / 2) - np.pi / 4


def via_above(r, plan, z=0.088):
    """Come in from above: go first to the pre-grasp's xy at TCP height z (if reachable), so the joint-space
    move from the folded arm does not sweep low over the box."""
    if not plan.ok:
        return
    p = np.r_[plan.above[:2], max(z, plan.above[2])]
    ok, q = r.reach(p, plan.R, plan.q_pre)
    if ok:
        r.move_joints(q, 1.4, jaw=r.jaw(plan.gap_open))


def insert(r, truth, s, name, hole=None, extra_turn=0.0):
    """Pick piece `name` ('cyl' or 'cube') and put it into hole `hole` (default: its own), turned extra_turn (rad)
    away from lined up. Returns a failure label or None."""
    hole = hole or name
    width = s.cyl_d if name == 'cyl' else s.cube
    h = s.cyl_h if name == 'cyl' else s.cube
    st = {}

    def find(attempt):
        P, R = truth(name)
        yaw = float(np.arctan2(R[1, 0], R[0, 0]))
        hxy, byaw = hole_xy(truth, s, hole)
        turn = (0.0 if name == 'cyl' else fold90(byaw - yaw)) + extra_turn
        top = np.r_[hxy, s.box_h]
        st.update(top=top, turn=turn)
        az = None if name == 'cyl' else [yaw + k * np.pi / 2 for k in range(4)]
        plan = plan_grasp(r, P[:2], width, h, z=GRIP_ABOVE + PAD_HALF_H, ref=P, az=az,
                          later=[pose(top + [0, 0, HOVER], turn), pose(top - [0, 0, INSERT], turn)],
                          first_ok=False, flip=attempt % 2 == 1, open_extra=0.012)
        via_above(r, plan)
        return plan

    with step(r, f'pick {name}') as sp:
        held, why = pick(r, find, retries=2, tag=name, set_down=0.002)
        if held is None:
            return sp.fail(why)
    with step(r, f'insert {name}') as sp:
        top, turn = st['top'], st['turn']
        pb, _ = truth('sorter')
        L, W = s.outer()
        carry(r, held, top + [0, 0, HOVER], turn=turn, clear=[(pb[:2], np.hypot(L, W) / 2 + 0.03, s.box_h)],
              margin=HOVER)
        if not check_holding(r, held)['ok']:
            return sp.fail('dropped')
        r.hold(0.3)
        # correct with the piece's true pose in the jaws (the oracle's privilege)
        for _ in range(2):
            P, R = truth(name)
            hxy, byaw = hole_xy(truth, s, hole)
            top = np.r_[hxy, s.box_h]
            err = P[:2] - held.where(r)[:2]
            dturn = 0.0 if name == 'cyl' else fold90(byaw - float(np.arctan2(R[1, 0], R[0, 0])) + extra_turn)
            move_object(r, held, np.r_[top[:2] - err, top[2] + HOVER], turn=held.turn + dturn, T=0.6)
            r.hold(0.3)
        sp.note(err_mm=np.round(err * 1000, 1), dturn_deg=round(np.degrees(dturn), 1))
        lower(r, held, np.r_[top[:2] - err, top[2] - INSERT], speed=0.02)
        r.hold(0.2)
        let_go(r, held, open_to=width + 0.008, up=0.03)
    return None


def run(r, sk, truth=None, scene=None):
    s = scene
    for name in ('cyl', 'cube'):
        fail = insert(r, truth, s, name)
        if fail:
            return fail
    return None
