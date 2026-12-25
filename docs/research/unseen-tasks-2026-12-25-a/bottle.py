"""Bottle: stand a fallen bottle up in its coaster (unseen task, not learned from a video: SKILL is empty).

Set-up: a small bottle (oil, sauce: a round body with a narrower neck and cap at one end) has fallen over and lies on
the table, pointing anywhere. A bottle coaster (a shallow round dish with a low wall, a little wider than the bottle)
stands farther out on the table. The task: pick the bottle up, turn it upright, neck up, and stand it inside the
coaster.

The coaster is a free, light body: a bottle set down on its wall or pushed against it moves it or ends up leaning.
Only finish() reads the simulator's object state.
"""
from dataclasses import dataclass

import mujoco
import numpy as np

from .scene import add_cameras, add_ring, base_spec
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'dropped', 'not_upright', 'upside_down', 'not_in_coaster',
            'coaster_moved', 'time_limit')
METRICS = ('tilt_deg', 'off_mm', 'play_mm', 'bottom_mm', 'coaster_shift_mm', 'sim_time_s')
SETTLE = 0.3
SKILL = {}
ROI = (0.04, 0.40, -0.30, 0.22)
STAND_S = 1.0
WALL = 0.004                      # coaster wall and floor thickness
TILT_MAX = 4.0                    # deg from vertical
REST_TOL = 0.0025                 # bottle's bottom from the coaster's floor (m)
MOVED_TOL = 0.020                 # coaster shoved (m)


@dataclass
class BottleScene:
    r: float = 0.019              # body radius
    body_l: float = 0.075         # body length
    neck_r: float = 0.009
    neck_l: float = 0.024         # neck and cap
    xy: tuple = (0.17, 0.05)      # middle of the bottle's length, on the table
    yaw: float = 0.0              # azimuth of the neck's direction
    mass: float = 0.06
    friction: float = 0.7
    coaster_in_r: float = 0.025   # inside radius of the coaster's wall
    coaster_h: float = 0.015      # height of its wall above the table
    coaster_xy: tuple = (0.28, -0.05)
    coaster_mass: float = 0.12
    rgba: tuple = (0.2, 0.45, 0.2, 1)
    cap_rgba: tuple = (0.9, 0.8, 0.2, 1)
    coaster_rgba: tuple = (0.6, 0.42, 0.25, 1)
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)

    @property
    def length(self):
        return self.body_l + self.neck_l


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    cols = [((0.20, 0.45, 0.20, 1), (0.90, 0.80, 0.20, 1)), ((0.75, 0.15, 0.10, 1), (0.95, 0.95, 0.92, 1)),
            ((0.45, 0.25, 0.10, 1), (0.15, 0.15, 0.15, 1)), ((0.85, 0.70, 0.25, 1), (0.20, 0.50, 0.25, 1))]
    coasters = [(0.60, 0.42, 0.25, 1), (0.80, 0.80, 0.82, 1), (0.25, 0.27, 0.35, 1)]
    for _ in range(5000):
        r = rng.uniform(0.017, 0.021)
        c1, c2 = cols[int(rng.integers(len(cols)))]
        rc, ac = rng.uniform(0.265, 0.295), np.radians(rng.uniform(-35, 25))
        rb, ab = rng.uniform(0.14, 0.20), np.radians(rng.uniform(-60, 50))
        s = BottleScene(r=r, body_l=rng.uniform(0.070, 0.080), neck_r=rng.uniform(0.0075, 0.0095),
                        neck_l=rng.uniform(0.020, 0.027), xy=(float(rb * np.cos(ab)), float(rb * np.sin(ab))),
                        yaw=float(rng.uniform(-np.pi, np.pi)), mass=rng.uniform(0.04, 0.10),
                        friction=rng.uniform(0.4, 0.9), coaster_in_r=r + rng.uniform(0.005, 0.007),
                        coaster_h=rng.uniform(0.013, 0.017), coaster_xy=(float(rc * np.cos(ac)), float(rc * np.sin(ac))),
                        coaster_mass=rng.uniform(0.08, 0.16), rgba=c1, cap_rgba=c2,
                        coaster_rgba=coasters[int(rng.integers(len(coasters)))], cam_pos=cp, cam_target=ct)
        a = np.array([np.cos(s.yaw), np.sin(s.yaw)])
        ends = np.array([np.asarray(s.xy) + k * a * s.length / 2 for k in (-1, 1)])
        if not (ends[:, 0].min() > ROI[0] + 0.03 and ends[:, 0].max() < ROI[1] - 0.03 and
                ends[:, 1].min() > ROI[2] + 0.04 and ends[:, 1].max() < ROI[3] - 0.03):
            continue
        t = np.linspace(-1, 1, 21)[:, None]
        line = np.asarray(s.xy) + t * a * s.length / 2
        if np.linalg.norm(line, axis=1).min() < 0.095 + r:                # clear of the arm's base
            continue
        if np.linalg.norm(line - np.asarray(s.coaster_xy), axis=1).min() < s.coaster_in_r + WALL + r + 0.035:
            continue
        return s
    raise RuntimeError('no scene')


