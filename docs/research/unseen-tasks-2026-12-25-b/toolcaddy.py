"""Tool caddy: put the tin of screws into a carry caddy, and carry the caddy by its handle onto a low shelf.

Set-up: a small wooden caddy (an open box with a handle bar across its middle, held by a post on either side) stands
on the table; the bar divides the box's opening into two compartments. Beside it stand a small rectangular tin and a
low fixed shelf (a flat slab). The caddy's box is too wide for the gripper both ways: it can only be carried by
its handle bar. The task: the tin inside the caddy (either compartment), the caddy standing on the shelf, wholly on it.

The caddy and the tin are free bodies, the shelf is fixed. The tin's long side fits a compartment along the caddy's
length with 4-8 mm to spare each side; the shelf is 26-36 mm longer and wider than the caddy. The fixed RGB-D camera of
the other tasks, with their calibration error. Only finish() reads the simulator's object state, after the program
has returned. Invented for the study: SKILL is empty."""
from dataclasses import dataclass

import mujoco
import numpy as np

from .scene import add_cameras, base_spec
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'dropped', 'tin_not_in', 'not_on_shelf', 'overhang', 'tipped',
            'time_limit')
METRICS = ('tin_in', 'on_shelf', 'overhang_mm', 'offset_mm', 'turned_deg', 'caddy_tilt_deg', 'sim_time_s')
SETTLE = 0.3
SKILL = {}
ROI = (0.04, 0.38, -0.29, 0.23)
WALL = 0.004                      # caddy walls and floor
POST = 0.012                      # post width along the caddy's length
BAR_H = 0.010                     # bar height
OVERHANG_TOL = 0.002              # the caddy's footprint may stick out over the shelf's edge by this (m)
LEVEL_TOL = 0.003                 # the caddy's underside within this of the shelf's top (m)
TILT_TOL = 3.0                    # deg
STAND_S = 0.8                     # s the arm holds still after the program before scoring


@dataclass
class CaddyScene:
    L: float = 0.116              # caddy outer length (its x; the bar runs along its y)
    W: float = 0.088              # caddy outer width
    wall_h: float = 0.028         # box walls' top
    bar_top: float = 0.066        # handle bar's top
    bar_w: float = 0.011          # handle bar's width (along x)
    caddy_xy: tuple = (0.16, -0.10)
    caddy_yaw: float = 0.0
    caddy_mass: float = 0.14
    tin: tuple = (0.036, 0.028, 0.026)    # tin length, width, height
    tin_xy: tuple = (0.14, 0.02)
    tin_yaw: float = 0.0
    tin_mass: float = 0.05
    shelf: tuple = (0.148, 0.118, 0.014)  # shelf length, width, height
    shelf_xy: tuple = (0.14, 0.12)
    shelf_yaw: float = 0.0
    friction: float = 0.7
    caddy_friction: float = 0.7
    caddy_rgba: tuple = (0.75, 0.58, 0.38, 1)
    tin_rgba: tuple = (0.2, 0.4, 0.8, 1)
    shelf_rgba: tuple = (0.55, 0.57, 0.6, 1)
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)


def rot2(a):
    return np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])


def outline(xy, yaw, L, W, n=9):
    """Points along a rectangle's outline (n per side) in the world."""
    t = np.linspace(-0.5, 0.5, n)
    p = np.vstack([np.c_[t * L, np.full(n, s * W / 2)] for s in (-1, 1)] +
                  [np.c_[np.full(n, s * L / 2), t * W] for s in (-1, 1)])
    return np.asarray(xy) + p @ rot2(yaw).T


def gap_to(points, xy, yaw, L, W):
    """Smallest distance from the points to a rectangle (0 inside it)."""
    q = (np.asarray(points) - np.asarray(xy)) @ rot2(yaw)
    return float(np.hypot(np.maximum(abs(q[:, 0]) - L / 2, 0), np.maximum(abs(q[:, 1]) - W / 2, 0)).min())


