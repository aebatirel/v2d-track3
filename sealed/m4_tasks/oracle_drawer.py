"""Feasibility oracle for drawer.py: reads the true poses (run_trials4.py --oracle only, never a model's program)
and uses the kit's actions2 skills: grasp the knob, pull the drawer out (short of its end stop), let go; pick the
marker, turn it across the drawer, put it on the drawer's floor in the part that is out; grasp the knob again and
push the drawer in. It only shows that the task is within this arm's and gripper's reach."""
import numpy as np

from actions2 import *

from sim.drawer import PANEL_T          # the oracle may use the task module's geometry

PULL_SHORT = 0.006       # stop this far before the end stop
GRIP_AT = 0.6            # grip the knob this far along it from the panel (fraction of its length)
CLOSE_TO = 0.001         # push the drawer in to this opening (m)
MOVING_ROOM = 0.03       # marker's side to the end the moving jaw faces (m)


def drawer_q(truth, s):
    pc, Rc = truth('cabinet')
    pd, _ = truth('drawer')
    return float(Rc[:, 0] @ (pd - pc))


def knob_point(truth, s):
    pd, Rd = truth('drawer')
    return pd + Rd @ np.array([0.0005 + PANEL_T + GRIP_AT * s.knob_l, 0.0, s.height / 2]), Rd


def move_drawer(r, truth, s, q_to, tag):
    """Grasp the knob and slide the drawer to opening q_to; let go and fold away."""
    def find(attempt):
        k, Rd = knob_point(truth, s)
        n = Rd[:, 0]
        dq = q_to - drawer_q(truth, s)
        yaw = float(np.arctan2(Rd[1, 1], Rd[0, 1]))               # closing axis along the panel
        # 'top' = the cabinet's top: the pre-grasp pose (pads 8 mm above 'top') is clear of the cabinet
        return plan_grasp(r, k[:2], 2 * s.knob_r, s.height + 0.005, z=k[2], floor=k[2] - s.knob_r, ref=k,
                          az=[yaw, yaw + np.pi], later=[pose(k + n * dq)], first_ok=False)

    with step(r, tag) as sp:
        held, why = pick(r, find, retries=2, tag=tag, lift=0.0, track_max=None)
        if held is None:
            return sp.fail(why)
        k, Rd = knob_point(truth, s)
        dq = q_to - drawer_q(truth, s)
        move_object(r, held, held.where(r) + Rd[:, 0] * dq, speed=0.04)
        r.hold(0.2)
        sp.note(q_after=round(drawer_q(truth, s) * 1000, 1))
        let_go(r, held, open_to=held.plan.gap_open, up=0.03)
    return None


def place_marker(r, truth, s, q_open, extra_turn=0.0, where=None):
    """Pick the marker and lower it onto the drawer's floor, lying across the drawer (turned by extra_turn more),
    in the part that is out. where: a drawer-frame (x, y, z above the floor) to aim at instead. Returns a failure
    label or None."""
    st = {}

    def find(attempt):
        pm, Rm = truth('marker')
        ax = Rm[:, 0]
        a_m = float(np.arctan2(ax[1], ax[0]))
        pd, Rd = truth('drawer')
        (x0, x1), hw, z_floor, z_wall = s.inner()
        target = pd + Rd @ np.array([-q_open / 2, 0.0, z_floor + 0.002])
        a_t = float(np.arctan2(Rd[1, 1], Rd[0, 1]))                # across the drawer
        turn = wrap(a_t - a_m)
        if turn > np.pi / 2:
            turn -= np.pi
        if turn < -np.pi / 2:
            turn += np.pi
        turn += extra_turn
        st.update(turn=turn)
        return plan_grasp(r, pm[:2], s.marker_d, s.marker_d, ref=np.r_[pm[:2], 0.0],
                          az=[a_m + np.pi / 2, a_m - np.pi / 2],
                          later=[pose(target + [0, 0, 0.03], turn), pose(target, turn)], first_ok=False)

    with step(r, 'pick marker') as sp:
        held, why = pick(r, find, retries=2, tag='marker', set_down=0.002)
        if held is None:
            return sp.fail(why)
    with step(r, 'into the drawer') as sp:
        # where along the drawer: the moving jaw (which opens to let go) needs more room than the fixed pad, so the
        # marker goes MOVING_ROOM from whichever end (the panel or the cabinet's front edge) the moving jaw faces
        pd, Rd = truth('drawer')
        (x0, x1), hw, z_floor, z_wall = s.inner()
        closing = held.R(st['turn'])[:, 0]
        toward_panel = closing @ Rd[:, 0] > 0
        room = s.marker_d / 2 + MOVING_ROOM
        c = -room if toward_panel else -q_open + room
        target = pd + Rd @ (np.array([c, 0.0, z_floor + 0.002]) if where is None else
                            np.asarray(where) + [0, 0, z_floor])
        sp.note(c_mm=round(c * 1000, 1), toward_panel=bool(toward_panel))
        pc, _ = truth('cabinet')
        clear = [(pc[:2], 0.2, s.height)]
        carry(r, held, target + [0, 0, 0.012], turn=st['turn'], clear=clear, margin=0.012)
        if not check_holding(r, held)['ok']:
            return sp.fail('dropped')
        lower(r, held, target, speed=0.02)
        r.hold(0.2)
        let_go(r, held, open_to=s.marker_d + 0.006, up=0.055)      # pads clear of the panel before going home
    return None


def run(r, sk, truth=None, scene=None):
    s = scene
    fail = move_drawer(r, truth, s, s.travel - PULL_SHORT, 'open')
    if fail:
        return fail
    fail = place_marker(r, truth, s, drawer_q(truth, s))
    if fail:
        return fail
    return move_drawer(r, truth, s, CLOSE_TO, 'close')
