"""Library v7.1 on another arm, with or without the handover patch: python3 run7.py <robot> <plain|patched> <task or path.py> <program.py> <seed0> <n>
One line per scene as embodiments/push_force.py. plain needs V71=<folder that holds v7.1's lib7/>; patched uses ../lib7. FORCE_NOISE as there."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); EMB = os.path.join(HERE, '../../embodiments')
robot, kind, task, prog, s0, n = sys.argv[1:7]
where = os.path.dirname(HERE) if kind == 'patched' else os.environ['V71']
sys.path[:0] = [EMB, HERE]
import run
sys.path.insert(0, where)


def use(name, lib=None):
    import lib7
    from lib7 import core, paths
    assert os.path.dirname(os.path.dirname(os.path.abspath(lib7.__file__))) == os.path.abspath(where), lib7.__file__
    sys.modules['lib5'] = core                                  # run.py sets the robot's numbers in `lib5`
    real(name, 'stock')
    import importlib, robot9
    if name != 'so101':
        for k, v in importlib.import_module(f'embodiments.{name}').profile()['lib5'].items():
            for m in (lib7, paths, robot9):
                if hasattr(m, k): setattr(m, k, v)
    import harness4, programs.harness as K
    for h in (harness4, K):
        def mk(load):
            def l(path):
                p = load(path)

                class P:
                    run = staticmethod(lambda r, sk, **kw: p.run(robot9.Robot9(r), sk, **kw))
                return P
            return l
        h.load_program = mk(h.load_program)


real, run.use_robot = run.use_robot, use
if robot != 'panda':                                              # success only (push_force knows the Franka's fingers)
    import hashlib, json
    run.CFG.update(robot=robot, lib='stock', time_limit=60, task=os.path.abspath(task) if task.endswith('.py') else task, program=os.path.abspath(prog))
    run.use_robot(robot, 'stock'); run.use_robot = lambda *a: None
    for s in range(int(s0), int(s0) + int(n)):
        r = run.one(s)
        print(json.dumps(dict(task=os.path.basename(task).replace('.py', ''), seed=s, ok=bool(r['success']), failure=r.get('failure'), error=r.get('error'), peak=0.0, peak50=0.0, top=[], events=hashlib.sha256(json.dumps(r['log'].get('events'), default=str, sort_keys=True).encode()).hexdigest()[:16])), flush=True)
    sys.exit()
src = open(os.path.join(EMB, 'push_force.py')).read()
a = src.index("prog = task[:-3]"); b = src.index('\n', a)
src = src[:a] + 'prog = %r' % os.path.abspath(prog) + src[b:]
sys.argv = ['push_force.py', robot, kind, task, s0, n]
exec(compile(src.replace("os.path.dirname(os.path.abspath(__file__))", repr(os.path.abspath(EMB))), 'push_force.py', 'exec'))
