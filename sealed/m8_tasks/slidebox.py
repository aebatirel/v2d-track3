"""Slidebox: slide the lid of a box open by its knob, take the block out, stand it on a pedestal and slide the lid
closed again (milestone 8, sealed task 2, near; written for the study, not learned from a video: SKILL is empty).

Set-up: a box with a flat sliding lid (like a domino or pencil box) stands on the table, closed. The lid runs
between two low side rails and carries a round knob near one end; it slides out over that end. A small upright
block (a square domino) stands inside, under the part of the box that opens. A pedestal (a wide low square block)
stands on the table beside the box. The task: open the box, move the block onto the pedestal, close the box.

Physical steps, all of existing kinds: pulling and pushing a slide by its knob (as the drawer), picking a part, and
stacking (as the tower). New: the object (a lid that slides on top of a box, its knob pointing up), the goal
(taking a hidden part out and closing up after it) and the combination (a slide and a stack).

The articulation: the lid is a child body of the box on a slide joint (range 0 to its travel, an end stop at both
ends; dry friction and damping), so box and lid never touch each other; the block touches both. The box is a free
body (1.0-1.8 kg): pulling or pushing hard against an end stop drags it.

Design choices (labelled): box 10.5-11.5 x 8.6-9.4 cm, 4.2-4.8 cm tall without the lid, 4 mm walls; lid travel
7.8-8.6 cm; knob 16-20 mm across, 16-20 mm tall; block 1.9-2.2 cm square, 3.0-3.4 cm tall, 10-25 g; pedestal 3.2-3.8
cm square, 2.2-3.0 cm tall. The box is 15-18.5 cm from the base axis, the lid's direction within 20 deg of square to
the arm. The fixed RGB-D camera of the other tasks, with their calibration error. Only finish() reads the
simulator's object state, after the program has returned.
"""
from dataclasses import dataclass

import mujoco
import numpy as np

from .scene import add_cameras, base_spec
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'box_moved', 'still_inside', 'dropped', 'off_centre',
            'not_closed', 'time_limit')
METRICS = ('lid_open_mm', 'block_where', 'block_off_mm', 'block_tilt_deg', 'box_shift_mm', 'sim_time_s')
SETTLE = 0.3
SKILL = {}
ROI = (0.04, 0.40, -0.30, 0.22)
WALL = 0.004                      # box walls and floor
LID_T = 0.004                     # lid thickness; the side rails are as tall as the lid
RAIL_W = 0.004                    # side rails
LID_GAP = 0.0008                  # lid edge to rail
KNOB_IN = 0.024                   # knob axis this far in from the lid's opening end
CLOSED_TOL = 0.005                # closed: the lid within this of fully closed (m)
MOVED_TOL, TURNED_TOL = 0.015, 6.0    # the box moved: shifted more than this (m) or turned more (deg)
ON_TOL_XY, ON_TOL_Z, TILT_MAX = 0.010, 0.003, 10.0    # the block on the pedestal
STAND_S = 0.5                     # s the arm holds still after the program before scoring


