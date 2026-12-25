"""Bottle: clear the cube off the coaster and stand the bottle that lies on the table upright on it (milestone 8,
sealed task 4, far; written for the study, not learned from a video: SKILL is empty).

Set-up: a round coaster is fixed to the table in front of the arm; a small cube sits in its middle. A bottle (a
round body with a narrower neck at one end) lies on its side on the table, pointing anywhere. The task: take the
cube off the coaster, then stand the bottle on the coaster, neck up.

New physical step (none of the study's twelve tasks has it): standing up a lying part. The bottle is picked up lying
and has to be turned by 90 deg about a horizontal axis before it is put down on its foot. (A plate in a rack is
also set on edge, but it is held with its face square to the gripper and only lowered; a cup that pours is tilted
and comes back upright.) With this arm the turn is a wrist pitch, from the gripper pointing down to pointing outwards,
so the bottle's neck must point away from the base when it is turned up.

Design choices (labelled): bottle body 2.6-3.2 cm across and 7.0-8.0 cm long, neck 1.3-1.7 cm across and 1.8-2.4
cm long, 30-60 g; it lies 13-20 cm from the base axis. Coaster (thick cork) 5.8-6.6 cm across, 8-10 mm tall, 24.3-26.2 cm
from the base axis: there the arm still reaches the cube with the gripper vertical and can pitch it outwards by
80-90 deg close to the table (a bottle let go with its foot's edge down, leaning by up to 10 deg, rocks upright). Cube 2.0-2.4 cm. The fixed RGB-D camera of
the other tasks, with their calibration error. Only finish() reads the simulator's object state, after the program
has returned.
"""
from dataclasses import dataclass

import mujoco
import numpy as np

from .scene import add_cameras, base_spec
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'not_moved', 'fallen', 'upside_down', 'off_coaster',
            'not_cleared', 'time_limit')
METRICS = ('bottle_tilt_deg', 'bottle_off_mm', 'bottle_z_mm', 'cube_off_mm', 'sim_time_s')
SETTLE = 0.3
SKILL = {}
ROI = (0.04, 0.40, -0.30, 0.22)
STAND_TILT = 8.0                  # standing: the bottle's axis within this of vertical (deg)
ON_TOL_XY = 0.012                 # the foot's centre within this of the coaster's centre (m)
ON_TOL_Z = 0.003                  # the foot within this of the coaster's top (m)
STAND_S = 1.0                     # s the arm holds still after the program before scoring


