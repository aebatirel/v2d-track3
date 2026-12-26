"""The pre-run check of milestone 9: precheck.py, against the robot that a v7 program gets (robot9.Robot9), and two checks more:

- a field or method (`x.<name>`) that exists nowhere: not in the library, its document, numpy, Python's own types, or the program itself (milestone 8:
  `lid.box.w`, `plan.grasp`, `res.position` crashed whole TESTs);
- `np.<name>` that numpy does not have.

Static only: it never runs the program. Audit on every milestone 8 program: python3 precheck7.py --audit"""
import ast
import functools
import importlib
import inspect
import os
import re
import sys

import precheck as P

HERE = os.path.dirname(os.path.abspath(__file__))
_robot_api0 = P.robot_api


@functools.lru_cache(None)
def robot_api():
    out = dict(_robot_api0())
    from robot9 import Robot9
    for n, f in vars(Robot9).items():
        if not n.startswith('_') and inspect.isfunction(f):
            out[n] = f
    return out


P.robot_api = robot_api


@functools.lru_cache(None)
def known_fields(lib):
    """Every name that can follow a dot: the library's classes, its records' keys, its document, numpy arrays, Python's types."""
    P.lib_names(lib)
    import numpy as np
    out = set()
    core = importlib.import_module('lib7.core')
    for o in list(P.lib_names(lib).values()) + [getattr(core, n) for n in dir(core)]:
        if inspect.isclass(o):
            out |= set(dir(o)) | set(getattr(o, '__dataclass_fields__', ()))
    for o in (np.ndarray, np.float64, np.random.Generator, list, dict, str, float, int, tuple, set, bool, complex, bytes, range, Exception, type(lambda: 0), type(None)):
        out |= set(dir(o))
    files = [f'{HERE}/lib7/core.py'] + ([f'{HERE}/lib7/paths.py'] if lib == 'lib7' else [])
    files += [f'{P.KIT}/actions2/{f}' for f in ('__init__.py', 'skills.py', 'robot2.py', 'perception.py') if os.path.exists(f'{P.KIT}/actions2/{f}')]
    for f in files:                                                # fields and record keys as they are written in the code
        s = open(f).read()
        out |= set(re.findall(r'\.(\w+)', s)) | set(re.findall(r"'(\w+)'", s)) | set(re.findall(r'\b(\w+)=', s))
    out |= set(re.findall(r'\w+', open(f'{HERE}/{lib}/API_{"v7" if lib == "lib7" else "v7x"}.md').read()))
    return out | set(robot_api())


def _fields(tree, lib):
    import numpy as np
    known = set(known_fields(lib))
    mods = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                mods[(a.asname or a.name).split('.')[0]] = a.name if a.asname else a.name.split('.')[0]
        elif isinstance(n, ast.ClassDef):                          # the program's own classes
            known |= {b.name for b in n.body if isinstance(b, ast.FunctionDef)}
            for b in ast.walk(n):
                if isinstance(b, ast.Name) and isinstance(b.ctx, ast.Store):
                    known.add(b.id)
                if isinstance(b, ast.AnnAssign) and isinstance(b.target, ast.Name):
                    known.add(b.target.id)
        elif isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store):
            known.add(n.attr)
        elif isinstance(n, ast.Call):                              # Rec(foo=...), dict(foo=...), type('X', (), {'foo': ...})
            known |= {k.arg for k in n.keywords if k.arg}
        elif isinstance(n, ast.Dict):
            known |= {k.value for k in n.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)}
    mods.setdefault('np', 'numpy')
    robots, inside, out = P._robot_names(tree), set(), []
    for n in ast.walk(tree):
        if not isinstance(n, ast.Attribute):
            continue
        chain, x = [n.attr], n.value
        while isinstance(x, ast.Attribute):
            chain.insert(0, x.attr)
            x = x.value
        if isinstance(x, ast.Name) and x.id in mods:
            if mods[x.id] != 'numpy':
                continue
            o = np
            for i, a in enumerate(chain):
                if not hasattr(o, a):
                    if i == len(chain) - 1 and (inspect.ismodule(o)):
                        hint = P._did_you_mean(a, set(dir(o)))
                        out.append(f'line {n.lineno}: numpy has no {".".join(chain)}' + (f'; did you mean {hint}?' if hint else ''))
                    break
                o = getattr(o, a)
            continue
        if isinstance(x, ast.Name) and x.id in robots and len(chain) == 1:
            continue                                               # precheck.py looks at these
        if n.attr in known or n.attr.startswith('__'):
            continue
        hint = P._did_you_mean(n.attr, {k for k in known if not k.startswith('_')})
        out.append(f'line {n.lineno}: nothing has a field or method .{n.attr}' + (f'; did you mean .{hint.replace(" or ", " or .")}?' if hint else '')
                   + ' (the fields are listed in the document)')
    return out


def check(src, lib):
    """List of violations (empty: passes) for a program written on `lib` ('lib7' or 'lib7x')."""
    out = P.check(src, lib)
    try:
        for v in _fields(ast.parse(src), lib):
            if v not in out:
                out.append(v)
    except SyntaxError:
        pass
    except Exception as e:                                         # the check must never be the failure
        print(f'(pre-run check: the field check could not run: {type(e).__name__}: {e})', file=sys.stderr)
    return out


if __name__ == '__main__':
    if sys.argv[1:2] == ['--audit']:
        import collections
        import glob
        import json
        n, flagged, right, wrong = 0, [], 0, []
        for p in sorted(glob.glob(f'{HERE}/runs/text_v61/*/*/rep*/program_*.py')):
            src = open(p).read()
            v = check(src.replace('from lib61 import', 'from lib7x import'), 'lib7x')
            old = P.check(src, 'lib61')
            n += 1
            if not v:
                continue
            k = re.search(r'program_(\d+)\.py$', p).group(1)
            fb = f'{os.path.dirname(p)}/feedback_{k}.txt'
            t = open(fb).read() if os.path.exists(fb) else ''
            crash = re.findall(r"((?:NameError|TypeError|AttributeError|ValueError)[^\n]{0,140})", t)
            flagged.append(dict(path=os.path.relpath(p, HERE), new=[x for x in v if x not in old], old=len(old), prerun='pre-run check' in t, crash=crash[:2],
                                ok=re.findall(r'(\d+) of (\d+) ', t)[:1]))
        print(json.dumps([f for f in flagged if f['new']], indent=1))
        print(n, 'programs,', len(flagged), 'flagged,', sum(bool(f['new']) for f in flagged), 'with something new')
    else:
        print('\n'.join(check(open(sys.argv[1]).read(), sys.argv[2])) or 'ok')