def build(s: BottleScene):
    spec = base_spec(center=(0.19, -0.02, 0.04))
    spec.option.noslip_iterations = 5
    wb = spec.worldbody
    C = mujoco.mjtGeom.mjGEOM_CYLINDER
    # the bottle: body frame at the middle of its bottom, z along its axis towards the neck
    a = np.array([np.cos(s.yaw), np.sin(s.yaw)])
    p = np.asarray(s.xy) - a * s.length / 2
    q = np.zeros(4)
    mujoco.mju_mulQuat(q, np.array([np.cos(s.yaw / 2), 0, 0, np.sin(s.yaw / 2)]),
                       np.array([np.cos(np.pi / 4), 0, np.sin(np.pi / 4), 0]))
    b = wb.add_body(name='bottle', pos=[p[0], p[1], s.r + 0.0002], quat=q.tolist())
    b.add_freejoint(name='bottle')
    b.explicitinertial = True
    b.mass = s.mass
    b.ipos = [0, 0, 0.42 * s.length]
    ixx = s.mass * (3 * s.r ** 2 + s.length ** 2) / 12
    b.inertia = [ixx, ixx, s.mass * s.r ** 2 / 2]
    # condim 6 with a little rolling friction: it lies still, but a push rolls it
    kw = dict(type=C, group=1, condim=6, friction=[s.friction, 0.005, 0.0004], solref=[0.004, 1],
              solimp=[0.95, 0.99, 0.001, 0.5, 2])
    sh = 0.006                                        # the shoulder: a step of middling width
    cap = 0.010
    b.add_geom(name='body', size=[s.r, (s.body_l - sh) / 2], pos=[0, 0, (s.body_l - sh) / 2], rgba=list(s.rgba), **kw)
    b.add_geom(name='shoulder', size=[(s.r + s.neck_r) / 2, sh / 2], pos=[0, 0, s.body_l - sh / 2], rgba=list(s.rgba), **kw)
    b.add_geom(name='neck', size=[s.neck_r, (s.neck_l - cap) / 2], pos=[0, 0, s.body_l + (s.neck_l - cap) / 2],
               rgba=list(s.rgba), **kw)
    b.add_geom(name='cap', size=[s.neck_r + 0.001, cap / 2], pos=[0, 0, s.length - cap / 2], rgba=list(s.cap_rgba), **kw)

    ro = s.coaster_in_r + WALL
    co = wb.add_body(name='coaster', pos=[*s.coaster_xy, 0.0002])
    co.add_freejoint(name='coaster')
    co.explicitinertial = True
    co.mass = s.coaster_mass
    co.ipos = [0, 0, 0.005]
    co.inertia = [s.coaster_mass * ro ** 2 / 4] * 2 + [s.coaster_mass * ro ** 2 / 2]
    add_ring(co, 'coaster', ro / np.cos(np.pi / 28), s.coaster_h, WALL, n_seg=28, rgba=s.coaster_rgba, friction=0.6,
             group=1)
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.55, -0.42, 0.32), view_target=(0.19, -0.03, 0.03))
    return spec.compile()


# ---------------------------------------------------------------- scoring (simulator state, after the program)
def finish(rb, d, truth, s, log, result, recorder):
    """Success, STAND_S s after the program returned: the bottle stands neck up within 4 deg of vertical, its bottom on
    the coaster's floor (within 2.5 mm) and wholly inside the coaster's wall, and the coaster is within 20 mm of where
    it was. Failure labels in this order: the program's own label, upside_down, not_upright, not_in_coaster,
    coaster_moved."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)
    pb, Rb = truth('bottle')
    pc, Rc = truth('coaster')
    tilt = float(np.degrees(np.arccos(np.clip(Rb[2, 2], -1, 1))))
    q = Rc.T @ (pb - pc)
    off, play = float(np.hypot(q[0], q[1])), s.coaster_in_r - s.r
    dz = float(q[2] - WALL)
    shift = float(np.linalg.norm(pc[:2] - np.asarray(s.coaster_xy)))
    result.update(tilt_deg=round(tilt, 1), off_mm=round(off * 1000, 1), play_mm=round(play * 1000, 1),
                  bottom_mm=round(dz * 1000, 1), coaster_shift_mm=round(shift * 1000, 1),
                  bottle_final=np.round(pb, 4).tolist())
    if result['failure'] is None:
        if tilt > 180 - 15:
            result['failure'] = 'upside_down'
        elif tilt > TILT_MAX:
            result['failure'] = 'not_upright'
        elif abs(dz) > REST_TOL or off > play + 0.0015:
            result['failure'] = 'not_in_coaster'
        elif shift > MOVED_TOL:
            result['failure'] = 'coaster_moved'
        else:
            result['success'] = True
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
