"""The arm's controller. It knows: its own geometry (UR5e and tool), its joint encoders, the picture and depth of the camera on its wrist, the push on the iron's spring, and three settings:
what an open seam looks like (a dark line about 3 mm wide), the soldering speed, and "work along +x". It does not know where the seams are, their shape, how many there are,
where the panel is, or that and how fast the cart drives: it sees the metal move and works that out from the picture.

Frames: B = arm base (x ahead, y towards the panel, z up). M = map, fixed to the metal; it is B as it stood in the first picture."""
import cv2
import mujoco
import numpy as np

import scene

HZ = 125
W, H, FOVY = 640, 480, 62.0
F = H / 2 / np.tan(np.radians(FOVY / 2))
C1, C2 = 0.001, 0.0005                                    # m per cell: map for the motion, map of the seams
OX, OY, LX, LY = -0.8, 0.10, 5.6, 0.90                     # what part of M is kept
PUSH = 0.004                                              # m, spring compression at work (500 N/m: 2 N)
UP = 0.045                                                # m, height for moves
rot = lambda a: np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])


class Own:
    """The arm's model of itself: forward and inverse kinematics, and which camera pixels the tool covers."""

    def __init__(self):
        spec, _ = scene.build(None, bumps=False)
        spec.body('cart').pos = [-scene.ARM_ON_CART[0], -scene.ARM_ON_CART[1], -scene.ARM_ON_CART[2]]
        spec.delete(spec.joint('cart'))
        for g in list(spec.worldbody.geoms):
            spec.delete(g)
        self.m = spec.compile()
        self.d = mujoco.MjData(self.m)
        self.qa = [self.m.joint(n).qposadr[0] for n in scene.JOINTS]
        self.va = [self.m.joint(n).dofadr[0] for n in scene.JOINTS]
        self.tool, self.cam = self.m.body('tool').id, self.m.camera('wrist').id
        self.d.qpos[self.m.joint('spring').qposadr[0]] = PUSH
        mujoco.mj_forward(self.m, self.d)
        r = mujoco.Renderer(self.m, H, W)
        r.enable_segmentation_rendering()
        r.update_scene(self.d, 'wrist')
        s = r.render()[..., 0] >= 0
        r.close()
        self.free = cv2.dilate(s.astype(np.uint8), np.ones((25, 25), np.uint8)) == 0         # True: not the tool

    def fk(self, q):
        """Tip (spring at rest), tool rotation, camera position and rotation, all in B."""
        self.d.qpos[self.qa] = q
        mujoco.mj_kinematics(self.m, self.d)
        mujoco.mj_comPos(self.m, self.d)
        mujoco.mj_camlight(self.m, self.d)
        R = self.d.xmat[self.tool].reshape(3, 3).copy()
        return self.d.xpos[self.tool] + R[:, 2] * scene.TIP, R, self.d.cam_xpos[self.cam].copy(), self.d.cam_xmat[self.cam].reshape(3, 3).copy()

    DOWN = np.array([[1., 0, 0], [0, -1, 0], [0, 0, -1]])                                        # tool x ahead, z down

    def ik(self, p, q, n=3):
        J, Jr = np.zeros((3, self.m.nv)), np.zeros((3, self.m.nv))
        for _ in range(n):
            x, R, _, _ = self.fk(q)
            E = self.DOWN @ R.T
            e = np.r_[p - x, .5 * np.array([E[2, 1] - E[1, 2], E[0, 2] - E[2, 0], E[1, 0] - E[0, 1]])]
            mujoco.mj_jac(self.m, self.d, J, Jr, x, self.tool)
            A = np.r_[J[:, self.va], Jr[:, self.va]]
            q = q + np.clip(A.T @ np.linalg.solve(A @ A.T + 1e-6 * np.eye(6), e), -.2, .2)
        return q, float(np.linalg.norm(p - x))