@dataclass
class SlideboxScene:
    L: float = 0.11               # box outer length (its x axis: the lid's direction)
    W: float = 0.09               # box outer width
    H: float = 0.045              # box outer height, without the lid
    travel: float = 0.082         # how far the lid slides (end stop)
    box_xy: tuple = (0.16, -0.05) # box centre
    yaw: float = 1.57             # azimuth of the box's x axis (the lid slides out this way)
    box_mass: float = 1.4
    lid_mass: float = 0.06
    slide_friction: float = 1.0   # N, dry friction of the slide
    slide_damping: float = 2.0    # N s/m
    knob_r: float = 0.009
    knob_h: float = 0.018
    block_w: float = 0.02
    block_h: float = 0.032
    block_off: tuple = (0.0, 0.0) # the block's centre from the middle of the part that opens (box frame)
    block_yaw: float = 0.0        # the block's turn from the box's axes
    block_mass: float = 0.016
    ped_w: float = 0.035
    ped_h: float = 0.026
    ped_xy: tuple = (0.12, 0.11)
    ped_yaw: float = 0.0
    ped_mass: float = 0.09
    friction: float = 0.7         # block and pedestal friction
    box_rgba: tuple = (0.72, 0.55, 0.36, 1)
    lid_rgba: tuple = (0.55, 0.38, 0.22, 1)
    block_rgba: tuple = (0.95, 0.95, 0.93, 1)
    ped_rgba: tuple = (0.25, 0.45, 0.80, 1)
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)

    # --- derived geometry (box frame: origin at the middle of the box's bottom, x towards the opening end)
    def axes(self):
        x = np.array([np.cos(self.yaw), np.sin(self.yaw)])
        return x, np.array([-x[1], x[0]])

    def opening(self):
        """x range of the box's inside that is uncovered when the lid is fully open."""
        return -self.L / 2 + WALL, -self.L / 2 + self.travel

    def block_start(self):
        a, b = self.opening()
        return np.array([(a + b) / 2 + self.block_off[0], self.block_off[1], WALL])

    def footprint(self, q=None):
        """Corners (xy) of the box with the lid out by q (default: its travel)."""
        x, y = self.axes()
        q = self.travel if q is None else q
        c = np.asarray(self.box_xy)
        return np.array([c + x * a + y * b for a in (-self.L / 2, self.L / 2 + q) for b in (-self.W / 2, self.W / 2)])


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    boxes = [(0.72, 0.55, 0.36, 1), (0.30, 0.55, 0.50, 1), (0.80, 0.78, 0.72, 1), (0.55, 0.30, 0.28, 1)]
    blocks = [(0.95, 0.95, 0.93, 1), (0.95, 0.75, 0.15, 1), (0.15, 0.15, 0.17, 1), (0.85, 0.25, 0.55, 1)]
    peds = [(0.25, 0.45, 0.80, 1), (0.35, 0.65, 0.35, 1), (0.60, 0.60, 0.63, 1), (0.85, 0.45, 0.20, 1)]
    for _ in range(5000):
        r, a = rng.uniform(0.15, 0.185), np.radians(rng.uniform(-40, 10))
        H = rng.uniform(0.042, 0.048)
        side = float(rng.choice([-1.0, 1.0]))
        k = int(rng.integers(len(boxes)))
        s = SlideboxScene(L=rng.uniform(0.105, 0.115), W=rng.uniform(0.086, 0.094), H=H,
                          travel=rng.uniform(0.078, 0.086), box_xy=(r * np.cos(a), r * np.sin(a)),
                          yaw=float(a + side * np.pi / 2 + np.radians(rng.uniform(-20, 20))),
                          box_mass=rng.uniform(1.0, 1.8), lid_mass=rng.uniform(0.04, 0.08),
                          slide_friction=rng.uniform(0.5, 1.5), slide_damping=rng.uniform(1.0, 4.0),
                          knob_r=rng.uniform(0.008, 0.010), knob_h=rng.uniform(0.016, 0.020),
                          block_w=rng.uniform(0.019, 0.022), block_h=rng.uniform(0.030, 0.034),
                          block_off=(rng.uniform(-0.004, 0.004), rng.uniform(-0.005, 0.005)),
                          block_yaw=float(np.radians(rng.uniform(-10, 10))), block_mass=rng.uniform(0.010, 0.025),
                          ped_w=rng.uniform(0.032, 0.038), ped_h=rng.uniform(0.022, 0.030),
                          ped_yaw=float(rng.uniform(0, np.pi / 2)), ped_mass=rng.uniform(0.06, 0.12),
                          friction=rng.uniform(0.5, 0.9), box_rgba=boxes[k],
                          lid_rgba=tuple(np.clip(np.array(boxes[k]) * [0.75, 0.75, 0.75, 1], 0, 1)),
                          block_rgba=blocks[int(rng.integers(len(blocks)))],
                          ped_rgba=peds[int(rng.integers(len(peds)))], cam_pos=cp, cam_target=ct)
        if s.block_h > s.H - WALL - 0.004:                         # it stands free under the lid
            continue
        c = s.footprint()
        if not (c[:, 0].min() > ROI[0] + 0.01 and c[:, 0].max() < ROI[1] - 0.01
                and c[:, 1].min() > ROI[2] + 0.01 and c[:, 1].max() < ROI[3] - 0.01):
            continue
        if np.linalg.norm(c, axis=1).min() < 0.085 or np.linalg.norm(c, axis=1).max() > 0.28:
            continue
        # the pedestal: on the table within reach, clear of the box with its lid fully out
        rp, ap = rng.uniform(0.12, 0.20), np.radians(rng.uniform(-70, 50))
        pxy = rp * np.array([np.cos(ap), np.sin(ap)])
        x, y = s.axes()
        rel = pxy - np.asarray(s.box_xy)
        u, v = rel @ x, rel @ y
        du = max(-s.L / 2 - u, u - (s.L / 2 + s.travel), 0.0)
        dv = max(abs(v) - s.W / 2, 0.0)
        if np.hypot(du, dv) < s.ped_w / np.sqrt(2) + 0.03:
            continue
        if not (ROI[0] + 0.04 < pxy[0] < ROI[1] - 0.04 and ROI[2] + 0.04 < pxy[1] < ROI[3] - 0.04):
            continue
        s.ped_xy = tuple(pxy)
        return s
    raise RuntimeError('no scene')


