"""What see() reports against the simulator's truth (diagnosis only): python3 seen_true.py <robot> <lib> <task or path.py> <body,body> <picture prefix or -> <seed> ...
Per look: every seen part's middle, the true positions of the named bodies, and the hand; the camera picture if asked for."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
robot, lib, task, bodies, pic = sys.argv[1:6]
prog = task[:-3] + '_prog.py' if task.endswith('.py') else os.path.join(run.PARENT, 'programs5', task + '.py')
run.CFG.update(robot=robot, lib=lib, time_limit=60, task=os.path.abspath(task) if task.endswith('.py') else task, program=os.path.abspath(prog))
run.use_robot(robot, lib); run.use_robot = lambda *a: None
import mujoco, numpy as np, lib5
from PIL import Image
from embodiments import twofinger as T
L, look, now = [], T.SmoothTwoFinger.look, {}


def spy(self, *a):
    out = look(self, *a); m, d = self._arm.m, self._d
    if bodies == "?": print([m.body(i).name for i in range(m.nbody)])
    print('  look t=%.2f' % self._arm.t, {b: (1000 * d.body(b).xpos).round(1).tolist() for b in bodies.split(',') if b != '?'}, 'hand', (1000 * d.site_xpos[self._arm._site]).round(0).tolist(), 'still to go %.2f s' % (len(self._P) * self._arm.ctrl_dt))
    if pic != '-':
        n = now['n'] = now.get('n', 0) + 1; Image.fromarray(np.asarray(out[0]).astype(np.uint8)).save(f"{pic}_{now['s']}_{n}.png")
    return out


T.SmoothTwoFinger.look = spy
for s in map(int, sys.argv[6:]):
    now.update(s=s, n=0); print('##', s); r = run.one(s); print('  ->', r['success'], r.get('failure'))
    for e in r['log']['events']:
        if e['ev'] == 'see': print('  see t=%.2f' % e['t'], [(p['kind'], [round(1000 * v, 1) for v in p['center']], p['n']) for p in e['parts']])
