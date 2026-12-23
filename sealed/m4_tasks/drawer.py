"""Drawer: open the drawer of a small cabinet, put the marker lying on the table into it, and close the drawer
(milestone 4, sealed task 2; written for the study, not learned from a video: SKILL is empty).

Set-up: a small wooden cabinet with one drawer stands on the table, its front turned roughly towards the arm. The
drawer is closed (or ajar by a few mm); it has a round knob in the middle of its front panel and slides straight
out of the cabinet up to an end stop. A marker (a cylinder lying on its side) lies on the table beside it. The
task: pull the drawer open, put the marker into it, push the drawer closed.

The articulation: the drawer is a child body of the cabinet on a slide joint (range 0 to its travel, an end stop at
both ends; dry friction and damping), so cabinet and drawer never touch each other; the marker touches both. The
cabinet is a free body (1.5-2.5 kg on the table): pulling or pushing hard against an end stop drags it.

Design choices (labelled): cabinet 10-12 cm deep, 5.0-5.6 cm tall, 5 mm walls; the drawer runs out 7.0-8.5 cm (the
end stop); knob 12-15 mm across, 18-22 mm long, at mid-height; marker 1.8-2.4 cm across and 0.6-1.2 cm longer than
the drawer's run, so it goes in only lying across the drawer (the cabinet is as wide as the marker + 3.1-4.1 cm: the
drawer's inside is 1-2 cm longer than the marker across); 10-30 g. The cabinet's front is 19-22 cm from the base
axis, at azimuths -35 to +10 deg, facing the base within 20 deg. The fixed RGB-D camera of the other tasks, with
their calibration error. Only finish() reads the simulator's object state, after the program has returned.
"""
from dataclasses import dataclass

import mujoco
import numpy as np

from .scene import add_cameras, base_spec
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'dropped', 'not_placed', 'not_inside', 'not_closed',
            'cabinet_moved', 'time_limit')
METRICS = ('drawer_open_mm', 'marker_in', 'marker_yaw_deg', 'cabinet_shift_mm', 'sim_time_s')
SETTLE = 0.3
SKILL = {}
ROI = (0.04, 0.40, -0.30, 0.22)
WALL = 0.005                      # cabinet walls
PANEL_T = 0.006                   # drawer front panel
TRAY_T = 0.004                    # drawer tray floor and walls
SIDE_GAP = 0.0015                 # tray wall to cabinet wall
TOP_GAP = 0.004                   # tray walls' top below the cabinet's top
CLOSED_TOL = 0.004                # closed: the drawer within this of fully in (m)
MOVED_TOL, TURNED_TOL = 0.015, 5.0   # the cabinet moved: shifted more than this (m) or turned more (deg)
STAND_S = 0.5                     # s the arm holds still after the program before scoring


