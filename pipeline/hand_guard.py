"""Hand-separation trigger for perc2's tracking loop (N1, 2026-12-05). Ground-truth-free.

Why: on public ep 23 FoundationPose loses board 2 in the fastest part of a carry (frame 146-148) and never recovers;
TRACK_GUARD only reacts to poses below the table. The hand holding the board stays measured throughout.
docs/research/grasp-vision-2026-12-03/results/handcheck-20261205/: the rule below (R-sep of stepHC_prereg.md, frozen
there) fired on 0 of 55 correctly tracked held objects (17 public episodes, 4 track sets), so it is a clean trigger;
the hand-carried pose itself was too coarse to use (56 mm median), hence re-detection instead (RRTrack / STORM / OPRA:
loss detector + re-initialisation).

R-sep: hand h holds object o at measured frame g if d(g) <= 3 cm and >= 4 of the measured frames in [g-6, g] have
d <= 3 cm, d = distance from the hand's 21 MediaPipe joints (world) to 400 surface samples of the tracking mesh at the
tracked pose. Separation at the next measured frame k (k - g <= 5) if d(k) >= 8 cm and the object's centroid moved
>= 5 cm between g and k.
After a separation the object is LOST WITH HAND h until a re-detection candidate registers within 3 cm of h (accepted
pose), or h is unmeasured for > 30 frames, or the episode ends. While lost, perc2 tries re-detection every GUARD_EVERY
frames; candidates must also pass TRACK_GUARD's table test.

Hands: a hands.npz in perc2's own world frame (world = rectified camera c at frame 0; perc2's VO is deterministic, so
the MediaPipe hands of an earlier run of the same episode share it: checked identical to 5e-8 on 17 public episodes).
"""
import numpy as np
from scipy.spatial import cKDTree

HOLD_M, HOLD_WIN, HOLD_MIN, SEP_M, MOVE_M, GAP = 0.03, 6, 4, 0.08, 0.05, 5
LOST_GAP, ACCEPT_M = 30, 0.03
SIDES = ('left', 'right')


class HandGuard:
    def __init__(self, path, W_C, pts):
        H = np.load(path)
        T = len(W_C)
        self.J, self.M = {}, {}
        for s in SIDES:                                   # pad to the track length: frames past the hands file = unmeasured
            J, M = H[f'joints_{s}'][:T].astype(float), H[f'measured_{s}'][:T].astype(bool)
            self.J[s] = np.concatenate([J, np.zeros((T - len(J),) + J.shape[1:])]) if len(J) < T else J
            self.M[s] = np.concatenate([M, np.zeros(T - len(M), bool)]) if len(M) < T else M
        self.W_C, self.pts = W_C, pts
        self.hist = {}      # (object, side) -> list of (frame, d, centroid)
        self.lost = {}      # object -> {'side', 'since', 'last_meas'}
        self.log = []

    def _surf(self, n, i, X):
        M = self.W_C[i] @ X
        return self.pts[n] @ M[:3, :3].T + M[:3, 3]

    def dist(self, n, i, X, s):
        if not self.M[s][i]:
            return None
        return float(cKDTree(self._surf(n, i, X)).query(self.J[s][i])[0].min())

    def separated(self, n, i, X):
        """R-sep on the tracker's proposal X (camera frame) at frame i. Returns the side or None."""
        if n in self.lost:
            return None
        P = self._surf(n, i, X)
        c = P.mean(0)
        for s in SIDES:
            h = self.hist.get((n, s), [])
            if not self.M[s][i] or not h:
                continue
            g, dg, cg = h[-1]
            if i - g > GAP or dg > HOLD_M:
                continue
            win = [x for x in h if g - HOLD_WIN <= x[0] <= g]
            if sum(x[1] <= HOLD_M for x in win) < HOLD_MIN:
                continue
            d = float(cKDTree(P).query(self.J[s][i])[0].min())
            if d >= SEP_M and np.linalg.norm(c - cg) >= MOVE_M:
                self.lost[n] = {'side': s, 'since': i, 'last_meas': i}
                self.log.append({'object': n, 'event': 'separated', 'frame': i, 'hand': s, 'held_at': g,
                                 'd_cm': round(100 * d, 1), 'move_cm': round(100 * float(np.linalg.norm(c - cg)), 1)})
                return s
        return None

    def accept(self, n, i, X):
        """A re-detection candidate is acceptable while n is lost only if it lies within 3 cm of the holding hand."""
        L = self.lost.get(n)
        if L is None:
            return True
        d = self.dist(n, i, X, L['side'])
        return d is not None and d <= ACCEPT_M

    def still_lost(self, n, i):
        L = self.lost.get(n)
        if L is None:
            return False
        if self.M[L['side']][i]:
            L['last_meas'] = i
        if i - L['last_meas'] > LOST_GAP:
            self.log.append({'object': n, 'event': 'gave_up', 'frame': i, 'hand': L['side']})
            del self.lost[n]
            return False
        return True

    def reacquired(self, n, i):
        if n in self.lost:
            self.log.append({'object': n, 'event': 'reacquired', 'frame': i, 'hand': self.lost[n]['side'],
                             'lost_frames': i - self.lost[n]['since']})
            del self.lost[n]

    def commit(self, n, i, X):
        """Record the pose perc2 keeps for frame i (after any guard action)."""
        P = self._surf(n, i, X)
        c = P.mean(0)
        for s in SIDES:
            if self.M[s][i]:
                d = float(cKDTree(P).query(self.J[s][i])[0].min())
                self.hist.setdefault((n, s), []).append((i, d, c))
