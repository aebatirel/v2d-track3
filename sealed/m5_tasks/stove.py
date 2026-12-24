"""Stove: put the pot on the burner of a toy stove and turn the burner's knob until its pointer points at the
mark (milestone 5, sealed task 3, far; written for the study, not learned from a video: SKILL is empty).

Set-up: a toy stove top (a flat, fixed slab) lies on the table in front of the arm. On it: one burner (a low black
disc) and, near its front edge, a rotary knob: a round base with a grip bar across its top and a pointer nose on
the base's rim. A small raised red dot on the stove top beside the knob is the mark the pointer must face. A pot
(an open cylinder) stands on the table beside the stove. The task: put the pot on the burner and turn the knob
to the mark.

The articulation: the knob is a child body of the stove on a hinge about the vertical (end stops at +-165 deg from
the OFF direction, which points at the stove's front edge; dry friction and damping), so it keeps the angle it is
left at. The stove is fixed.

Design choices (labelled): stove top 18-20 x 11-13 cm, 12-16 mm thick, its front edge 11.5-13.5 cm from the base
axis (azimuth -22 to +8 deg), facing the base within 10 deg; burner 3.0-3.5 cm in radius, 3 mm tall; knob base
14-17 mm in radius, 6 mm tall, grip bar 6-8 mm thick and 12-15 mm tall; the knob starts within 25 deg of OFF and
the mark is 70-140 deg from the start (the shorter way, within the end stops); knob friction 0.01-0.03 N m. Pot
2.8-3.4 cm in radius, 3.5-4.5 cm tall, 60-150 g. The fixed RGB-D camera of the other tasks, with their calibration
error. Only finish() reads the simulator's object state, after the program has returned.
"""
from dataclasses import dataclass

import mujoco
import numpy as np

from .scene import add_cameras, add_ring, base_spec, ring_mesh
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'knocked', 'dropped', 'not_placed', 'off_burner',
            'not_turned', 'wrong_setting', 'time_limit')
METRICS = ('pot_off_mm', 'pot_tilt_deg', 'knob_deg', 'target_deg', 'knob_err_deg', 'sim_time_s')
SETTLE = 0.3
SKILL = {}
ROI = (0.04, 0.40, -0.30, 0.22)
BURNER_H = 0.003                 # burner disc height above the stove top
SKIRT_H = 0.006                  # knob base height
NOSE_OUT = 0.005                 # pointer nose: this far beyond the knob base's rim
MARK_R, MARK_H = 0.003, 0.004    # the mark: a dot this wide (radius) and tall
MARK_GAP = 0.010                 # mark centre this far outside the knob base's rim
POT_WALL = 0.003
KNOB_RANGE = np.radians(165.0)
ON_TOL_XY = 0.015                # pot centre within this of the burner centre (m)
ON_TOL_Z = 0.004                 # pot bottom within this of the burner top (m)
TILT_MAX = 10.0                  # pot upright within this (deg)
KNOB_TOL = 12.0                  # knob within this of the mark (deg)
TURNED_MIN = 10.0                # the knob moved less than this from its start = not turned (deg)
STAND_S = 0.5                    # s the arm holds still after the program before scoring