def _box(body, name, lo, hi, rgba, **kw):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    body.add_geom(name=name, type=mujoco.mjtGeom.mjGEOM_BOX, size=((hi - lo) / 2).tolist(),
                  pos=((hi + lo) / 2).tolist(), rgba=list(rgba), group=1, condim=4, **kw)


def _free_block(wb, name, xy, z, yaw, w, h, mass, friction, rgba):
    b = wb.add_body(name=name, pos=[xy[0], xy[1], z], quat=[np.cos(yaw / 2), 0, 0, np.sin(yaw / 2)])
    b.add_freejoint(name=name)
    b.explicitinertial = True
    b.mass = mass
    b.ipos = [0, 0, h / 2]
    b.inertia = [mass * (w ** 2 + h ** 2) / 12] * 2 + [mass * w ** 2 / 6]
    _box(b, name, (-w / 2, -w / 2, 0), (w / 2, w / 2, h), rgba, friction=[friction, 0.005, 0.0001],
         solref=[0.004, 1], solimp=[0.95, 0.99, 0.001, 0.5, 2])


def build(s: SlideboxScene):
    spec = base_spec(center=(0.17, -0.02, 0.04))
    spec.option.noslip_iterations = 5          # as sim/rack.py: no creep of a part pinched in the jaws
    wb = spec.worldbody
    L, W, H = s.L, s.W, s.H
    fr = dict(friction=[0.7, 0.005, 0.0001])
    bx = wb.add_body(name='box', pos=[s.box_xy[0], s.box_xy[1], 0.0],
                     quat=[np.cos(s.yaw / 2), 0, 0, np.sin(s.yaw / 2)])
    bx.add_freejoint(name='box')
    bx.explicitinertial = True
    bx.mass = s.box_mass
    bx.ipos = [0, 0, H * 0.4]
    bx.inertia = [s.box_mass * (W ** 2 + H ** 2) / 12, s.box_mass * (L ** 2 + H ** 2) / 12,
                  s.box_mass * (L ** 2 + W ** 2) / 12]
    _box(bx, 'box_floor', (-L / 2, -W / 2, 0), (L / 2, W / 2, WALL), s.box_rgba, **fr)
    for k, sgn in enumerate((-1, 1)):
        _box(bx, f'box_end{k}', (sgn * L / 2 - (WALL if sgn > 0 else 0), -W / 2, WALL),
             (sgn * L / 2 + (WALL if sgn < 0 else 0), W / 2, H), s.box_rgba, **fr)
        lo, hi = sorted((sgn * W / 2, sgn * (W / 2 - WALL)))
        _box(bx, f'box_side{k}', (-L / 2 + WALL, lo, WALL), (L / 2 - WALL, hi, H), s.box_rgba, **fr)
        lo, hi = sorted((sgn * W / 2, sgn * (W / 2 - RAIL_W)))
        _box(bx, f'box_rail{k}', (-L / 2, lo, H), (L / 2, hi, H + LID_T), s.box_rgba, **fr)

    # the lid: a plate between the rails with a knob near its opening end; a slide joint along the box's x
    lid = bx.add_body(name='lid', pos=[0, 0, H])
    lid.add_joint(name='lid', type=mujoco.mjtJoint.mjJNT_SLIDE, axis=[1, 0, 0], range=[0, s.travel], limited=True,
                  damping=s.slide_damping, frictionloss=s.slide_friction, armature=0.01)
    lid.explicitinertial = True
    lid.mass = s.lid_mass
    lid.ipos = [0, 0, LID_T]
    lid.inertia = [s.lid_mass * (W ** 2 + 0.01 ** 2) / 12, s.lid_mass * (L ** 2 + 0.01 ** 2) / 12,
                   s.lid_mass * (L ** 2 + W ** 2) / 12]
    lw = W / 2 - RAIL_W - LID_GAP
    _box(lid, 'lid_plate', (-L / 2, -lw, 0.0003), (L / 2, lw, LID_T), s.lid_rgba, **fr)
    lid.add_geom(name='knob', type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[s.knob_r, s.knob_h / 2, 0],
                 pos=[L / 2 - KNOB_IN, 0, LID_T + s.knob_h / 2], rgba=[0.2, 0.2, 0.22, 1], group=1, condim=4,
                 friction=[0.8, 0.005, 0.0001])

    x, y = s.axes()
    p = s.block_start()
    bxy = np.asarray(s.box_xy) + x * p[0] + y * p[1]
    _free_block(wb, 'block', bxy, p[2] + 0.0002, s.yaw + s.block_yaw, s.block_w, s.block_h, s.block_mass, s.friction,
                s.block_rgba)
    _free_block(wb, 'pedestal', s.ped_xy, 0.0002, s.ped_yaw, s.ped_w, s.ped_h, s.ped_mass, s.friction, s.ped_rgba)
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.50, -0.42, 0.32), view_target=(0.17, -0.03, 0.03))
    return spec.compile()