class Eye:
    """Picture + encoders -> where the panel is, how the base moves over it, and a map of the open seams."""

    def __init__(self, own):
        self.own = own
        self.n1, self.n2 = (round(LY / C1), round(LX / C1)), (round(LY / C2), round(LX / C2))
        self.grey, self.gn = np.zeros(self.n1, np.float32), np.zeros(self.n1, np.float32)
        self.seam, self.sn = np.zeros(self.n2, np.float32), np.zeros(self.n2, np.float32)
        self.plane = None                                                                        # z = c + a x + b y in B
        self.known = False
        self.clean, self.cap, self.half, self.rounds = True, None, [], 4
        self.bad = None                                                                         # (arm3) pixels not to be trusted in this picture
        self.gain = .15                                                                          # how much one picture may move that plane

    def _warp(self, im, H33, size, near=False):
        return cv2.warpPerspective(im, H33, size, flags=(cv2.INTER_NEAREST if near else cv2.INTER_LINEAR) | cv2.WARP_INVERSE_MAP, borderValue=0)

    def _to_pixel(self, pose, cp, cR, cell, i0, j0):
        """3 x 3: map cell (column, row) of a window -> camera pixel."""
        x, y, th = pose
        A = np.array([[cell, 0, OX + j0 * cell], [0, cell, OY + i0 * cell], [0, 0, 1.]])         # cell -> M
        Ri = rot(-th)
        B2 = np.eye(3)
        B2[:2, :2], B2[:2, 2] = Ri, -Ri @ [x, y]                                                  # M -> B
        c, a, b = self.plane
        L = np.array([[1, 0, 0], [0, 1, 0], [a, b, c], [0, 0, 1.]])                                # B on the plane -> 3D
        E = cR.T @ np.c_[np.eye(3), -cp]
        K = np.array([[F, 0, -(W - 1) / 2], [0, -F, -(H - 1) / 2], [0, 0, -1.]])                    # MuJoCo camera: looks along -z
        return K @ E @ L @ B2 @ A

    def look(self, rgb, depth, q, pose):
        """pose: predicted (x, y, turn) of B in M at the time of the picture. Returns the corrected pose and the fit error in grey levels."""
        _, _, cp, cR = self.own.fk(q)
        free = self.own.free if self.bad is None else self.own.free & ~self.bad
        v, u = np.mgrid[8:H:24, 8:W:24]
        ok = free[v, u] & (depth[v, u] < 1.0)
        z = depth[v, u][ok]
        P = cp + np.c_[(u[ok] - (W - 1) / 2) / F * z, -(v[ok] - (H - 1) / 2) / F * z, -z] @ cR.T
        A = np.c_[np.ones(len(P)), P[:, :2]]
        w = np.ones(len(P))
        if self.known and self.plane is not None:                                                   # (arm2) only points near the metal as it is known: at the panel's edge the floor may fill half the picture
            w = 1.0 * (np.abs(A @ self.plane - P[:, 2]) < .015)
        for _ in range(3 if w.sum() > 60 else 0):
            c = np.linalg.lstsq(A * w[:, None], P[:, 2] * w, rcond=None)[0]
            w = 1.0 * (np.abs(A @ c - P[:, 2]) < .006)
        if w.sum() <= 60:                                                                          # too little metal in sight
            c = self.plane
        self.plane = c if self.plane is None else self.plane + self.gain * (c - self.plane)
        # only what lies on the metal counts: its edge, with the dark frame under it, looks like a seam too
        uu, vv = np.meshgrid((np.arange(0, W, 4) - (W - 1) / 2) / F, -(np.arange(0, H, 4) - (H - 1) / 2) / F)
        zz = cv2.blur(depth.astype(np.float32), (5, 5))[::4, ::4]
        P = cp + (np.stack([uu * zz, vv * zz, -zz], -1) @ cR.T)
        off = np.abs(self.plane[0] + self.plane[1] * P[..., 0] + self.plane[2] * P[..., 1] - P[..., 2]) > .008
        off &= free[::4, ::4]
        metal = cv2.resize(cv2.dilate(off.astype(np.uint8), np.ones((13, 13), np.uint8)), (W, H), interpolation=cv2.INTER_NEAREST) == 0
        g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
        # window of the map under the camera
        c = np.array(pose[:2]) + rot(pose[2]) @ cp[:2]
        hi = 0.16
        i0, j0 = int((c[1] - hi - OY) / C1), int((c[0] - .20 - OX) / C1)
        i0, j0 = max(i0, 0), max(j0, 0)
        ny, nx = min(320, self.n1[0] - i0), min(400, self.n1[1] - j0)
        sl = np.s_[i0:i0 + ny, j0:j0 + nx]
        hp = lambda im: im - cv2.GaussianBlur(im, (0, 0), 9)
        fit = None
        for k in range(self.rounds):
            Hm = self._to_pixel(pose, cp, cR, C1, i0, j0)
            cur = self._warp(cv2.GaussianBlur(g, (0, 0), 1.0), Hm, (nx, ny))
            see = self._warp(free.astype(np.uint8), Hm, (nx, ny), True) > 0
            see = cv2.erode(see.astype(np.uint8), np.ones((5, 5), np.uint8), borderValue=0) > 0
            both = see & (self.gn[sl] >= 1)
            if both.sum() < 8000:
                break
            fill = lambda im, ms: np.where(ms, im, cv2.blur(np.where(ms, im, 0), (31, 31)) / np.maximum(cv2.blur(ms.astype(np.float32), (31, 31)), 1e-3))
            a, b = hp(fill(cur, see).astype(np.float32)), hp(fill(self.grey[sl], self.gn[sl] >= 1).astype(np.float32))
            both = cv2.erode(both.astype(np.uint8), np.ones((9, 9), np.uint8), borderValue=0) > 0
            gx, gy = cv2.Sobel(b, cv2.CV_32F, 1, 0, scale=1 / 8), cv2.Sobel(b, cv2.CV_32F, 0, 1, scale=1 / 8)
            yy, xx = np.nonzero(both)
            r = (a - b)[both]
            s = 1.5 * np.median(np.abs(r)) + 1e-3
            wt = 1 / (1 + (r / (2 * s)) ** 2) ** 2                                               # bead, tool shadow and glare count little
            Gx, Gy = gx[both], gy[both]
            mx, my = xx * C1 + OX + j0 * C1 - pose[0], yy * C1 + OY + i0 * C1 - pose[1]
            J = np.c_[Gx / C1, Gy / C1, (-Gx * my + Gy * mx) / C1]                                  # a(cell) = b(cell + shift)
            N = J.T @ (J * wt[:, None])
            d = np.linalg.solve(N + np.diag([1, 1, 1e-3]) * 1e-6 * np.trace(N), J.T @ (wt * r))
            pose = np.array(pose) + d
            fit = float(s)
            if np.abs(d[:2]).max() < 3e-5:
                break
        if not self.accept(pose, fit):
            return pose, None
        if not self.clean:                                                                       # (arm3) good enough to tell the place, too poor to draw with
            return pose, fit
        # add this picture to the maps
        Hm = self._to_pixel(pose, cp, cR, C1, i0, j0)
        cur = self._warp(cv2.GaussianBlur(g, (0, 0), 1.0), Hm, (nx, ny))
        see = self._warp(free.astype(np.uint8), Hm, (nx, ny), True) > 0
        n = self.gn[sl]
        self.grey[sl] = np.where(see, (self.grey[sl] * n + cur) / (n + 1), self.grey[sl])
        self.gn[sl] = np.where(see, np.minimum(n + 1, 12), n)
        i2, j2, n2 = 2 * i0, 2 * j0, (2 * nx, 2 * ny)
        s2 = np.s_[i2:i2 + 2 * ny, j2:j2 + 2 * nx]
        Hm = self._to_pixel(pose, cp, cR, C2, i2, j2)
        full = cv2.morphologyEx(g, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17)))
        dark = (full - g) / ((full if self.cap is None else np.minimum(full, self.cap)) + 5)                                                            # a dark line narrower than ~9 mm; wide shadows give 0
        e, see = self._warp(dark, Hm, n2), self._warp((free & metal).astype(np.uint8), Hm, n2, True) > 0
        see = cv2.erode(see.astype(np.uint8), np.ones((9, 9), np.uint8), borderValue=0) > 0
        n = self.sn[s2]
        self.seam[s2] = np.where(see, (self.seam[s2] * n + e) / (n + 1), self.seam[s2])
        self.sn[s2] = np.where(see, np.minimum(n + 1, 8), n)
        return pose, fit

    def accept(self, pose, fit):
        return True                                                                              # arm3 looks twice

    def at(self, P):
        """Seam evidence (0..1) and how often seen, at points in M."""
        P = np.atleast_2d(P)
        u, v = ((P[:, 0] - OX) / C2).astype(np.float32)[None], ((P[:, 1] - OY) / C2).astype(np.float32)[None]
        u0, v0 = max(int(u.min()) - 2, 0), max(int(v.min()) - 2, 0)
        win = np.s_[v0:int(v.max()) + 4, u0:int(u.max()) + 4]
        return cv2.remap(self.seam[win], u - u0, v - v0, cv2.INTER_LINEAR)[0], cv2.remap(self.sn[win], u - u0, v - v0, cv2.INTER_NEAREST)[0]

    def starts(self, done, x_from):
        """Left ends of open seams nobody has soldered yet: [(x, y)], only ends whose surroundings have been seen."""
        j = max(int((x_from - OX) / C2), 0)
        on = ((self.seam[:, j:] > .40) & (self.sn[:, j:] >= 3)).astype(np.uint8)
        jj = np.nonzero(on.any(0))[0]
        if not len(jj):
            return []
        on = on[:, :jj[-1] + 1].copy()
        for P in done:
            if len(P) > 1:
                cv2.polylines(on, [np.round((np.array(P) - [OX, OY]) / C2 - [j, 0]).astype(np.int32)], False, 0, 28)
        n, lab, st, _ = cv2.connectedComponentsWithStats(on, connectivity=8)
        out, self.half = [], []
        for k in range(1, n):
            if st[k, 4] < 180 or max(st[k, 2], st[k, 3]) * C2 < .015:                                # shorter than 15 mm: not a seam
                continue
            a = st[k, 0]
            ys = np.nonzero((lab[:, a:a + 4] == k).any(1))[0]
            p = np.array([OX + (a + j + 2) * C2, OY + ys.mean() * C2])
            ring = p + .012 * np.c_[np.cos(np.linspace(1.6, 4.7, 9)), np.sin(np.linspace(1.6, 4.7, 9))]
            (out if (self.at(ring)[1] >= 2).all() else self.half).append(p)
        return sorted(out, key=lambda p: p[0])


