"""Driver stand: put a screwdriver that lies on the table into its stand, blade down.

Set-up: a round wooden stand with one hole in the middle of its top stands on the table; a screwdriver (a thick
octagonal handle, a thin round shaft) lies on its side beside it, pointing anywhere. The task: the screwdriver
stands upright in the stand, its shaft down in the hole, its handle resting on the stand's top.

Only the shaft goes into the hole (the handle is 6-12 mm wider than the hole), so the screwdriver has to be turned
from lying to standing, the right way round, and its shaft let down into the hole with about 4 mm to spare on each side
(a 3 mm bevel round the hole's edge leads it in). The stand and the screwdriver are free bodies. The fixed RGB-D
camera of the other tasks, with their calibration error. Only finish() reads the simulator's object state, after the
program has returned. Invented for the study: SKILL is empty."""
from dataclasses import dataclass

import mujoco
import numpy as np

from .scene import add_cameras, base_spec
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'dropped', 'knocked', 'stand_moved', 'not_in_hole', 'leaning',
            'time_limit')
METRICS = ('depth_mm', 'lean_deg', 'stand_shift_mm', 'stand_tilt_deg', 'sim_time_s')
SETTLE = 0.3
SKILL = {}
ROI = (0.04, 0.38, -0.28, 0.23)
FLOOR_T = 0.004                   # the stand's bottom
BEVEL = 0.003                     # 45-degree bevel round the hole's top edge
N_SEG = 20                        # the hole: a regular 20-gon (apothem = its radius)
STAND_S = 0.8                     # s the arm holds still after the program before scoring
LEAN_TOL = 10.0                   # deg from upright
SHIFT_TOL = 0.015                 # the stand moved more than this (m) = stand_moved


@dataclass
class DriverScene:
    handle_w: float = 0.025       # handle: octagon, across flats
    handle_l: float = 0.060
    shaft_d: float = 0.0075
    shaft_l: float = 0.040
    driver_xy: tuple = (0.17, 0.05)   # the middle of the handle
    driver_yaw: float = 0.0       # azimuth from the handle to the blade
    driver_mass: float = 0.05
    stand_r: float = 0.032
    stand_h: float = 0.050
    hole_r: float = 0.008
    stand_xy: tuple = (0.23, -0.08)
    stand_mass: float = 0.5
    friction: float = 0.7
    handle_rgba: tuple = (0.85, 0.2, 0.15, 1)
    stand_rgba: tuple = (0.72, 0.55, 0.36, 1)
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    cols = [(0.85, 0.2, 0.15, 1), (0.95, 0.75, 0.1, 1), (0.15, 0.4, 0.8, 1), (0.15, 0.6, 0.3, 1)]
    woods = [(0.72, 0.55, 0.36, 1), (0.5, 0.35, 0.22, 1), (0.8, 0.8, 0.78, 1), (0.4, 0.42, 0.45, 1)]
    for _ in range(20000):
        shaft_d = rng.uniform(0.007, 0.009)
        hole_r = shaft_d / 2 + rng.uniform(0.0038, 0.0045)
        s = DriverScene(handle_w=rng.uniform(0.0235, 0.027), handle_l=rng.uniform(0.055, 0.066), shaft_d=shaft_d,
                        shaft_l=rng.uniform(0.036, 0.042), driver_mass=rng.uniform(0.035, 0.07),
                        stand_r=rng.uniform(0.029, 0.034), stand_h=rng.uniform(0.047, 0.053), hole_r=hole_r,
                        stand_mass=rng.uniform(0.35, 0.65), friction=rng.uniform(0.5, 0.9),
                        handle_rgba=cols[rng.integers(4)], stand_rgba=woods[rng.integers(4)], cam_pos=cp, cam_target=ct)
        assert s.handle_w > 2 * s.hole_r + 0.006
        rs, as_ = rng.uniform(0.232, 0.258), np.radians(rng.uniform(-50, 35))
        rd, ad = rng.uniform(0.13, 0.21), np.radians(rng.uniform(-65, 45))
        s.stand_xy = (rs * np.cos(as_), rs * np.sin(as_))
        s.driver_xy = (rd * np.cos(ad), rd * np.sin(ad))
        s.driver_yaw = float(rng.uniform(-np.pi, np.pi))
        e = np.array([np.cos(s.driver_yaw), np.sin(s.driver_yaw)])
        pts = np.array(s.driver_xy) + np.linspace(-s.handle_l / 2, s.handle_l / 2 + s.shaft_l, 15)[:, None] * e
        if np.linalg.norm(pts - s.stand_xy, axis=1).min() < s.stand_r + 0.055:
            continue
        if np.linalg.norm(pts, axis=1).min() < 0.095:              # clear of the arm's base
            continue
        if not (pts[:, 0].min() > ROI[0] + 0.02 and pts[:, 0].max() < ROI[1] - 0.02 and pts[:, 1].min() > ROI[2] + 0.02
                and pts[:, 1].max() < ROI[3] - 0.02):
            continue
        return s
    raise RuntimeError('no scene')


def _q_zy(yaw, pitch):
    """Quaternion: rotate by pitch about y, then by yaw about z."""
    q = np.zeros(4)
    mujoco.mju_mulQuat(q, np.array([np.cos(yaw / 2), 0, 0, np.sin(yaw / 2)]),
                       np.array([np.cos(pitch / 2), 0, np.sin(pitch / 2), 0]))
    return q.tolist()