# ---------------------------------------------------------------- scoring (simulator state, after the program)
def _tilt(R, both=False):
    c = abs(R[2, 2]) if both else R[2, 2]
    return float(np.degrees(np.arccos(np.clip(c, -1, 1))))


def finish(rb, d, truth, s, log, result, recorder):
    """Success: the block stands on the pedestal (its bottom within 3 mm of the pedestal's top, within 10 deg of
    upright, its axis within 10 mm of the pedestal's centre), the lid is closed (within 5 mm of fully closed) and the
    box has not been dragged (less than 15 mm, 6 deg). Failure labels: a label the program returned is kept; else, in
    this order, box_moved, still_inside (the block is in the box), off_centre (the block rests on the pedestal but
    is more than 10 mm off its centre or not upright), dropped (the block is anywhere else), not_closed."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)
    m = rb.m
    q = float(d.qpos[m.jnt_qposadr[m.joint('lid').id]])
    pb, Rb = truth('box')
    pk, Rk = truth('block')
    pp, Rp = truth('pedestal')
    shift = float(np.linalg.norm(pb[:2] - np.asarray(s.box_xy)))
    ax, _ = s.axes()
    turned = float(np.degrees(abs(np.arctan2(ax[0] * Rb[1, 0] - ax[1] * Rb[0, 0], ax @ Rb[:2, 0]))))
    centre = pk + Rk[:, 2] * s.block_h / 2
    loc = Rb.T @ (centre - pb)
    inside = abs(loc[0]) < s.L / 2 and abs(loc[1]) < s.W / 2 and 0 < loc[2] < s.H
    top = pp[2] + s.ped_h * Rp[2, 2]                                       # the pedestal's top (standing as it was)
    tilt = _tilt(Rk, both=True)
    low = centre[2] - (abs(Rk[2, 2]) * s.block_h + (abs(Rk[2, 0]) + abs(Rk[2, 1])) * s.block_w) / 2   # lowest corner
    off = float(np.linalg.norm(centre[:2] - (pp[:2] + Rp[:2, 2] * s.ped_h)))
    rests = abs(low - top) < ON_TOL_Z and off < s.ped_w and _tilt(Rp) < TILT_MAX
    where = 'box' if inside else 'pedestal' if rests else 'table' if low < 0.004 else 'other'
    result.update(lid_open_mm=round(q * 1000, 1), block_where=where, block_off_mm=round(off * 1000, 1),
                  block_tilt_deg=round(tilt, 1), box_shift_mm=round(shift * 1000, 1), box_turn_deg=round(turned, 1),
                  block_final=np.round(centre, 4).tolist())
    if result['failure'] is None:
        if shift > MOVED_TOL or turned > TURNED_TOL:
            result['failure'] = 'box_moved'
        elif where == 'box':
            result['failure'] = 'still_inside'
        elif where != 'pedestal':
            result['failure'] = 'dropped'
        elif off > ON_TOL_XY or tilt > TILT_MAX:
            result['failure'] = 'off_centre'
        elif q > CLOSED_TOL:
            result['failure'] = 'not_closed'
        else:
            result['success'] = True
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
