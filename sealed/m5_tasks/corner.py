"""Corner: push a big box into the corner of an L-shaped fence and put a small box on top of it (milestone 5,
sealed task 4, far; written for the study, not learned from a video: SKILL is empty).

Set-up: a fixed L-shaped fence (a back wall roughly square to the arm's reach and a shorter side wall, on the
left or on the right) stands on the table. A big closed box stands in front of the corner, a few cm out from both
walls and turned by up to 25 deg. It is wider than the gripper opens (10.5-12 cm square), so it cannot be picked
up: it has to be pushed over the table. A small box (a cube the gripper can hold) stands elsewhere on the table.
The task: push the big box into the corner, flush against both walls, and put the small box on top of it.

Design choices (labelled): big box 10.5-12 cm square, 3.0-3.8 cm tall, 150-350 g, friction against the table
0.3-0.5 (cardboard; its friction is used for all of its contacts); in the corner its centre is 20-22.5 cm
from the base axis (azimuth -28 to +8 deg), the back wall faces the base within 12 deg; it starts 3-6 cm out from
each wall, turned 5-25 deg (either way). Walls 1 cm thick, 2.5-3 cm tall; the back wall is the box's width + 3 cm
long, the side wall as long as the box's width. Small box 3.0-3.6 cm, 15-40 g, friction 0.5-0.9, 12-21 cm from the base
axis, at least 3 cm from everything. The fixed RGB-D camera of the other tasks, with their calibration error. Only
finish() reads the simulator's object state, after the program has returned (and the arm has held still 0.5 s).
"""
from dataclasses import dataclass

import mujoco
import numpy as np

from .scene import add_cameras, base_spec
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'tipped', 'not_pushed', 'not_cornered', 'not_placed',
            'dropped', 'not_stacked', 'time_limit')
METRICS = ('back_gap_mm', 'side_gap_mm', 'box_turn_deg', 'small_on', 'small_off_mm', 'sim_time_s')
SETTLE = 0.3
SKILL = {}
ROI = (0.04, 0.40, -0.30, 0.22)
WALL_T = 0.010
FLUSH_TOL = 0.008                 # in the corner: both box corners along each wall within this of the wall (m)
TILT_MAX = 10.0                   # boxes upright within this (deg)
EDGE_MARGIN = 0.010               # the small box's centre at least this far inside the big box's top face (m)
REST_TOL = 0.004
STAND_S = 0.5
SIDE_L = 1.0                      # side wall length / box side


