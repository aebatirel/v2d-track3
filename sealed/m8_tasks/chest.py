"""Chest: open the hinged lid of a small chest, put the block into it and shut the lid (milestone 8, sealed task 3,
far; written for the study, not learned from a video: SKILL is empty).

Set-up: a small chest is fixed to the table, its front towards the arm. Its lid is hinged along the back edge of
the chest's top and is shut; a ball knob on a short stem stands on the lid near its front edge. The hinge is stiff:
the lid stays at whatever angle it is left at. A small cube lies on the table beside the chest. The task: swing the
lid open, put the cube into the chest, swing the lid shut.

New physical step (none of the study's twelve tasks has it): turning a part about a horizontal hinge. The lid
cannot be lifted off; the knob has to be led along an arc about the hinge line, and back.

The articulation: the lid is a child body of the chest on a hinge (0 = shut, end stop at 110 deg; dry friction
larger than the lid's weight, damping), so chest and lid never touch each other; the cube touches both. The knob is
a ball with little torsional friction (a rounded, hard knob touches the pads in a small patch), so it can turn
between the pads while the lid swings.

Design choices (labelled): chest 5.8-6.6 cm deep, 8.0-9.2 cm wide, 3.6-4.2 cm tall without the lid, 4 mm walls; lid
4 mm thick, 25-45 g; ball 15-18 mm across, its centre 1.4-1.55 cm above the lid, 1 cm in from the lid's front edge;
cube 2.0-2.4 cm, 10-25 g. The chest's front is 11.5-13.5 cm from the base axis, facing it within 8 deg. The fixed
RGB-D camera of the other tasks, with their calibration error. Only finish() reads the simulator's object state,
after the program has returned.
"""
from dataclasses import dataclass

import mujoco
import numpy as np

from .scene import add_cameras, base_spec
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'not_placed', 'dropped', 'not_inside', 'not_closed',
            'time_limit')
METRICS = ('block_in', 'lid_deg', 'sim_time_s')
SETTLE = 0.3
SKILL = {}
ROI = (0.04, 0.40, -0.30, 0.22)
WALL = 0.004                      # chest walls and floor
LID_T = 0.004                     # lid thickness
OVER = 0.003                      # the lid overhangs the chest's front and sides by this
KNOB_IN = 0.010                   # knob axis this far in from the lid's front edge
STEM_R = 0.003
LID_MAX = np.radians(110.0)       # end stop
CLOSED_TOL = 5.0                  # shut: the lid within this of flat (deg)
STAND_S = 0.5                     # s the arm holds still after the program before scoring