@dataclass
class DrawerScene:
    depth: float = 0.11           # cabinet outer depth (along its x, the drawer's direction)
    width: float = 0.12           # cabinet outer width
    height: float = 0.053         # cabinet outer height
    travel: float = 0.08          # how far the drawer runs out (end stop)
    q0: float = 0.0               # drawer opening at the start (m)
    knob_r: float = 0.0065
    knob_l: float = 0.02
    front_xy: tuple = (0.20, -0.05)   # middle of the cabinet's front face, at the table
    yaw: float = np.pi            # cabinet x axis (out of the front) azimuth
    cab_mass: float = 2.0
    drawer_mass: float = 0.1
    slide_friction: float = 1.0   # N, dry friction of the slide
    slide_damping: float = 2.0    # N s/m
    marker_l: float = 0.065
    marker_d: float = 0.02
    marker_xy: tuple = (0.17, 0.08)
    marker_yaw: float = 0.0       # azimuth of the marker's axis
    marker_mass: float = 0.02
    friction: float = 0.7         # marker friction
    cab_rgba: tuple = (0.72, 0.55, 0.36, 1)
    panel_rgba: tuple = (0.62, 0.45, 0.28, 1)
    marker_rgba: tuple = (0.15, 0.35, 0.85, 1)
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)

    # --- derived geometry (cabinet frame: origin at the middle of the front face's bottom edge, x out of the front)
    def axes(self):
        x = np.array([np.cos(self.yaw), np.sin(self.yaw)])
        return x, np.array([-x[1], x[0]])

    def inner(self):
        """The drawer tray's inside, in the drawer's frame (= the cabinet frame when closed): x range, half width,
        floor height, wall top."""
        x0 = -(self.depth - WALL - 0.004) + TRAY_T
        hw = self.width / 2 - WALL - SIDE_GAP - TRAY_T
        return (x0, 0.0), hw, WALL + 0.001 + TRAY_T, self.height - WALL - TOP_GAP

    def footprint(self, q=None):
        """Corners (xy) of the cabinet with the drawer out by q (default: its travel) and the knob."""
        x, y = self.axes()
        q = self.travel if q is None else q
        f = np.asarray(self.front_xy)
        return np.array([f + x * a + y * b for a in (-self.depth, q + PANEL_T + self.knob_l)
                         for b in (-self.width / 2, self.width / 2)])


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    cols = [(0.72, 0.55, 0.36, 1), (0.85, 0.85, 0.82, 1), (0.45, 0.30, 0.20, 1), (0.55, 0.65, 0.55, 1)]
    k = int(rng.integers(len(cols)))
    for _ in range(2000):
        rf, af = rng.uniform(0.19, 0.22), np.radians(rng.uniform(-35, 10))
        f = rf * np.array([np.cos(af), np.sin(af)])
        yaw = af + np.pi + np.radians(rng.uniform(-20, 20))
        travel = rng.uniform(0.070, 0.085)
        marker_l = travel + rng.uniform(0.006, 0.012)            # longer than the part of the drawer that comes out
        width = marker_l + 2 * (WALL + SIDE_GAP + TRAY_T) + rng.uniform(0.010, 0.020)   # inside: marker + 1-2 cm
        s = DrawerScene(depth=rng.uniform(0.10, 0.12), width=width, height=rng.uniform(0.050, 0.056),
                        travel=travel, q0=float(rng.choice([0.0, rng.uniform(0.0, 0.005)])),
                        knob_r=rng.uniform(0.006, 0.0075), knob_l=rng.uniform(0.018, 0.022), front_xy=tuple(f),
                        yaw=float(yaw), cab_mass=rng.uniform(1.5, 2.5), drawer_mass=rng.uniform(0.08, 0.15),
                        slide_friction=rng.uniform(0.5, 2.0), slide_damping=rng.uniform(1.0, 5.0),
                        marker_l=marker_l, marker_d=rng.uniform(0.018, 0.024),
                        marker_yaw=float(rng.uniform(0, np.pi)), marker_mass=rng.uniform(0.01, 0.03),
                        friction=rng.uniform(0.5, 0.9), cab_rgba=cols[k],
                        panel_rgba=tuple(np.clip(np.array(cols[k]) * [0.85, 0.85, 0.85, 1], 0, 1)),
                        marker_rgba=tuple(rng.choice([(0.15, 0.35, 0.85, 1), (0.85, 0.15, 0.15, 1),
                                                      (0.1, 0.6, 0.3, 1), (0.1, 0.1, 0.1, 1)])),
                        cam_pos=cp, cam_target=ct)
        corners = s.footprint()
        if not (corners[:, 0].min() > ROI[0] + 0.02 and corners[:, 0].max() < ROI[1] - 0.01
                and corners[:, 1].min() > ROI[2] + 0.01 and corners[:, 1].max() < ROI[3] - 0.01):
            continue
        if np.linalg.norm(corners, axis=1).min() < 0.075:          # clear of the arm's base
            continue
        # the marker: on the table within reach, clear of the cabinet with its drawer fully out
        rm, am = rng.uniform(0.13, 0.20), np.radians(rng.uniform(-55, 30))
        mxy = rm * np.array([np.cos(am), np.sin(am)])
        x, y = s.axes()
        rel = mxy - np.asarray(f)
        u, v = rel @ x, rel @ y
        du = max(-s.depth - u, u - (s.travel + PANEL_T + s.knob_l), 0.0)
        dv = max(abs(v) - s.width / 2, 0.0)
        if np.hypot(du, dv) < s.marker_l / 2 + 0.045:
            continue
        if not (ROI[0] + 0.05 < mxy[0] < ROI[1] - 0.05 and ROI[2] + 0.05 < mxy[1] < ROI[3] - 0.05):
            continue
        s.marker_xy = tuple(mxy)
        return s
    raise RuntimeError('no scene')