@dataclass
class BottleScene:
    body_r: float = 0.0145
    body_l: float = 0.075
    neck_r: float = 0.0075
    neck_l: float = 0.021
    bottle_xy: tuple = (0.14, 0.08)   # the middle of the body, on the table
    bottle_yaw: float = 0.0       # azimuth the neck points to
    bottle_mass: float = 0.045
    coaster_r: float = 0.031
    coaster_h: float = 0.009
    coaster_xy: tuple = (0.25, -0.03)
    cube: float = 0.022
    cube_off: tuple = (0.0, 0.0)  # the cube's centre from the coaster's centre
    cube_yaw: float = 0.0
    cube_mass: float = 0.016
    friction: float = 0.7         # bottle and cube friction
    bottle_rgba: tuple = (0.15, 0.50, 0.30, 1)
    neck_rgba: tuple = (0.20, 0.60, 0.38, 1)
    coaster_rgba: tuple = (0.90, 0.88, 0.82, 1)
    cube_rgba: tuple = (0.85, 0.25, 0.20, 1)
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)

    @property
    def length(self):
        return self.body_l + self.neck_l

    def ends(self):
        """(foot, mouth) xy of the lying bottle."""
        u = np.array([np.cos(self.bottle_yaw), np.sin(self.bottle_yaw)])
        c = np.asarray(self.bottle_xy)
        return c - u * self.body_l / 2, c + u * (self.body_l / 2 + self.neck_l)


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    bottles = [((0.15, 0.50, 0.30, 1), (0.22, 0.62, 0.40, 1)), ((0.45, 0.25, 0.12, 1), (0.60, 0.38, 0.20, 1)),
               ((0.20, 0.35, 0.75, 1), (0.92, 0.92, 0.92, 1)), ((0.90, 0.88, 0.84, 1), (0.80, 0.20, 0.18, 1))]
    coasters = [(0.62, 0.45, 0.28, 1), (0.15, 0.15, 0.17, 1), (0.85, 0.35, 0.25, 1), (0.55, 0.57, 0.60, 1)]
    cubes = [(0.95, 0.80, 0.20, 1), (0.30, 0.65, 0.85, 1), (0.93, 0.93, 0.90, 1), (0.70, 0.30, 0.65, 1)]
    for _ in range(5000):
        rc, ac = rng.uniform(0.243, 0.262), np.radians(rng.uniform(-35, 20))
        b = bottles[int(rng.integers(len(bottles)))]
        rb_, ab = rng.uniform(0.13, 0.20), np.radians(rng.uniform(-70, 55))
        ang, off = rng.uniform(0, 2 * np.pi), rng.uniform(0, 0.004)
        s = BottleScene(body_r=rng.uniform(0.013, 0.016), body_l=rng.uniform(0.070, 0.080),
                        neck_r=rng.uniform(0.0065, 0.0085), neck_l=rng.uniform(0.018, 0.024),
                        bottle_xy=(rb_ * np.cos(ab), rb_ * np.sin(ab)), bottle_yaw=float(rng.uniform(-np.pi, np.pi)),
                        bottle_mass=rng.uniform(0.030, 0.060), coaster_r=rng.uniform(0.029, 0.033),
                        coaster_h=rng.uniform(0.008, 0.010), coaster_xy=(rc * np.cos(ac), rc * np.sin(ac)),
                        cube=rng.uniform(0.020, 0.024), cube_off=(off * np.cos(ang), off * np.sin(ang)),
                        cube_yaw=float(rng.uniform(0, np.pi / 2)), cube_mass=rng.uniform(0.010, 0.025),
                        friction=rng.uniform(0.5, 0.9), bottle_rgba=b[0], neck_rgba=b[1],
                        coaster_rgba=coasters[int(rng.integers(len(coasters)))],
                        cube_rgba=cubes[int(rng.integers(len(cubes)))], cam_pos=cp, cam_target=ct)
        foot, mouth = s.ends()
        seg = np.linspace(foot, mouth, 15)
        if np.linalg.norm(seg, axis=1).min() < 0.10 or np.linalg.norm(seg, axis=1).max() > 0.26:
            continue
        if np.linalg.norm(seg - np.asarray(s.coaster_xy), axis=1).min() < s.coaster_r + s.body_r + 0.025:
            continue
        if not all(ROI[0] + 0.02 < p[0] < ROI[1] - 0.02 and ROI[2] + 0.03 < p[1] < ROI[3] - 0.03 for p in (foot, mouth)):
            continue
        return s
    raise RuntimeError('no scene')