def build(s: DriverScene):
    spec = base_spec(center=(0.17, -0.02, 0.04))
    spec.option.noslip_iterations = 5          # as sim/rack.py: no creep of a part pinched in the jaws
    wb = spec.worldbody
    kw = dict(group=1, condim=4, solref=[0.004, 1], solimp=[0.95, 0.99, 0.001, 0.5, 2])
    BOX, CYL = mujoco.mjtGeom.mjGEOM_BOX, mujoco.mjtGeom.mjGEOM_CYLINDER

    # the stand: a floor and a ring of 20 blocks round the hole, each with its bevel
    st = wb.add_body(name='stand', pos=[s.stand_xy[0], s.stand_xy[1], 0.0002])
    st.add_freejoint(name='stand')
    st.explicitinertial = True
    st.mass = m = s.stand_mass
    R, H, r0 = s.stand_r, s.stand_h, s.hole_r
    st.ipos = [0, 0, H / 2]
    st.inertia = [m * (3 * R * R + H * H) / 12] * 2 + [m * R * R / 2]
    sk = dict(rgba=list(s.stand_rgba), friction=[0.7, 0.005, 0.0001], **kw)
    st.add_geom(name='stand_floor', type=CYL, size=[R - 0.0005, FLOOR_T / 2], pos=[0, 0, FLOOR_T / 2], **sk)
    for k in range(N_SEG):
        a = 2 * np.pi * k / N_SEG
        c, q, hw = np.array([np.cos(a), np.sin(a)]), _q_zy(a, 0.0), R * np.tan(np.pi / N_SEG) + 0.0003
        for j, (ri, z0, z1) in enumerate(((r0, 0.0005, H - BEVEL), (r0 + BEVEL, H - BEVEL, H))):
            p = c * (ri + R) / 2
            st.add_geom(name=f'stand_{k}_{j}', type=BOX, size=[(R - ri) / 2, hw, (z1 - z0) / 2],
                        pos=[p[0], p[1], (z0 + z1) / 2], quat=q, **sk)
        tb = 0.002                                 # the bevel: a thin box whose face runs at 45 degrees
        rc, zc = r0 + BEVEL / 2 + tb / 2 / np.sqrt(2), H - BEVEL / 2 - tb / 2 / np.sqrt(2)
        st.add_geom(name=f'stand_{k}_bev', type=BOX,
                    size=[BEVEL / np.sqrt(2), (r0 + BEVEL) * np.tan(np.pi / N_SEG) + 0.0003, tb / 2],
                    pos=[rc * c[0], rc * c[1], zc], quat=_q_zy(a, -np.pi / 4), **sk)

    # the screwdriver: origin in the middle of the handle, x towards the blade, lying on a flat of the handle
    w, L, l = s.handle_w, s.handle_l, s.shaft_l
    dr = wb.add_body(name='driver', pos=[s.driver_xy[0], s.driver_xy[1], w / 2 + 0.0002],
                     quat=[np.cos(s.driver_yaw / 2), 0, 0, np.sin(s.driver_yaw / 2)])
    dr.add_freejoint(name='driver')
    dr.explicitinertial = True
    dr.mass = m = s.driver_mass
    dr.ipos = [0.006, 0, 0]
    T = L + 0.6 * l
    dr.inertia = [m * w * w / 9, m * T * T / 12, m * T * T / 12]
    fr = [s.friction, 0.005, 0.0001]
    for k in range(4):                             # an octagon: four boxes, each two of its flats
        a = k * np.pi / 4
        dr.add_geom(name=f'handle{k}', type=BOX, size=[L / 2, w / 2 * np.tan(np.pi / 8), w / 2],
                    quat=[np.cos(a / 2), np.sin(a / 2), 0, 0], rgba=list(s.handle_rgba), friction=fr, **kw)
    dr.add_geom(name='shaft', type=CYL, size=[s.shaft_d / 2, (l + 0.004) / 2], pos=[L / 2 + (l - 0.004) / 2, 0, 0],
                quat=[np.cos(np.pi / 4), 0, np.sin(np.pi / 4), 0], rgba=[0.75, 0.76, 0.78, 1], friction=fr, **kw)
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.50, -0.42, 0.32), view_target=(0.17, -0.03, 0.03))
    return spec.compile()


# ---------------------------------------------------------------- scoring (simulator state, after the program)
def finish(rb, d, truth, s, log, result, recorder):
    """Success: the blade's tip is inside the hole at least 80 % of the shaft's length below the stand's top, the
    screwdriver leans less than 10 deg from upright, and the stand stands where it was (moved less than 15 mm).
    Failure labels: a label the program returned is kept; else knocked (the stand tipped more than 20 deg),
    not_in_hole, stand_moved, leaning."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)
    ps, Rs = truth('stand')
    pd, Rd = truth('driver')
    tip = pd + Rd[:, 0] * (s.handle_l / 2 + s.shaft_l)
    loc = Rs.T @ (tip - ps)
    depth = s.stand_h - loc[2]
    in_hole = bool(np.linalg.norm(loc[:2]) < s.hole_r + 0.001 and depth > 0.8 * s.shaft_l and loc[2] > 0)
    lean = float(np.degrees(np.arccos(np.clip(-Rd[2, 0], -1, 1))))
    tilt = float(np.degrees(np.arccos(np.clip(Rs[2, 2], -1, 1))))
    shift = float(np.linalg.norm(ps[:2] - np.asarray(s.stand_xy)))
    result.update(in_hole=in_hole, depth_mm=round(float(depth) * 1000, 1), lean_deg=round(lean, 1),
                  stand_shift_mm=round(shift * 1000, 1), stand_tilt_deg=round(tilt, 1),
                  tip_local_mm=np.round(loc * 1000, 1).tolist())
    if result['failure'] is None:
        if tilt > 20:
            result['failure'] = 'knocked'
        elif not in_hole:
            result['failure'] = 'not_in_hole'
        elif shift > SHIFT_TOL:
            result['failure'] = 'stand_moved'
        elif lean > LEAN_TOL:
            result['failure'] = 'leaning'
        else:
            result['success'] = True
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