@dataclass
class StoveScene:
    W: float = 0.19               # stove top width (along its y)
    D: float = 0.12               # depth (along its x, away from the base)
    H: float = 0.014              # thickness (top height)
    front_xy: tuple = (0.125, -0.03)   # middle of the front edge
    yaw: float = 0.0              # azimuth of the stove's x axis (into the stove, away from the base)
    burner_xy: tuple = (0.07, 0.02)    # burner centre, stove frame
    burner_r: float = 0.032
    knob_xy: tuple = (0.027, -0.05)    # knob axis, stove frame
    knob_r: float = 0.015         # knob base radius
    bar_l: float = 0.024          # grip bar length (along the pointer)
    bar_t: float = 0.007          # grip bar thickness
    bar_h: float = 0.013          # grip bar height above the knob base
    knob0: float = 0.0            # knob start angle (rad, CCW from OFF)
    target: float = 1.6           # the mark's angle (rad, CCW from OFF)
    knob_friction: float = 0.02   # N m, dry friction of the hinge
    knob_damping: float = 0.002   # N m s/rad
    pot_r: float = 0.031
    pot_h: float = 0.04
    pot_mass: float = 0.1
    pot_xy: tuple = (0.17, 0.12)
    friction: float = 0.7         # pot friction
    stove_rgba: tuple = (0.92, 0.92, 0.90, 1)
    pot_rgba: tuple = (0.6, 0.62, 0.65, 1)
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)

    # --- derived geometry (world)
    def axes(self):
        x = np.array([np.cos(self.yaw), np.sin(self.yaw)])
        return x, np.array([-x[1], x[0]])

    def to_world(self, p):
        x, y = self.axes()
        return np.asarray(self.front_xy) + x * p[0] + y * p[1]

    def corners(self):
        return np.array([self.to_world((a, b)) for a in (0.0, self.D) for b in (-self.W / 2, self.W / 2)])

    def burner_world(self):
        return np.r_[self.to_world(self.burner_xy), self.H + BURNER_H]

    def knob_world(self):
        return np.r_[self.to_world(self.knob_xy), self.H]

    def off_dir(self):
        """World azimuth of the OFF direction (the stove's -x: towards its front edge)."""
        return self.yaw + np.pi

    def mark_world(self):
        a = self.off_dir() + self.target
        return self.knob_world()[:2] + (self.knob_r + MARK_GAP) * np.array([np.cos(a), np.sin(a)])


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    cols = [(0.92, 0.92, 0.90, 1), (0.55, 0.57, 0.60, 1), (0.75, 0.75, 0.78, 1), (0.85, 0.80, 0.70, 1)]
    pots = [(0.6, 0.62, 0.65, 1), (0.75, 0.2, 0.15, 1), (0.25, 0.3, 0.55, 1), (0.95, 0.75, 0.2, 1)]
    for _ in range(2000):
        rf, af = rng.uniform(0.115, 0.135), np.radians(rng.uniform(-22, 8))
        D = rng.uniform(0.11, 0.13)
        side = float(rng.choice([-1.0, 1.0]))          # +1: the knob on the stove's right (-y), burner left
        knob_r = rng.uniform(0.014, 0.017)
        knob0 = np.radians(rng.uniform(-25, 25))
        sgn = float(rng.choice([-1.0, 1.0]))
        target = knob0 + sgn * np.radians(rng.uniform(70, 140))
        if abs(target) > np.radians(150):
            target = knob0 - sgn * np.radians(rng.uniform(70, 140))
        if abs(target) > np.radians(150):
            continue
        s = StoveScene(W=rng.uniform(0.18, 0.20), D=D, H=rng.uniform(0.012, 0.016),
                       front_xy=tuple(rf * np.array([np.cos(af), np.sin(af)])),
                       yaw=float(af + np.radians(rng.uniform(-10, 10))),
                       burner_xy=(D / 2 + rng.uniform(0.005, 0.015), side * rng.uniform(0.010, 0.025)),
                       burner_r=rng.uniform(0.030, 0.035),
                       knob_xy=(rng.uniform(0.025, 0.030), -side * rng.uniform(0.045, 0.055)),
                       knob_r=knob_r, bar_l=2 * knob_r * rng.uniform(0.75, 0.85), bar_t=rng.uniform(0.006, 0.008),
                       bar_h=rng.uniform(0.012, 0.015), knob0=float(knob0), target=float(target),
                       knob_friction=rng.uniform(0.01, 0.03), knob_damping=rng.uniform(0.001, 0.004),
                       pot_r=rng.uniform(0.028, 0.034), pot_h=rng.uniform(0.035, 0.045),
                       pot_mass=rng.uniform(0.06, 0.15), friction=rng.uniform(0.5, 0.9),
                       stove_rgba=cols[int(rng.integers(len(cols)))], pot_rgba=pots[int(rng.integers(len(pots)))],
                       cam_pos=cp, cam_target=ct)
        c = s.corners()
        if not (c[:, 0].min() > ROI[0] + 0.02 and c[:, 0].max() < ROI[1] - 0.01
                and c[:, 1].min() > ROI[2] + 0.01 and c[:, 1].max() < ROI[3] - 0.01):
            continue
        if np.linalg.norm(c, axis=1).min() < 0.10:
            continue
        # the pot: on the table within reach, clear of the stove
        rp, ap = rng.uniform(0.12, 0.21), np.radians(rng.uniform(-60, 40))
        pxy = rp * np.array([np.cos(ap), np.sin(ap)])
        x, y = s.axes()
        rel = pxy - np.asarray(s.front_xy)
        u, v = rel @ x, rel @ y
        du = max(-u, u - s.D, 0.0)
        dv = max(abs(v) - s.W / 2, 0.0)
        if np.hypot(du, dv) < s.pot_r + 0.035:
            continue
        if not (ROI[0] + 0.05 < pxy[0] < ROI[1] - 0.05 and ROI[2] + 0.05 < pxy[1] < ROI[3] - 0.05):
            continue
        s.pot_xy = tuple(pxy)
        return s
    raise RuntimeError('no scene')


