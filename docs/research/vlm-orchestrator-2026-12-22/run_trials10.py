"""run_trials9.py with the retry option (keep_going.py). --retry N: after a failure the robot looks again and goes on, up to N times (default 0: off, the
program runs as it always did). --check checks/<task>.py: the goal as the camera sees it, so that failures nobody reported are noticed too.
--seeds a,b,c: these scenes only. --lib v71: with library v7.1. With the option on a scene has 180 s of simulated time (off: 60 s). Other arguments as run_trials9.py."""
import importlib.util
import sys

OPT = dict(retry=0, check=None, seeds=None)


LIST = []


def nth(k):
    import run_trials9 as T9
    return T9.one(LIST[k])


def take(name, default=None):
    if name not in sys.argv:
        return default
    i = sys.argv.index(name)
    v = sys.argv[i + 1]
    del sys.argv[i:i + 2]
    return v


def load_check(path):
    if path is None:
        return None
    spec = importlib.util.spec_from_file_location('goal_check', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.check


def install():
    import harness4
    import keep_going
    base = harness4.load_program

    def load(path):
        prog, check = base(path), load_check(OPT['check'])

        class P:
            @staticmethod
            def run(r, sk, **kw):
                if hasattr(prog, 'JOBS_TRIES'):                # a program written as jobs: it does its own retries
                    return prog.run(r, sk, tries=OPT['retry'] + 1, **kw)
                return keep_going.resume(prog, r, sk, OPT['retry'] + 1, check, **kw)
        return P
    harness4.__dict__['_load0'] = load


if __name__ == '__main__':
    lib = take('--lib')                                      # v71: library 7.1 (v71/lib7) in place of the frozen v7 (lib7)
    OPT.update(retry=int(take('--retry', 0)), check=take('--check'), seeds=take('--seeds'))
    if OPT['retry'] and '--time_limit' not in sys.argv:
        sys.argv += ['--time_limit', '180', '--wall_limit', '900']
    import multiprocessing
    import os
    import harness4                                          # noqa: F401
    here = os.path.dirname(os.path.abspath(__file__))
    want = os.path.join(here, lib) if lib else here
    assert 'lib7' not in sys.modules
    sys.path.insert(0, want)
    import lib7
    assert os.path.dirname(os.path.dirname(os.path.abspath(lib7.__file__))) == want, lib7.__file__
    import run_trials4 as T4
    import run_trials9 as T9
    import robot9, smooth6                                   # noqa: E401,F401
    print('library:', os.path.relpath(lib7.__file__, here), 'retries:', OPT['retry'], 'check:', OPT['check'], flush=True)
    install()
    T9.ONE4 = T4.one
    T4.one = T9.one
    if OPT['seeds']:
        LIST[:] = [int(x) for x in OPT['seeds'].split(',')]
        sys.argv += ['--n', str(len(LIST)), '--seed0', '0']
        T4.one = nth
    T4.Pool = lambda n: multiprocessing.Pool(n, maxtasksperchild=1)      # as in run_trials9
    T4.main()