@dataclass
class ChestScene:
    D: float = 0.062              # chest depth (along its x, away from the base)
    W: float = 0.086              # chest width
    H: float = 0.039              # chest height without the lid
    front_xy: tuple = (0.125, -0.03)   # middle of the front face, at the table
    yaw: float = 0.0              # azimuth of the chest's x axis (from the front to the hinge)
    lid_mass: float = 0.035
    hinge_friction: float = 0.02  # N m, dry friction of the hinge
    hinge_damping: float = 0.002  # N m s/rad
    ball_r: float = 0.008
    ball_z: float = 0.0148        # ball centre above the lid's top
    block: float = 0.022          # cube side
    block_xy: tuple = (0.14, 0.10)
    block_yaw: float = 0.0
    block_mass: float = 0.016
    friction: float = 0.7         # cube friction
    chest_rgba: tuple = (0.55, 0.36, 0.20, 1)
    lid_rgba: tuple = (0.75, 0.55, 0.33, 1)
    knob_rgba: tuple = (0.95, 0.85, 0.35, 1)
    block_rgba: tuple = (0.20, 0.45, 0.85, 1)
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)

    # --- derived geometry (chest frame: origin at the middle of the front face's bottom edge, x towards the hinge)
    def axes(self):
        x = np.array([np.cos(self.yaw), np.sin(self.yaw)])
        return x, np.array([-x[1], x[0]])

    def to_world(self, p):
        x, y = self.axes()
        return np.r_[np.asarray(self.front_xy) + x * p[0] + y * p[1], p[2]]

    def knob_local(self):
        """The ball's centre in the lid's frame (origin on the hinge line, x away from the base, z up when shut)."""
        return np.array([-(self.D + OVER - KNOB_IN), 0.0, LID_T + self.ball_z])

    def corners(self):
        return np.array([self.to_world((a, b, 0))[:2] for a in (-OVER, self.D) for b in (-self.W / 2 - OVER, self.W / 2 + OVER)])


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    chests = [(0.55, 0.36, 0.20, 1), (0.25, 0.42, 0.62, 1), (0.62, 0.22, 0.20, 1), (0.30, 0.45, 0.30, 1)]
    lids = [(0.75, 0.55, 0.33, 1), (0.45, 0.62, 0.80, 1), (0.82, 0.45, 0.38, 1), (0.55, 0.70, 0.50, 1)]
    blocks = [(0.20, 0.45, 0.85, 1), (0.95, 0.45, 0.15, 1), (0.93, 0.93, 0.90, 1), (0.80, 0.20, 0.55, 1)]
    for _ in range(5000):
        rf, af = rng.uniform(0.115, 0.135), np.radians(rng.uniform(-35, 5))
        k = int(rng.integers(len(chests)))
        D, lid_mass, ball_r = rng.uniform(0.058, 0.066), rng.uniform(0.025, 0.045), rng.uniform(0.0075, 0.009)
        weight = lid_mass * 9.81 * (D + OVER) * 0.6                   # N m: the lid's weight about the hinge (shut)
        s = ChestScene(D=D, W=rng.uniform(0.080, 0.092), H=rng.uniform(0.036, 0.042),
                       front_xy=(rf * np.cos(af), rf * np.sin(af)), yaw=float(af + np.radians(rng.uniform(-8, 8))),
                       lid_mass=lid_mass, hinge_friction=weight * rng.uniform(1.4, 2.2),
                       hinge_damping=rng.uniform(0.001, 0.004), ball_r=ball_r, ball_z=ball_r + 0.0065,
                       block=rng.uniform(0.020, 0.024), block_yaw=float(rng.uniform(0, np.pi / 2)),
                       block_mass=rng.uniform(0.010, 0.025), friction=rng.uniform(0.5, 0.9), chest_rgba=chests[k],
                       lid_rgba=lids[k], knob_rgba=((0.95, 0.88, 0.45, 1), (0.15, 0.15, 0.17, 1))[int(rng.integers(2))],
                       block_rgba=blocks[int(rng.integers(len(blocks)))], cam_pos=cp, cam_target=ct)
        # the cube: on the table within reach, clear of the chest
        rp, ap = rng.uniform(0.12, 0.20), np.radians(rng.uniform(-70, 50))
        pxy = rp * np.array([np.cos(ap), np.sin(ap)])
        x, y = s.axes()
        rel = pxy - np.asarray(s.front_xy)
        u, v = rel @ x, rel @ y
        du = max(-OVER - u, u - s.D, 0.0)
        dv = max(abs(v) - s.W / 2 - OVER, 0.0)
        if np.hypot(du, dv) < s.block / np.sqrt(2) + 0.035:
            continue
        if not (ROI[0] + 0.03 < pxy[0] < ROI[1] - 0.03 and ROI[2] + 0.04 < pxy[1] < ROI[3] - 0.04):
            continue
        s.block_xy = tuple(pxy)
        return s
    raise RuntimeError('no scene')


def _box(body, name, lo, hi, rgba, **kw):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    body.add_geom(name=name, type=mujoco.mjtGeom.mjGEOM_BOX, size=((hi - lo) / 2).tolist(),
                  pos=((hi + lo) / 2).tolist(), rgba=list(rgba), group=1, condim=4, **kw)