def build(s: StoveScene):
    spec = base_spec(center=(0.18, -0.02, 0.04))
    spec.option.noslip_iterations = 5          # as sim/rack.py: no creep of a part pinched in the jaws
    wb = spec.worldbody
    st = wb.add_body(name='stove', pos=[s.front_xy[0], s.front_xy[1], 0.0],
                     quat=[np.cos(s.yaw / 2), 0, 0, np.sin(s.yaw / 2)])          # fixed: no joint
    st.add_geom(name='stove_top', type=mujoco.mjtGeom.mjGEOM_BOX, size=[s.D / 2, s.W / 2, s.H / 2],
                pos=[s.D / 2, 0, s.H / 2], rgba=list(s.stove_rgba), group=1, condim=4, friction=[0.6, 0.005, 0.0001])
    st.add_geom(name='burner', type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[s.burner_r, BURNER_H / 2],
                pos=[s.burner_xy[0], s.burner_xy[1], s.H + BURNER_H / 2], rgba=[0.08, 0.08, 0.08, 1], group=1,
                condim=4, friction=[0.7, 0.005, 0.0001])
    a_m = np.pi + s.target                                     # the mark, in the stove frame
    mxy = np.asarray(s.knob_xy) + (s.knob_r + MARK_GAP) * np.array([np.cos(a_m), np.sin(a_m)])
    st.add_geom(name='mark', type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[MARK_R, MARK_H / 2],
                pos=[mxy[0], mxy[1], s.H + MARK_H / 2], rgba=[0.9, 0.1, 0.1, 1], group=1, contype=0,
                conaffinity=0)

    # the knob: base disc, grip bar along its pointer, pointer nose; a hinge about the vertical
    yaw0 = np.pi + s.knob0                                     # in the stove frame (OFF points along -x)
    kb = st.add_body(name='knob', pos=[s.knob_xy[0], s.knob_xy[1], s.H], quat=[np.cos(yaw0 / 2), 0, 0, np.sin(yaw0 / 2)])
    kb.add_joint(name='knob', type=mujoco.mjtJoint.mjJNT_HINGE, axis=[0, 0, 1], range=[-KNOB_RANGE, KNOB_RANGE],
                 limited=True, ref=s.knob0, damping=s.knob_damping, frictionloss=s.knob_friction, armature=2e-5)
    kb.explicitinertial = True
    kb.mass = 0.012
    kb.ipos = [0, 0, 0.006]
    kb.inertia = [2e-6, 2e-6, 0.012 * s.knob_r ** 2 / 2]
    kc = [0.15, 0.15, 0.16, 1]
    kw = dict(group=1, condim=4, friction=[0.9, 0.005, 0.0001], rgba=kc)
    kb.add_geom(name='knob_base', type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[s.knob_r, SKIRT_H / 2 - 0.00025],
                pos=[0, 0, SKIRT_H / 2 + 0.00025], **kw)
    kb.add_geom(name='knob_bar', type=mujoco.mjtGeom.mjGEOM_BOX, size=[s.bar_l / 2, s.bar_t / 2, s.bar_h / 2],
                pos=[0, 0, SKIRT_H + s.bar_h / 2], **kw)
    kb.add_geom(name='knob_nose', type=mujoco.mjtGeom.mjGEOM_BOX, size=[(NOSE_OUT + 0.003) / 2, 0.0025, SKIRT_H / 2 - 0.00025],
                pos=[s.knob_r + (NOSE_OUT - 0.003) / 2, 0, SKIRT_H / 2 + 0.00025], group=1, condim=4,
                friction=[0.9, 0.005, 0.0001], rgba=[0.95, 0.95, 0.95, 1])

    # the pot: an open cylinder (collision ring of boxes + a bottom disc, visual mesh)
    pot = wb.add_body(name='pot', pos=[s.pot_xy[0], s.pot_xy[1], 0.0002])
    pot.add_freejoint(name='pot')
    pot.explicitinertial = True
    pot.mass = s.pot_mass
    pot.ipos = [0, 0, 0.35 * s.pot_h]
    ixx = s.pot_mass * (3 * s.pot_r ** 2 + s.pot_h ** 2) / 12
    pot.inertia = [ixx, ixx, s.pot_mass * s.pot_r ** 2 / 2]
    v, f = ring_mesh(s.pot_r, s.pot_h, POT_WALL)
    spec.add_mesh(name='pot_vis', uservert=v.ravel().tolist(), userface=f.ravel().tolist())
    pot.add_geom(name='pot_vis', type=mujoco.mjtGeom.mjGEOM_MESH, meshname='pot_vis', contype=0, conaffinity=0,
                 group=1, rgba=list(s.pot_rgba), density=0)
    add_ring(pot, 'pot', s.pot_r, s.pot_h, POT_WALL, n_seg=28, friction=s.friction,
             solref=[0.004, 1], solimp=[0.95, 0.99, 0.001, 0.5, 2])
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.50, -0.42, 0.32), view_target=(0.18, -0.03, 0.03))
    return spec.compile()