class ArmController:
    EYE = Eye
    KH = 3.0                                                       # 1/s: how fast the height follows the push

    def __init__(self, v_tip=0.020):
        self.own = Own()
        self.eye = self.EYE(self.own)
        self.v = v_tip
        self.pose, self.vel = np.zeros(3), np.zeros(3)            # B in M, and its speed: the arm's own estimate of what the cart does
        self.state, self.since, self.t = 'start', 0.0, 0.0
        self.home = np.array([0.02, 0.44])
        self.q = np.array([-1.9, -1.7, 2.2, -2.0, -1.57, 1.2])
        for _ in range(60):
            self.q, e = self.own.ik(np.array([*self.home, .10 + UP + .06]), self.q, 1)
        assert e < 1e-3, e
        self.ref, self.rv = None, np.zeros(3)                       # tip reference in B
        self.p, self.pv = None, np.zeros(2)                         # planned tip in M
        self.h, self.path, self.done, self.s, self.end = UP + .06, [], [], 0.0, False
        self.shots, self.film, self.push = [], [], 0.0
        self.t_seen = 0.0

    # ---- the camera: a picture is used one frame after it was taken
    def picture(self, t, rgb, depth, q):
        self.shots.append((t, rgb, depth, np.array(q)))

    def _see(self):
        t0, rgb, depth, q = self.shots.pop(0)
        pred = self.pose - self.vel * (self.t - t0)
        pose, fit = self.eye.look(rgb, depth, q, pred)
        d = pose - pred
        if fit is not None:
            dt = max(t0 - self.t_seen, .02)
            self.pose = self.pose + .7 * d
            self.vel = self.vel + np.array([.12, .12, .06]) * d / dt
        self.t_seen = t0
        _, _, cp, cR = self.own.fk(q)                               # for the film only: what the arm saw in this picture
        self.film.append((t0, self.eye._to_pixel(pose, cp, cR, 1.0, 0, 0) @ np.array([[1, 0, -OX], [0, 1, -OY], [0, 0, 1.]]), np.array(self.path[max(0, int(self.s / .003) - 3):]).reshape(-1, 2), self.state))
        if self.state == 'solder' or self.state == 'touch':
            self._trace()

    # ---- following the dark line in the map
    def _trace(self):
        ahead = lambda: sum(np.linalg.norm(np.diff(np.array(self.path), axis=0), axis=1)) - self.s if len(self.path) > 1 else 0.0
        R = .003
        while not self.end and ahead() < .055:
            p = self.path[-1]
            back = self.path[max(-4, -len(self.path))]
            free = len(self.path) < 3
            d0 = 0.0 if free else np.arctan2(*(p - back)[::-1])
            wide = np.radians(100)
            a = d0 + np.arange(-wide, wide + .01, np.radians(4))
            step = None
            for r in (R, 2 * R, 3 * R):                                                            # bridges specks of up to ~8 mm
                rays = p + np.array([.5, .75, 1.])[:, None, None] * r * np.c_[np.cos(a), np.sin(a)]
                e, n = self.eye.at(rays.reshape(-1, 2))
                e, n = e.reshape(3, -1), n.reshape(3, -1)
                if n[2].min() < 2 and (n[2][np.abs(a - d0) < 1.2] < 2).any():
                    return                                                                        # not seen well enough yet: wait for the next picture
                sc = (e[2] if r > R else e.mean(0)) - .10 * np.abs(a - d0) / wide
                k = int(np.argmax(sc))
                if e[2, k] > .35:
                    w = np.clip(e[2] - .3, 0, None) * (np.abs(a - a[k]) < np.radians(36))
                    b = (a * w).sum() / w.sum()
                    step = p + r * np.array([np.cos(b), np.sin(b)])
                    break
            if step is None:
                self.end = True
                return
            u = (step - p) / np.linalg.norm(step - p)                                               # to the middle of the line
            across = step + np.arange(-6, 7)[:, None] * .0004 * np.array([-u[1], u[0]])
            w = np.clip(self.eye.at(across)[0] - .25, 0, None)
            if w.sum() > .5:
                step = (across * w[:, None]).sum(0) / w.sum()
            self.path.append(step)

    def _along(self, s):
        P = np.array(self.path)
        c = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        return np.array([np.interp(s, c, P[:, 0]), np.interp(s, c, P[:, 1])]), c[-1]

    def _to(self, state):
        self.state, self.since = state, self.t

    def _go(self, goal, v, vmax=.22, amax=.8):
        """Free move in M towards a goal that itself moves with speed v."""
        dt = 1 / HZ
        e = goal - self.p
        want = v + e * min(4.0, vmax / max(np.linalg.norm(e), 1e-6))
        self.pv = self.pv + np.clip(want - self.pv, -amax * dt, amax * dt)
        self.p = self.p + self.pv * dt
        return float(np.linalg.norm(e))

    def _height(self, h, v=.10):
        self.h += np.clip(h - self.h, -v / HZ, v / HZ)
        return abs(self.h - h)

    def step(self, t, q, spring):
        """125 Hz. q: encoders, spring: compression of the iron's spring (m). Returns the six joint commands."""
        self.t, dt, self.q_now = t, 1 / HZ, q
        self._predict(dt)
        while self.shots and t - self.shots[0][0] >= .06:
            self._see()
        x, y, th = self.pose
        Rm = rot(th)
        if self.eye.plane is None:
            return self.q
        if self.p is None:
            self.p = self.own.fk(q)[0][:2].copy()
        self.push += .3 * (spring - self.push)
        base = np.array([x, y])
        look = base + Rm @ self.home                                                              # a place that goes along with the arm
        for_v = self.vel[:2]
        st, age = self.state, t - self.since
        if self._extra(st, age, dt):                                                              # arm3: pause and go back
            pass
        elif st == 'start':
            self._go(look, for_v)
            if age > 1.0:
                self._to('search')
        elif st == 'search':
            k = age - 1.0                                                                          # nothing seen at once: look further ahead, left and right
            goal = look + Rm @ (np.array([.16, .07 * np.sin(1.3 * k)]) if k > 0 else np.zeros(2))
            self._go(goal, for_v)
            self._height(UP + .05)
            S = self.eye.starts(self.done, x - .45)
            S = [p for p in S if (Rm.T @ (p - base))[0] < .33]
            if S and age > .25:
                self.path, self.s, self.end = [S[0]], 0.0, False
                self._to('approach')
            elif age > 9.0:
                self._to('finished')
        elif st == 'approach':
            far = self._go(self.path[0], np.zeros(2))
            self._height(UP if far > .03 else .004, .12)
            if far < .0008 and self.h < .0045:
                self._to('touch')
        elif st == 'touch':                                                                         # down until the spring gives, then heat for a moment
            self._go(self.path[0], np.zeros(2))
            self.h += np.clip(self.KH * (self.push - PUSH), -.02, .02) * dt
            if age > 1.0 and abs(self.push - PUSH) < .0012 and len(self.path) > 3:
                self._to('solder')
            elif self.h < -.015 or age > 4.0:                                                        # nothing there, or no line that goes on: not a seam
                self.done.append(np.array([self.path[0], self.path[0] + [.02, 0]]))
                self.pv = np.zeros(2)
                self._to('lift')
        elif st == 'solder':
            _, total = self._along(0)
            if self.s < total - 1e-6:
                self.s = min(self.s + self.v * dt * min(1.0, age / .3), total)
                self.t_wait = t
            goal, total = self._along(self.s)
            self.pv, self.p = (goal - self.p) / dt, goal
            self.h += np.clip(self.KH * (self.push - PUSH), -.03, .03) * dt
            if self.end and self.s >= total - 1e-6 and t - self.t_wait > .3 or t - self.t_wait > 4.0:
                self.done.append(np.array(self.path))
                self.pv = np.zeros(2)
                self._to('lift')
        elif st == 'lift':
            self.p = self.p + 0
            if self._height(UP + .03, .15) < 1e-4:
                self._to('search')
        elif st == 'finished':
            self._go(look, for_v)
            self._height(UP + .08)
        return self._command(q, dt, st)

    def _extra(self, st, age, dt):
        return False

    def _predict(self, dt):
        self.pose = self.pose + self.vel * dt

    def _command(self, q, dt, st):
        """Planned tip (p in M, height h over the metal) -> joint commands."""
        Rm, base = rot(self.pose[2]), self.pose[:2]
        b = Rm.T @ (self.p - base)
        c, ax, by = self.eye.plane
        goal = np.array([b[0], b[1], c + ax * b[0] + by * b[1] + self.h])
        if self.ref is None:
            self.ref = self.own.fk(q)[0].copy()
        wn = 35.0 if st == 'solder' else 25.0                                                       # smooth reference, without lag at constant speed
        gv = (goal - self.goal0) / dt if getattr(self, 'goal0', None) is not None else np.zeros(3)
        self.gv = .8 * getattr(self, 'gv', np.zeros(3)) + .2 * np.clip(gv, -.5, .5)
        self.goal0 = goal
        self.rv = self.rv + (wn ** 2 * (goal - self.ref) + 2 * wn * (self.gv - self.rv)) * dt
        self.ref = self.ref + self.rv * dt
        q0 = self.q
        self.q, self.miss = self.own.ik(self.ref, self.q, 2)
        return self.q + .2 * (self.q - q0) / dt                                                      # the servos lag by kd/kp = 0.2 s: lead them