def build(s: ChestScene):
    spec = base_spec(center=(0.17, -0.02, 0.05))
    spec.option.noslip_iterations = 5          # as sim/rack.py: no creep of a part pinched in the jaws
    wb = spec.worldbody
    D, W, H = s.D, s.W, s.H
    fr = dict(friction=[0.6, 0.005, 0.0001])
    ch = wb.add_body(name='chest', pos=[s.front_xy[0], s.front_xy[1], 0.0],
                     quat=[np.cos(s.yaw / 2), 0, 0, np.sin(s.yaw / 2)])          # fixed: no joint
    _box(ch, 'chest_floor', (0, -W / 2, 0), (D, W / 2, WALL), s.chest_rgba, **fr)
    _box(ch, 'chest_front', (0, -W / 2, WALL), (WALL, W / 2, H), s.chest_rgba, **fr)
    _box(ch, 'chest_back', (D - WALL, -W / 2, WALL), (D, W / 2, H), s.chest_rgba, **fr)
    for k, sgn in enumerate((-1, 1)):
        lo, hi = sorted((sgn * W / 2, sgn * (W / 2 - WALL)))
        _box(ch, f'chest_side{k}', (WALL, lo, WALL), (D - WALL, hi, H), s.chest_rgba, **fr)

    # the lid: a plate with a ball knob; a hinge along the chest's back top edge (positive = opening)
    lid = ch.add_body(name='lid', pos=[D, 0, H])
    lid.add_joint(name='lid', type=mujoco.mjtJoint.mjJNT_HINGE, axis=[0, 1, 0], range=[0, LID_MAX], limited=True,
                  damping=s.hinge_damping, frictionloss=s.hinge_friction, armature=2e-5)
    L = D + OVER
    lid.explicitinertial = True
    lid.mass = s.lid_mass
    lid.ipos = [-0.55 * L, 0, LID_T]
    lid.inertia = [s.lid_mass * (W ** 2 + 0.01 ** 2) / 12, s.lid_mass * (L ** 2 + 0.01 ** 2) / 12,
                   s.lid_mass * (L ** 2 + W ** 2) / 12]
    _box(lid, 'lid_plate', (-L, -W / 2 - OVER, 0.0003), (0, W / 2 + OVER, LID_T), s.lid_rgba, **fr)
    kn = s.knob_local()
    lid.add_geom(name='knob_stem', type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[STEM_R, s.ball_z / 2, 0],
                 pos=[kn[0], 0, LID_T + s.ball_z / 2], rgba=list(s.knob_rgba), group=1, condim=4,
                 friction=[0.5, 0.002, 0.0001])
    lid.add_geom(name='knob', type=mujoco.mjtGeom.mjGEOM_SPHERE, size=[s.ball_r, 0, 0], pos=kn.tolist(),
                 rgba=list(s.knob_rgba), group=1, condim=4, priority=1, friction=[0.9, 0.0015, 0.0001],
                 solref=[0.004, 1], solimp=[0.95, 0.99, 0.001, 0.5, 2])

    b = wb.add_body(name='block', pos=[s.block_xy[0], s.block_xy[1], 0.0002],
                    quat=[np.cos(s.block_yaw / 2), 0, 0, np.sin(s.block_yaw / 2)])
    b.add_freejoint(name='block')
    b.explicitinertial = True
    b.mass = s.block_mass
    b.ipos = [0, 0, s.block / 2]
    b.inertia = [s.block_mass * s.block ** 2 / 6] * 3
    _box(b, 'block', (-s.block / 2, -s.block / 2, 0), (s.block / 2, s.block / 2, s.block), s.block_rgba,
         friction=[s.friction, 0.005, 0.0001], solref=[0.004, 1], solimp=[0.95, 0.99, 0.001, 0.5, 2])
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.42, -0.42, 0.30), view_target=(0.15, -0.03, 0.04))
    return spec.compile()


# ---------------------------------------------------------------- scoring (simulator state, after the program)
def lid_angle(truth):
    """The lid's opening angle (rad) from the chest's and the lid's orientations."""
    _, Rc = truth('chest')
    _, Rl = truth('lid')
    R = Rc.T @ Rl
    return float(np.arctan2(R[0, 2], R[2, 2]))


def finish(rb, d, truth, s, log, result, recorder):
    """Success: the cube is inside the chest (its centre inside the chest's inner outline, below the rim) and the lid
    is shut (within 5 deg of flat). Failure labels: a label the program returned is kept; else not_placed (the cube
    lies on the table within 2 cm of where it was), dropped (on the table elsewhere), not_inside (the cube is
    anywhere else outside the chest, e.g. on the lid or on the rim), not_closed (the cube is in the chest, the lid is
    not shut)."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)
    pb, Rb = truth('block')
    pc, Rc = truth('chest')
    centre = pb + Rb[:, 2] * s.block / 2
    loc = Rc.T @ (centre - pc)
    inside = WALL < loc[0] < s.D - WALL and abs(loc[1]) < s.W / 2 - WALL and WALL - 0.002 < loc[2] < s.H
    ang = float(np.degrees(lid_angle(truth)))
    result.update(block_in=bool(inside), lid_deg=round(ang, 1), block_final=np.round(centre, 4).tolist())
    if result['failure'] is None:
        on_table = centre[2] < s.block / 2 + 0.004 and not inside
        if on_table and np.linalg.norm(centre[:2] - np.asarray(s.block_xy)) < 0.02:
            result['failure'] = 'not_placed'
        elif on_table:
            result['failure'] = 'dropped'
        elif not inside:
            result['failure'] = 'not_inside'
        elif ang > CLOSED_TOL:
            result['failure'] = 'not_closed'
        else:
            result['success'] = True
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