@dataclass
class CornerScene:
    S: float = 0.11               # big box side
    Hbig: float = 0.034
    big_mass: float = 0.25
    big_friction: float = 0.4
    final_xy: tuple = (0.21, -0.05)   # the big box's centre when it is flush in the corner
    e2_az: float = np.pi          # azimuth of e2: from the back wall towards the base
    side: float = 1.0             # +1: the side wall on the left of e2 (seen from the base), -1: on the right
    start_off: tuple = (0.04, 0.04)   # the box's start: centre offset (along e1, along e2) from final_xy
    start_turn: float = 0.2       # rad, the box's turn from lined up with the walls
    Hw: float = 0.028             # wall height
    c: float = 0.033              # small box side
    small_mass: float = 0.025
    small_friction: float = 0.7
    small_xy: tuple = (0.14, 0.10)
    small_yaw: float = 0.0
    big_rgba: tuple = (0.75, 0.60, 0.40, 1)
    small_rgba: tuple = (0.25, 0.55, 0.85, 1)
    wall_rgba: tuple = (0.92, 0.92, 0.90, 1)
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)

    # --- the corner frame (world, xy): C = the inner corner; e1 along the back wall, away from the side wall;
    # e2 along the side wall, away from the back wall (towards the base)
    def frame(self):
        e2 = np.array([np.cos(self.e2_az), np.sin(self.e2_az)])
        e1 = -self.side * np.array([-e2[1], e2[0]])
        C = np.asarray(self.final_xy) - self.S / 2 * (e1 + e2)
        return C, e1, e2

    def start_xy(self):
        C, e1, e2 = self.frame()
        return np.asarray(self.final_xy) + e1 * self.start_off[0] + e2 * self.start_off[1]

    def start_yaw(self):
        return float(np.arctan2(self.frame()[1][1], self.frame()[1][0]) + self.start_turn)

    def walls(self):
        """[(centre xy, half length along, half thickness, azimuth of its length)] for the back and side walls."""
        C, e1, e2 = self.frame()
        Lb, Ls = self.S + 0.03, SIDE_L * self.S
        back = (C + e1 * (Lb - WALL_T) / 2 - e2 * WALL_T / 2, (Lb + WALL_T) / 2, WALL_T / 2,
                float(np.arctan2(e1[1], e1[0])))
        side = (C + e2 * Ls / 2 - e1 * WALL_T / 2, Ls / 2, WALL_T / 2, float(np.arctan2(e2[1], e2[0])))
        return [back, side]

    def outline(self):
        """Every corner of the walls and of the box (start and final), for the scene checks."""
        pts = []
        for c, hl, ht, a in self.walls():
            u, v = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
            pts += [c + u * x + v * y for x in (-hl, hl) for y in (-ht, ht)]
        for xy, yaw in ((self.start_xy(), self.start_yaw()), (np.asarray(self.final_xy), self.start_yaw() - self.start_turn)):
            u, v = np.array([np.cos(yaw), np.sin(yaw)]), np.array([-np.sin(yaw), np.cos(yaw)])
            pts += [xy + u * x + v * y for x in (-self.S / 2, self.S / 2) for y in (-self.S / 2, self.S / 2)]
        return np.array(pts)


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    bigs = [(0.75, 0.60, 0.40, 1), (0.85, 0.35, 0.30, 1), (0.30, 0.60, 0.45, 1), (0.92, 0.92, 0.90, 1)]
    smalls = [(0.25, 0.55, 0.85, 1), (0.95, 0.80, 0.25, 1), (0.60, 0.40, 0.75, 1), (0.85, 0.20, 0.55, 1)]
    walls = [(0.92, 0.92, 0.90, 1), (0.45, 0.30, 0.20, 1), (0.55, 0.65, 0.55, 1)]
    for _ in range(5000):
        S = rng.uniform(0.105, 0.12)
        rf, af = rng.uniform(0.20, 0.225), np.radians(rng.uniform(-28, 8))
        fxy = rf * np.array([np.cos(af), np.sin(af)])
        s = CornerScene(S=S, Hbig=rng.uniform(0.030, 0.038), big_mass=rng.uniform(0.15, 0.35),
                        big_friction=rng.uniform(0.3, 0.5), final_xy=tuple(fxy),
                        e2_az=float(af + np.pi + np.radians(rng.uniform(-12, 12))), side=float(rng.choice([-1.0, 1.0])),
                        start_off=tuple(rng.uniform(0.03, 0.06, 2)),
                        start_turn=float(rng.choice([-1.0, 1.0]) * np.radians(rng.uniform(5, 25))),
                        Hw=rng.uniform(0.025, 0.030), c=rng.uniform(0.030, 0.036),
                        small_mass=rng.uniform(0.015, 0.04), small_friction=rng.uniform(0.5, 0.9),
                        small_yaw=float(rng.uniform(0, np.pi / 2)), big_rgba=bigs[int(rng.integers(4))],
                        small_rgba=smalls[int(rng.integers(4))], wall_rgba=walls[int(rng.integers(3))],
                        cam_pos=cp, cam_target=ct)
        if s.wall_rgba == s.big_rgba:          # never the box's own colour (same draws: scenes unchanged otherwise)
            s.wall_rgba = walls[(walls.index(s.wall_rgba) + 1) % len(walls)]
        pts = s.outline()
        if not (pts[:, 0].min() > ROI[0] + 0.02 and pts[:, 0].max() < ROI[1] - 0.01
                and pts[:, 1].min() > ROI[2] + 0.01 and pts[:, 1].max() < ROI[3] - 0.01):
            continue
        if np.linalg.norm(pts, axis=1).min() < 0.085:            # clear of the arm's base
            continue
        # the small box: within reach, 3 cm from the box (start and final), the walls and the pushing room
        for _k in range(50):
            rs, as_ = rng.uniform(0.12, 0.21), np.radians(rng.uniform(-70, 50))
            sxy = rs * np.array([np.cos(as_), np.sin(as_)])
            if not (ROI[0] + 0.04 < sxy[0] < ROI[1] - 0.04 and ROI[2] + 0.04 < sxy[1] < ROI[3] - 0.04):
                continue
            C, e1, e2 = s.frame()
            # everything the box sweeps (start to final) and the pusher's room: a box around both, 3 cm out
            ok = True
            for xy in (s.start_xy(), np.asarray(s.final_xy)):
                rel = sxy - xy
                d1, d2 = abs(rel @ e1), abs(rel @ e2)
                if max(d1, d2) < S / np.sqrt(2) * 1.05 + 0.03 + 0.03 + s.c / np.sqrt(2):
                    ok = False
            rel = sxy - C
            if -0.03 - s.c < rel @ e1 < S + 0.09 + s.c and -0.03 - s.c < rel @ e2 < S + 0.10:
                ok = False
            if ok:
                s.small_xy = tuple(sxy)
                return s
    raise RuntimeError('no scene')