# ---------------------------------------------------------------- scoring (simulator state, after the program)
def knob_angle(d, m):
    return float(d.qpos[m.jnt_qposadr[m.joint('knob').id]])


def wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def finish(rb, d, truth, s, log, result, recorder):
    """Success: the pot stands on the burner (its centre within 15 mm of the burner's centre, its bottom within
    4 mm of the burner's top, upright within 10 deg) and the knob points at the mark (within 12 deg), after the arm
    has held still for 0.5 s. Failure labels: a label the program returned is kept; else knocked (the pot tipped
    over: more than 30 deg), not_placed (the pot is still where it stood, within 2 cm), dropped (on the table
    elsewhere, or tilted on something), off_burner (standing on the stove top but more than 15 mm off the burner's
    centre), not_turned (pot on the burner, the knob within 10 deg of its start), wrong_setting (the knob turned
    but more than 12 deg from the mark)."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)
    m = rb.m
    pp, Rp = truth('pot')
    bc = s.burner_world()
    off = float(np.linalg.norm(pp[:2] - bc[:2]))
    tilt = float(np.degrees(np.arccos(np.clip(Rp[2, 2], -1, 1))))
    dz = float(pp[2] - bc[2])
    th = knob_angle(d, m)
    err = float(np.degrees(abs(wrap(th - s.target))))
    moved = float(np.degrees(abs(wrap(th - s.knob0))))
    result.update(pot_off_mm=round(off * 1000, 1), pot_tilt_deg=round(tilt, 1), pot_dz_mm=round(dz * 1000, 1),
                  knob_deg=round(float(np.degrees(th)), 1), target_deg=round(float(np.degrees(s.target)), 1),
                  start_deg=round(float(np.degrees(s.knob0)), 1), knob_err_deg=round(err, 1),
                  pot_final=np.round(pp, 4).tolist())
    if result['failure'] is None:
        x, y = s.axes()
        rel = pp[:2] - np.asarray(s.front_xy)
        on_stove = 0 < rel @ x < s.D and abs(rel @ y) < s.W / 2
        on_burner = off < ON_TOL_XY and abs(dz) < ON_TOL_Z and tilt < TILT_MAX
        if tilt > 30:
            result['failure'] = 'knocked'
        elif not on_burner:
            if pp[2] < 0.003 and np.linalg.norm(pp[:2] - np.asarray(s.pot_xy)) < 0.02 and tilt < TILT_MAX:
                result['failure'] = 'not_placed'
            elif on_stove and abs(pp[2] - s.H) < ON_TOL_Z + BURNER_H and tilt < TILT_MAX:
                result['failure'] = 'off_burner'
            else:
                result['failure'] = 'dropped'
        elif moved < TURNED_MIN:
            result['failure'] = 'not_turned'
        elif err > KNOB_TOL:
            result['failure'] = 'wrong_setting'
        else:
            result['success'] = True
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
