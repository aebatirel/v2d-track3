"""Falsification test for the approach snap. Hypothesis: q_above is an IK solution for p_pre+dz that trades a little
position error (up to the 2 mm accepted) for orientation on the 5-DoF arm; the next line() starts from where the hand
IS (start_point: p_target is None after move_joints), so its first IK tick re-balances that trade-off and the joints
snap. Fix under test (no planner file edited, monkeypatch only): after a move_joints to a pose that ik() solved for a
target p, set rb.p_target = p, so start_point starts the line from that target (it already does this for tracked
moves). Prediction: the ~0.5-2 deg single-sample approach snap disappears; success and placement are unchanged."""
import sys, numpy as np
sys.path.insert(0, sys.argv[1]); FIX = sys.argv[2] == 'fix'
from home import planner, test_in_sim
from home.rig import N_ARM
KR = planner.KinRobot
if FIX:
    ik0, mj0 = KR.ik, KR.move_joints
    def ik(self, p, R, q0, *a, **k):
        q, ep, er = ik0(self, p, R, q0, *a, **k)
        if not k.get('brake'):
            self._solved = getattr(self, '_solved', {}); self._solved[q[:N_ARM].round(9).tobytes()] = np.array(p, float)
        return q, ep, er
    def move_joints(self, q_target, T, jaw=None):
        mj0(self, q_target, T, jaw)
        p = getattr(self, '_solved', {}).get(np.asarray(q_target)[:N_ARM].round(9).tobytes())
        if p is not None:
            self.p_target = p
    KR.ik, KR.move_joints = ik, move_joints
cap = {}
p0 = planner.plan_pick_place
def w(*a, **k):
    o = p0(*a, **k); cap['o'] = o; return o
test_in_sim.plan_pick_place = w
tot = []
for s in range(1, 13):
    cap.clear(); r = test_in_sim.trial(s)
    worst = {}
    for name, Q in cap['o']['segments']:
        Q = np.degrees(np.asarray(Q)[:, :N_ARM]); st = np.abs(np.diff(Q, axis=0)).max(1)
        v = np.diff(Q, axis=0) / 0.01; dv = np.abs(np.diff(v, axis=0)).max(1)
        worst[name] = (round(float(st.max()), 2), round(float(dv.max()), 1))
    pe = r.get('place_err_mm', r.get('place_err'))
    print('seed', s, 'success' if r.get('success') else r.get('result'), 'place_err', pe, ' approach max step deg / max speed change deg/s:', worst['approach'])
    tot.append(worst['approach'][0])
print('MODE', 'fix' if FIX else 'base', 'approach max step over seeds: median %.2f max %.2f deg' % (np.median(tot), max(tot)))