def build(s: BottleScene):
    spec = base_spec(center=(0.18, -0.02, 0.05))
    spec.option.noslip_iterations = 5          # as sim/rack.py: no creep of a part pinched in the jaws
    wb = spec.worldbody
    cxy = np.asarray(s.coaster_xy)
    co = wb.add_body(name='coaster', pos=[cxy[0], cxy[1], 0.0])                   # fixed: no joint
    co.add_geom(name='coaster', type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[s.coaster_r, s.coaster_h / 2, 0],
                pos=[0, 0, s.coaster_h / 2], rgba=list(s.coaster_rgba), group=1, condim=4, friction=[0.7, 0.005, 0.0001])

    # the bottle: body frame at the middle of its foot, z along its axis towards the neck; it starts lying
    foot, _ = s.ends()
    cy, sy = np.cos(s.bottle_yaw), np.sin(s.bottle_yaw)
    ax = np.array([cy, sy, 0.0])
    x = np.array([0.0, 0.0, 1.0])
    q = np.zeros(4)
    mujoco.mju_mat2Quat(q, np.stack([x, np.cross(ax, x), ax], 1).ravel())
    bt = wb.add_body(name='bottle', pos=[foot[0], foot[1], s.body_r + 0.0002], quat=q.tolist())
    bt.add_freejoint(name='bottle')
    bt.explicitinertial = True
    M, L = s.bottle_mass, s.length
    bt.mass = M
    bt.ipos = [0, 0, 0.42 * L]
    ixx = M * (3 * s.body_r ** 2 + L ** 2) / 12
    bt.inertia = [ixx, ixx, M * s.body_r ** 2 / 2]
    kw = dict(type=mujoco.mjtGeom.mjGEOM_CYLINDER, group=1, condim=6, friction=[s.friction, 0.005, 0.0004],
              solref=[0.004, 1], solimp=[0.95, 0.99, 0.001, 0.5, 2])
    bt.add_geom(name='bottle_body', size=[s.body_r, s.body_l / 2, 0], pos=[0, 0, s.body_l / 2], rgba=list(s.bottle_rgba), **kw)
    bt.add_geom(name='bottle_neck', size=[s.neck_r, s.neck_l / 2, 0], pos=[0, 0, s.body_l + s.neck_l / 2],
                rgba=list(s.neck_rgba), **kw)

    cb = wb.add_body(name='cube', pos=[cxy[0] + s.cube_off[0], cxy[1] + s.cube_off[1], s.coaster_h + 0.0002],
                     quat=[np.cos(s.cube_yaw / 2), 0, 0, np.sin(s.cube_yaw / 2)])
    cb.add_freejoint(name='cube')
    cb.explicitinertial = True
    cb.mass = s.cube_mass
    cb.ipos = [0, 0, s.cube / 2]
    cb.inertia = [s.cube_mass * s.cube ** 2 / 6] * 3
    cb.add_geom(name='cube', type=mujoco.mjtGeom.mjGEOM_BOX, size=[s.cube / 2] * 3, pos=[0, 0, s.cube / 2],
                rgba=list(s.cube_rgba), group=1, condim=4, friction=[s.friction, 0.005, 0.0001], solref=[0.004, 1],
                solimp=[0.95, 0.99, 0.001, 0.5, 2])
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.46, -0.46, 0.30), view_target=(0.18, -0.02, 0.04))
    return spec.compile()


# ---------------------------------------------------------------- scoring (simulator state, after the program)
def finish(rb, d, truth, s, log, result, recorder):
    """Success: the bottle stands on the coaster, neck up (its axis within 8 deg of vertical, its foot within 3 mm of
    the coaster's top and centred within 12 mm of the coaster's centre), and the cube is off the coaster, after the
    arm has held still for 1 s. Failure labels: a label the program returned is kept; else, in this order, not_moved
    (the bottle still lies within 3 cm of where it lay), upside_down (it stands on its neck, within 15 deg),
    fallen (it does not stand: more than 15 deg from vertical), off_coaster (it stands, but not on the coaster,
    not centred, or leaning by 8-15 deg), not_cleared (the cube still rests on the coaster)."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)
    pb, Rb = truth('bottle')
    pc, Rc = truth('cube')
    up = float(Rb[2, 2])                                                    # +1: standing, neck up
    tilt = float(np.degrees(np.arccos(np.clip(up, -1, 1))))
    cxy = np.asarray(s.coaster_xy)
    off = float(np.linalg.norm(pb[:2] - cxy))
    z = float(pb[2] - s.coaster_h)
    mid = pb + Rb[:, 2] * s.body_l / 2
    moved = float(np.linalg.norm(mid[:2] - np.asarray(s.bottle_xy)))
    cube_c = pc + Rc[:, 2] * s.cube / 2
    cube_off = float(np.linalg.norm(cube_c[:2] - cxy))
    result.update(bottle_tilt_deg=round(tilt, 1), bottle_off_mm=round(off * 1000, 1), bottle_z_mm=round(z * 1000, 1),
                  cube_off_mm=round(cube_off * 1000, 1), bottle_moved_mm=round(moved * 1000, 1),
                  bottle_final=np.round(mid, 4).tolist())
    if result['failure'] is None:
        if 75 < tilt < 105 and moved < 0.03 and mid[2] < s.body_r + 0.004:
            result['failure'] = 'not_moved'
        elif tilt > 165:
            result['failure'] = 'upside_down'
        elif tilt > 15:
            result['failure'] = 'fallen'
        elif off > ON_TOL_XY or abs(z) > ON_TOL_Z or tilt > STAND_TILT:
            result['failure'] = 'off_coaster'
        elif cube_off < s.coaster_r + s.cube / 2 and cube_c[2] > s.cube / 2 + 0.002:
            result['failure'] = 'not_cleared'
        else:
            result['success'] = True
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