def build(s: CornerScene):
    spec = base_spec(center=(0.18, -0.02, 0.04))
    spec.option.noslip_iterations = 5          # as sim/rack.py: no creep of a part pinched in the jaws
    wb = spec.worldbody
    for k, (c, hl, ht, a) in enumerate(s.walls()):
        w = wb.add_body(name=f'wall{k}', pos=[c[0], c[1], 0], quat=[np.cos(a / 2), 0, 0, np.sin(a / 2)])   # fixed
        w.add_geom(name=f'wall{k}', type=mujoco.mjtGeom.mjGEOM_BOX, size=[hl, ht, s.Hw / 2], pos=[0, 0, s.Hw / 2],
                   rgba=list(s.wall_rgba), group=1, condim=4, friction=[0.5, 0.005, 0.0001])
    xy, yaw = s.start_xy(), s.start_yaw()
    big = wb.add_body(name='big', pos=[xy[0], xy[1], 0.0002], quat=[np.cos(yaw / 2), 0, 0, np.sin(yaw / 2)])
    big.add_freejoint(name='big')
    big.explicitinertial = True
    m = s.big_mass
    big.mass = m
    big.ipos = [0, 0, s.Hbig / 2]
    big.inertia = [m * (s.S ** 2 + s.Hbig ** 2) / 12] * 2 + [m * s.S ** 2 / 6]
    big.add_geom(name='big', type=mujoco.mjtGeom.mjGEOM_BOX, size=[s.S / 2, s.S / 2, s.Hbig / 2],
                 pos=[0, 0, s.Hbig / 2], rgba=list(s.big_rgba), group=1, condim=4, priority=1,
                 friction=[s.big_friction, 0.005, 0.0001])        # priority: its friction for all its contacts
    sm = wb.add_body(name='small', pos=[s.small_xy[0], s.small_xy[1], 0.0002],
                     quat=[np.cos(s.small_yaw / 2), 0, 0, np.sin(s.small_yaw / 2)])
    sm.add_freejoint(name='small')
    sm.explicitinertial = True
    sm.mass = s.small_mass
    sm.ipos = [0, 0, s.c / 2]
    sm.inertia = [s.small_mass * s.c ** 2 / 6] * 3
    sm.add_geom(name='small', type=mujoco.mjtGeom.mjGEOM_BOX, size=[s.c / 2] * 3, pos=[0, 0, s.c / 2],
                rgba=list(s.small_rgba), group=1, condim=4, priority=2, friction=[s.small_friction, 0.005, 0.0001],
                solref=[0.004, 1], solimp=[0.95, 0.99, 0.001, 0.5, 2])
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.50, -0.42, 0.32), view_target=(0.18, -0.03, 0.03))
    return spec.compile()