def _in_roi(p, m=0.0):
    return p[:, 0].min() > ROI[0] + m and p[:, 0].max() < ROI[1] - m and p[:, 1].min() > ROI[2] + m and \
        p[:, 1].max() < ROI[3] - m


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    woods = [(0.75, 0.58, 0.38, 1), (0.55, 0.38, 0.25, 1), (0.8, 0.3, 0.25, 1), (0.35, 0.55, 0.4, 1)]
    tins = [(0.2, 0.4, 0.8, 1), (0.85, 0.75, 0.2, 1), (0.75, 0.75, 0.78, 1), (0.6, 0.2, 0.5, 1)]
    polar = lambda r, a: (r * np.cos(a), r * np.sin(a))
    for _ in range(100000):
        L, W = rng.uniform(0.114, 0.122), rng.uniform(0.086, 0.092)
        bar_w = rng.uniform(0.010, 0.013)
        s = CaddyScene(L=L, W=W, wall_h=rng.uniform(0.025, 0.031), bar_top=rng.uniform(0.062, 0.069), bar_w=bar_w,
                       caddy_mass=rng.uniform(0.10, 0.18),
                       tin=(rng.uniform(0.035, 0.038), rng.uniform(0.024, 0.027), rng.uniform(0.022, 0.030)),
                       tin_mass=rng.uniform(0.03, 0.07),
                       shelf=(L + rng.uniform(0.026, 0.036), W + rng.uniform(0.026, 0.036), rng.uniform(0.010, 0.017)),
                       friction=rng.uniform(0.5, 0.9), caddy_friction=rng.uniform(0.5, 0.9),
                       caddy_rgba=woods[rng.integers(4)], tin_rgba=tins[rng.integers(4)], cam_pos=cp, cam_target=ct)
        side = rng.choice([-1, 1])                                 # which side of the arm the caddy starts on
        ac, as_ = np.radians(rng.uniform(-66, -26)), np.radians(rng.uniform(12, 52))
        if side > 0:
            ac, as_ = as_, ac
        s.caddy_xy, s.shelf_xy = polar(rng.uniform(0.150, 0.185), ac), polar(rng.uniform(0.150, 0.185), as_)
        s.caddy_yaw = float(ac + np.radians(rng.uniform(-35, 35)) + (np.pi / 2 if rng.random() < 0.5 else 0.0))
        s.shelf_yaw = float(as_ + np.radians(rng.uniform(-20, 20)) + (np.pi / 2 if rng.random() < 0.5 else 0.0))
        s.tin_xy = polar(rng.uniform(0.13, 0.21), np.radians(rng.uniform(-70, 50)))
        s.tin_yaw = float(rng.uniform(0, np.pi))
        oc = outline(s.caddy_xy, s.caddy_yaw, L, W)
        os_ = outline(s.shelf_xy, s.shelf_yaw, *s.shelf[:2])
        ot = outline(s.tin_xy, s.tin_yaw, *s.tin[:2])
        if not (_in_roi(oc) and _in_roi(os_) and _in_roi(ot, 0.02)):
            continue
        if min(np.linalg.norm(oc, axis=1).min(), np.linalg.norm(os_, axis=1).min()) < 0.078:   # clear of the base
            continue
        if gap_to(oc, s.shelf_xy, s.shelf_yaw, *s.shelf[:2]) < 0.025:
            continue
        if min(gap_to(ot, s.caddy_xy, s.caddy_yaw, L, W), gap_to(ot, s.shelf_xy, s.shelf_yaw, *s.shelf[:2])) < 0.045:
            continue
        return s
    raise RuntimeError('no scene')


def _free(wb, name, xy, yaw, mass, size, com_z):
    b = wb.add_body(name=name, pos=[xy[0], xy[1], 0.0002], quat=[np.cos(yaw / 2), 0, 0, np.sin(yaw / 2)])
    b.add_freejoint(name=name)
    b.explicitinertial = True
    b.mass = mass
    b.ipos = [0, 0, com_z]
    x, y, z = size
    b.inertia = [mass * (y * y + z * z) / 12, mass * (x * x + z * z) / 12, mass * (x * x + y * y) / 12]
    return b