def _box(body, name, lo, hi, rgba, **kw):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    body.add_geom(name=name, type=mujoco.mjtGeom.mjGEOM_BOX, size=((hi - lo) / 2).tolist(), pos=((hi + lo) / 2).tolist(),
                  rgba=list(rgba), group=1, condim=4, **kw)


def build(s: DrawerScene):
    spec = base_spec(center=(0.17, -0.02, 0.04))
    spec.option.noslip_iterations = 5          # as sim/rack.py: no creep of a part pinched in the jaws
    wb = spec.worldbody
    D, W, H = s.depth, s.width, s.height
    fr = dict(friction=[0.7, 0.005, 0.0001])
    cab = wb.add_body(name='cabinet', pos=[s.front_xy[0], s.front_xy[1], 0.0],
                      quat=[np.cos(s.yaw / 2), 0, 0, np.sin(s.yaw / 2)])
    cab.add_freejoint(name='cabinet')
    cab.explicitinertial = True
    cab.mass = s.cab_mass
    cab.ipos = [-D / 2, 0, H / 2]
    cab.inertia = [s.cab_mass * (W ** 2 + H ** 2) / 12, s.cab_mass * (D ** 2 + H ** 2) / 12,
                   s.cab_mass * (D ** 2 + W ** 2) / 12]
    _box(cab, 'cab_floor', (-D, -W / 2, 0), (0, W / 2, WALL), s.cab_rgba, **fr)
    _box(cab, 'cab_top', (-D, -W / 2, H - WALL), (0, W / 2, H), s.cab_rgba, **fr)
    _box(cab, 'cab_back', (-D, -W / 2, WALL), (-D + WALL, W / 2, H - WALL), s.cab_rgba, **fr)
    for k, sgn in enumerate((-1, 1)):
        _box(cab, f'cab_side{k}', (-D + WALL, sgn * W / 2 - (WALL if sgn > 0 else 0), WALL),
             (0, sgn * W / 2 + (WALL if sgn < 0 else 0), H - WALL), s.cab_rgba, **fr)

    # the drawer: front panel, tray (floor, two sides, back), knob; a slide joint along the cabinet's x
    dr = cab.add_body(name='drawer', pos=[s.q0, 0, 0])            # starts out by q0 (the joint's ref)
    dr.add_joint(name='drawer', type=mujoco.mjtJoint.mjJNT_SLIDE, axis=[1, 0, 0], range=[0, s.travel], limited=True,
                 ref=s.q0, damping=s.slide_damping, frictionloss=s.slide_friction, armature=0.01)
    dr.explicitinertial = True
    dr.mass = s.drawer_mass
    dr.ipos = [-D / 2, 0, H / 3]
    dr.inertia = [s.drawer_mass * (W ** 2 + H ** 2 / 4) / 12, s.drawer_mass * (D ** 2 + H ** 2 / 4) / 12,
                  s.drawer_mass * (D ** 2 + W ** 2) / 12]
    (x0, x1), hw, z_floor, z_wall = s.inner()
    _box(dr, 'panel', (0.0005, -W / 2 + 0.001, 0.001), (0.0005 + PANEL_T, W / 2 - 0.001, H - 0.001), s.panel_rgba, **fr)
    _box(dr, 'tray_floor', (x0 - TRAY_T, -hw - TRAY_T, WALL + 0.001), (0.0005, hw + TRAY_T, z_floor), s.panel_rgba, **fr)
    _box(dr, 'tray_back', (x0 - TRAY_T, -hw - TRAY_T, z_floor), (x0, hw + TRAY_T, z_wall), s.panel_rgba, **fr)
    for k, sgn in enumerate((-1, 1)):
        _box(dr, f'tray_side{k}', (x0, min(sgn * hw, sgn * (hw + TRAY_T)), z_floor),
             (0.0005, max(sgn * hw, sgn * (hw + TRAY_T)), z_wall), s.panel_rgba, **fr)
    dr.add_geom(name='knob', type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[s.knob_r, s.knob_l / 2],
                pos=[0.0005 + PANEL_T + s.knob_l / 2, 0, H / 2], quat=[np.cos(np.pi / 4), 0, np.sin(np.pi / 4), 0],
                rgba=[0.25, 0.22, 0.2, 1], group=1, condim=4, friction=[0.8, 0.005, 0.0001])

    # the marker: a cylinder lying on the table, its axis along the body's x
    mk = wb.add_body(name='marker', pos=[s.marker_xy[0], s.marker_xy[1], s.marker_d / 2 + 0.0002],
                     quat=[np.cos(s.marker_yaw / 2), 0, 0, np.sin(s.marker_yaw / 2)])
    mk.add_freejoint(name='marker')
    mk.explicitinertial = True
    mk.mass = s.marker_mass
    mk.ipos = [0, 0, 0]
    r, L, m = s.marker_d / 2, s.marker_l, s.marker_mass
    mk.inertia = [m * r ** 2 / 2, m * (3 * r ** 2 + L ** 2) / 12, m * (3 * r ** 2 + L ** 2) / 12]
    mk.add_geom(name='marker', type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[r, L / 2],
                quat=[np.cos(np.pi / 4), 0, np.sin(np.pi / 4), 0], rgba=list(s.marker_rgba), group=1, condim=4,
                friction=[s.friction, 0.005, 0.0001], solref=[0.004, 1], solimp=[0.95, 0.99, 0.001, 0.5, 2])
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.50, -0.42, 0.32), view_target=(0.17, -0.03, 0.03))
    m = spec.compile()
    return m