# ---------------------------------------------------------------- scoring (simulator state, after the program)
def tilt_of(R):
    return float(np.degrees(np.arccos(np.clip(R[2, 2], -1, 1))))


def big_state(s, pb, Rb):
    """Gaps (m) of the big box to the back wall and to the side wall (the larger of the two box corners nearest each
    wall), and its turn from lined up (deg)."""
    C, e1, e2 = s.frame()
    corners = np.array([pb[:2] + Rb[:2, :2] @ np.array([x, y]) for x in (-s.S / 2, s.S / 2) for y in (-s.S / 2, s.S / 2)])
    a1 = np.sort((corners - C) @ e1)
    a2 = np.sort((corners - C) @ e2)
    yb = np.arctan2(Rb[1, 0], Rb[0, 0]) - np.arctan2(e1[1], e1[0])
    turn = float(np.degrees(abs((yb + np.pi / 4) % (np.pi / 2) - np.pi / 4)))
    return float(a2[1]), float(a1[1]), turn, float(a2[0]), float(a1[0])


def finish(rb, d, truth, s, log, result, recorder):
    """Success: the big box is in the corner (along each wall, both of its corners nearest the wall within 8 mm of
    it: flush within about 4 deg) and upright (within 10 deg), and the small box stands on its top (its underside
    within 4 mm of the top, its centre at least 1 cm inside the top face's edges, upright within 10 deg), after the
    arm has held still for 0.5 s. Failure labels: a label the program returned is kept; else tipped (the big box
    tilted more than 10 deg), not_pushed (the big box moved less than 1 cm), not_cornered (moved, but not flush in
    the corner), not_placed (the small box stands where it stood, within 2 cm), dropped (it is on the table
    elsewhere, or fell over), not_stacked (anywhere else: on the edge, leaning against the box...)."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)
    pb, Rb = truth('big')
    ps, Rs = truth('small')
    back, side, turn, back_min, side_min = big_state(s, pb, Rb)
    moved = float(np.linalg.norm(pb[:2] - s.start_xy()))
    sc = ps + Rs[:, 2] * s.c / 2                              # the small box's centre
    loc = Rb.T @ (sc - pb)
    s_tilt = tilt_of(Rs)
    bottom = sc[2] - s.c / 2
    small_on = (abs(loc[0]) < s.S / 2 - EDGE_MARGIN and abs(loc[1]) < s.S / 2 - EDGE_MARGIN
                and abs(bottom - (pb[2] + s.Hbig)) < REST_TOL and s_tilt < TILT_MAX)
    result.update(back_gap_mm=round(back * 1000, 1), side_gap_mm=round(side * 1000, 1), box_turn_deg=round(turn, 1),
                  big_moved_mm=round(moved * 1000, 1), big_tilt_deg=round(tilt_of(Rb), 1), small_on=bool(small_on),
                  small_off_mm=round(float(np.linalg.norm(loc[:2])) * 1000, 1), small_tilt_deg=round(s_tilt, 1),
                  big_final=np.round(pb, 4).tolist())
    if result['failure'] is None:
        on_table = sc[2] < s.c / 2 + 0.004 and s_tilt < TILT_MAX
        if tilt_of(Rb) > TILT_MAX:
            result['failure'] = 'tipped'
        elif moved < 0.01:
            result['failure'] = 'not_pushed'
        elif back > FLUSH_TOL or side > FLUSH_TOL:
            result['failure'] = 'not_cornered'
        elif small_on:
            result['success'] = True
        elif on_table and np.linalg.norm(sc[:2] - np.asarray(s.small_xy)) < 0.02:
            result['failure'] = 'not_placed'
        elif on_table or sc[2] < s.c / 2 + 0.004 or (s_tilt > 45 and sc[2] < s.c):
            result['failure'] = 'dropped'
        else:
            result['failure'] = 'not_stacked'
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