def build(s: CaddyScene):
    spec = base_spec(center=(0.17, -0.02, 0.04))
    spec.option.noslip_iterations = 5          # as sim/rack.py: no creep of a part pinched in the jaws
    wb = spec.worldbody
    kw = dict(type=mujoco.mjtGeom.mjGEOM_BOX, group=1, condim=4, solref=[0.004, 1], solimp=[0.95, 0.99, 0.001, 0.5, 2])

    def box(b, name, lo, hi, rgba, fr):
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        b.add_geom(name=name, size=((hi - lo) / 2).tolist(), pos=((hi + lo) / 2).tolist(), rgba=list(rgba),
                   friction=[fr, 0.005, 0.0001], **kw)

    L, W, H, T = s.L, s.W, s.wall_h, WALL
    c = _free(wb, 'caddy', s.caddy_xy, s.caddy_yaw, s.caddy_mass, (L, W, 0.04), 0.022)
    fr, col = s.caddy_friction, s.caddy_rgba
    dark = tuple(np.clip(np.array(col) * [0.8, 0.8, 0.8, 1], 0, 1))
    box(c, 'caddy_floor', (-L / 2, -W / 2, 0), (L / 2, W / 2, T), col, fr)
    for k, g in enumerate((-1, 1)):
        x = sorted((g * L / 2, g * (L / 2 - T)))
        y = sorted((g * W / 2, g * (W / 2 - T)))
        box(c, f'caddy_end{k}', (x[0], -W / 2, T), (x[1], W / 2, H), col, fr)
        box(c, f'caddy_side{k}', (-L / 2 + T, y[0], T), (L / 2 - T, y[1], H), col, fr)
        box(c, f'caddy_post{k}', (-POST / 2, y[0], H), (POST / 2, y[1], s.bar_top - BAR_H), dark, fr)
    box(c, 'caddy_bar', (-s.bar_w / 2, -W / 2, s.bar_top - BAR_H), (s.bar_w / 2, W / 2, s.bar_top), dark, fr)

    a, b_, h = s.tin
    t = _free(wb, 'tin', s.tin_xy, s.tin_yaw, s.tin_mass, s.tin, h / 2)
    box(t, 'tin', (-a / 2, -b_ / 2, 0), (a / 2, b_ / 2, h), s.tin_rgba, s.friction)

    sl, sw, sh = s.shelf
    sb = wb.add_body(name='shelf', pos=[s.shelf_xy[0], s.shelf_xy[1], 0],
                     quat=[np.cos(s.shelf_yaw / 2), 0, 0, np.sin(s.shelf_yaw / 2)])
    box(sb, 'shelf', (-sl / 2, -sw / 2, 0), (sl / 2, sw / 2, sh), s.shelf_rgba, 0.7)
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.50, -0.42, 0.32), view_target=(0.17, -0.03, 0.03))
    return spec.compile()


# ---------------------------------------------------------------- scoring (simulator state, after the program)
def finish(rb, d, truth, s, log, result, recorder):
    """Success: the tin lies inside the caddy (its centre inside the box's walls, below their top), and the caddy
    stands on the shelf: its underside within 3 mm of the shelf's top, tilted less than 3 deg, no corner more than 2 mm
    over the shelf's edge. Failure labels: a label the program returned is kept; else tipped (the caddy tilted more
    than 20 deg), tin_not_in, not_on_shelf, overhang."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)
    pc, Rc = truth('caddy')
    pt, Rt = truth('tin')
    ps, Rs = truth('shelf')
    tilt = float(np.degrees(np.arccos(np.clip(Rc[2, 2], -1, 1))))
    loc = Rc.T @ (pt + Rt[:, 2] * s.tin[2] / 2 - pc)
    tin_in = bool(abs(loc[0]) < s.L / 2 - WALL and abs(loc[1]) < s.W / 2 - WALL and WALL < loc[2] < s.wall_h)
    cs = np.array([pc + Rc @ [x * s.L / 2, y * s.W / 2, 0] for x in (-1, 1) for y in (-1, 1)])
    q = (cs - ps) @ Rs
    over = float(np.maximum(abs(q[:, 0]) - s.shelf[0] / 2, abs(q[:, 1]) - s.shelf[1] / 2).max())
    level = float(abs(q[:, 2] - s.shelf[2]).max())
    on = bool(level < LEVEL_TOL and tilt < TILT_TOL)
    result.update(tin_in=tin_in, on_shelf=on, overhang_mm=round(over * 1000, 1), level_mm=round(level * 1000, 1),
                  offset_mm=np.round((Rs.T @ (pc - ps))[:2] * 1000, 1).tolist(),
                  turned_deg=round(float(np.degrees(np.arcsin(np.clip((Rs.T @ Rc)[1, 0], -1, 1)))), 1),
                  caddy_tilt_deg=round(tilt, 1), tin_local_mm=np.round(loc * 1000, 1).tolist())
    if result['failure'] is None:
        if tilt > 20:
            result['failure'] = 'tipped'
        elif not tin_in:
            result['failure'] = 'tin_not_in'
        elif not on:
            result['failure'] = 'not_on_shelf'
        elif over > OVERHANG_TOL:
            result['failure'] = 'overhang'
        else:
            result['success'] = True
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