# ---------------------------------------------------------------- scoring (simulator state, after the program)
def finish(rb, d, truth, s, log, result, recorder):
    """Success: the drawer is closed (within 4 mm of fully in), the marker lies inside the drawer's tray (its
    centre inside the tray's inside, below the tray walls' top, and both of its ends inside the tray), and the
    cabinet has not been dragged (less than 15 mm, 5 deg). Failure labels: a label the program returned is kept;
    else cabinet_moved, not_closed (the marker is in the drawer but the drawer is open), dropped (the marker lies on
    the table more than 2 cm from where it was), not_placed (it is still where it was), not_inside (anywhere else:
    on the cabinet, caught in the opening, on the drawer's edge)."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)
    m = rb.m
    q = float(d.qpos[m.jnt_qposadr[m.joint('drawer').id]])
    pc, Rc = truth('cabinet')
    pd, Rd = truth('drawer')
    pm, Rm = truth('marker')
    cab_x0, _ = s.axes()
    shift = float(np.linalg.norm(pc[:2] - np.asarray(s.front_xy)))
    turned = float(np.degrees(abs(np.arctan2(np.cross(np.r_[cab_x0, 0], Rc[:, 0])[2], cab_x0 @ Rc[:2, 0]))))
    (x0, x1), hw, z_floor, z_wall = s.inner()
    ax = Rm[:, 0]                                         # the marker's axis
    ends = [pm + ax * s.marker_l / 2 * k for k in (-1, 1)]
    loc = [Rd.T @ (p - pd) for p in [pm] + ends]
    inside = all(x0 - 0.001 < p[0] < x1 + 0.001 and abs(p[1]) < hw + 0.001 for p in loc) and \
        z_floor - 0.003 < loc[0][2] < z_wall
    yaw = float(np.degrees(np.arccos(min(1.0, abs(ax @ Rd[:, 1]) / max(np.linalg.norm(ax[:2]), 1e-9)))))
    result.update(drawer_open_mm=round(q * 1000, 1), marker_in=bool(inside), marker_yaw_deg=round(yaw, 1),
                  cabinet_shift_mm=round(shift * 1000, 1), cabinet_turn_deg=round(turned, 1),
                  marker_final=np.round(pm, 4).tolist())
    if result['failure'] is None:
        if shift > MOVED_TOL or turned > TURNED_TOL:
            result['failure'] = 'cabinet_moved'
        elif inside and q <= CLOSED_TOL:
            result['success'] = True
        elif inside:
            result['failure'] = 'not_closed'
        elif pm[2] < s.marker_d / 2 + 0.004 and np.linalg.norm(pm[:2] - np.asarray(s.marker_xy)) > 0.02:
            result['failure'] = 'dropped'
        elif pm[2] < s.marker_d / 2 + 0.004:
            result['failure'] = 'not_placed'
        else:
            result['failure'] = 'not_inside'
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
