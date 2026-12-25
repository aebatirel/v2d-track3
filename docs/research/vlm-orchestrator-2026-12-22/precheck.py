"""Milestone 5 pre-run check (PLAN.md, milestone 5, item 4): finds, without running the program, the mistakes that
crashed whole TESTs and SUBMITs in milestone 4 (27 all-crash replies; 12 of them checkable statically):

- a name that is not defined anywhere (not in the program, not in the library's `__all__`, not a builtin);
- a call of a library function or class with an unknown keyword or the wrong number of positional arguments;
- `r.<name>` that is not in the robot API, and a call of a robot method with the wrong arguments.

A failed pre-run check costs a reply but not a TEST or a SUBMIT (as the static check does). It never imports or
runs the program. Used by run_vlm.py for the milestone 5 conditions (text_v5 and the v4 control text_v4c), and
checked on every milestone 3-4 program: `python precheck.py --audit` (see results/README.md, milestone 5)."""
import ast
import builtins
import importlib
import inspect
import sys

KIT = '/home/user/aebatirel/so101-home/v2d_demo'
_LIB_CACHE = {}


def _kit_path():
    if KIT not in sys.path:
        sys.path.insert(0, KIT)


def lib_names(lib):
    """name -> object for everything `from <lib> import *` gives."""
    if lib not in _LIB_CACHE:
        _kit_path()
        m = importlib.import_module(lib)
        _LIB_CACHE[lib] = {n: getattr(m, n) for n in getattr(m, '__all__', []) if hasattr(m, n)}
    return _LIB_CACHE[lib]


def robot_api():
    """name -> unbound method (or None for a property / value) of the robot a program gets."""
    _kit_path()
    from programs.harness import API_NAMES
    from actions2.robot2 import Robot2
    out = {}
    for n in API_NAMES:
        a = inspect.getattr_static(Robot2, n, None)
        out[n] = a if inspect.isfunction(a) else None
    return out


class _Bound(ast.NodeVisitor):
    """Every name the program binds anywhere (assignments, defs, arguments, loop targets, imports, comprehensions)."""

    def __init__(self):
        self.names = set()

    def visit_Name(self, node):
        if isinstance(node.ctx, (ast.Store, ast.Del)):
            self.names.add(node.id)

    def visit_FunctionDef(self, node):
        self.names.add(node.name)
        for a in node.args.posonlyargs + node.args.args + node.args.kwonlyargs:
            self.names.add(a.arg)
        for a in (node.args.vararg, node.args.kwarg):
            if a is not None:
                self.names.add(a.arg)
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Lambda(self, node):
        for a in node.args.posonlyargs + node.args.args + node.args.kwonlyargs:
            self.names.add(a.arg)
        for a in (node.args.vararg, node.args.kwarg):
            if a is not None:
                self.names.add(a.arg)
        self.generic_visit(node)

    def visit_ClassDef(self, node):
        self.names.add(node.name)
        self.generic_visit(node)

    def visit_ExceptHandler(self, node):
        if node.name:
            self.names.add(node.name)
        self.generic_visit(node)

    def visit_Import(self, node):
        for a in node.names:
            self.names.add((a.asname or a.name).split('.')[0])

    def visit_ImportFrom(self, node):
        for a in node.names:
            if a.name != '*':
                self.names.add(a.asname or a.name)

    def visit_arg(self, node):
        self.names.add(node.arg)


def _undefined(src, tree, libs):
    """Names used but never defined: pyflakes on the program with each star import spelled out."""
    from pyflakes import checker, messages
    lines = src.splitlines()
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and any(a.name == '*' for a in node.names) and node.module in libs:
            names = sorted(lib_names(node.module))
            lines[node.lineno - 1] = f'from {node.module} import ({", ".join(names)})' if names else 'pass'
    src2 = '\n'.join(lines)
    try:
        tree2 = ast.parse(src2)
    except SyntaxError:
        return []
    w = checker.Checker(tree2, filename='<program>')
    out = []
    for m in w.messages:
        if isinstance(m, (messages.UndefinedName, messages.UndefinedLocal)):
            name = m.message_args[0]
            hint = _did_you_mean(name, set(lib_names(next(iter(libs)))) if libs else set())
            out.append(f'line {m.lineno}: name {name!r} is not defined (not in the program, not in the library)'
                       + (f'; did you mean {hint}?' if hint else ''))
    return out


def _did_you_mean(name, pool):
    import difflib
    c = difflib.get_close_matches(name, sorted(pool), n=2, cutoff=0.75)
    return ' or '.join(c) if c else None


def _sig_text(name, fn, method=False):
    try:
        sig = inspect.signature(fn)
        if method:
            ps = list(sig.parameters.values())[1:]
            sig = sig.replace(parameters=ps)
        return f'{name}{sig}'
    except (TypeError, ValueError):
        return name


def _bind(fn, node, method=False):
    """None if the call's arguments fit fn's signature (or cannot be judged), else the error text."""
    if any(isinstance(a, ast.Starred) for a in node.args) or any(k.arg is None for k in node.keywords):
        return None
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return None
    args = [None] * (len(node.args) + (1 if method else 0))
    kws = {k.arg: None for k in node.keywords}
    try:
        sig.bind(*args, **kws)
    except TypeError as e:
        msg = str(e)
        if method:                                   # the count includes self: say it as the program wrote it
            msg = msg.replace('positional arguments but', 'positional arguments (counting the robot) but')
        return msg
    return None


def _robot_names(tree):
    """Names that hold the robot: the first parameter of every function whose first parameter is called r/robot,
    and of run()."""
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.args.args:
            a0 = n.args.args[0].arg
            if n.name == 'run' or a0 in ('r', 'robot'):
                out.add(a0)
    return out or {'r'}


def check(src, lib):
    """List of violations (empty = passes) for a program written on library `lib` (e.g. 'lib5')."""
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return [f'syntax error: {e}']
    libs = {lib}
    out = []
    try:
        out += _undefined(src, tree, libs)
    except Exception as e:                           # the check must never be the failure
        out_ = f'(pre-run check: the name check could not run: {type(e).__name__})'
        print(out_, file=sys.stderr)
    bound = _Bound()
    bound.visit(tree)
    star = any(isinstance(n, ast.ImportFrom) and n.module == lib and any(a.name == '*' for a in n.names)
               for n in tree.body)
    explicit = {a.asname or a.name: a.name for n in tree.body if isinstance(n, ast.ImportFrom) and n.module == lib
                for a in n.names if a.name != '*'}
    names = lib_names(lib)
    api = robot_api()
    rnames = _robot_names(tree)
    for node in ast.walk(tree):
        line = getattr(node, 'lineno', '?')
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in rnames:
            if node.attr not in api and not node.attr.startswith('_'):
                hint = _did_you_mean(node.attr, set(api))
                out.append(f'line {line}: {node.value.id}.{node.attr} is not part of the robot API'
                           + (f'; did you mean {node.value.id}.{hint}?' if hint else ''))
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        if isinstance(f, ast.Name):
            nm = f.id
            if nm in explicit:
                obj = names.get(explicit[nm])
            elif star and nm in names and nm not in bound.names:
                obj = names[nm]
            else:
                continue
            if obj is None or not callable(obj) or isinstance(obj, type(ast)):
                continue
            if getattr(obj, '__module__', '') in ('numpy', 'builtins') or type(obj).__name__ == 'ufunc':
                continue
            err = _bind(obj, node)
            if err:
                out.append(f'line {line}: {nm}(...): {err}. The signature: {_sig_text(nm, obj)}')
        elif isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in rnames:
            m = api.get(f.attr)
            if m is None:
                continue
            err = _bind(m, node, method=True)
            if err:
                out.append(f'line {line}: {f.value.id}.{f.attr}(...): {err}. The signature: '
                           f'{f.value.id}.{_sig_text(f.attr, m, method=True)}')
    seen, uniq = set(), []
    for v in out:
        if v not in seen:
            seen.add(v)
            uniq.append(v)
    return uniq


def _audit(root):
    """Run the check on every program of milestones 3-4 and set it against what happened when it ran."""
    import glob
    import os
    import re
    rows = []
    for p in sorted(glob.glob(os.path.join(root, 'runs', '*', '*', '*', 'rep*', 'program_*.py'))):
        cond = p.split(os.sep)[-5]
        lib = {'text_v4': 'lib4', 'text_v5': 'lib5', 'text_v4c': 'lib4', 'text_v6': 'lib6', 'text_v61': 'lib61', 'text_v5r': 'lib5'}.get(cond, 'lib3')
        src = open(p).read()
        if f'from {lib} import' not in src:
            continue
        v = check(src, lib)
        k = re.search(r'program_(\d+)\.py$', p).group(1)
        fb = os.path.join(os.path.dirname(p), f'feedback_{k}.txt')
        fbt = open(fb).read() if os.path.exists(fb) else ''
        static_fail = 'failed the static check' in fbt
        crash = re.findall(r"(NameError|TypeError|AttributeError)[^\n]{0,160}", fbt)
        rows.append(dict(path=os.path.relpath(p, root), flagged=v, static_fail=static_fail, crash=crash[:3]))
    return rows


if __name__ == '__main__':
    import json
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    if sys.argv[1:2] == ['--audit']:
        rows = _audit(here)
        json.dump(rows, sys.stdout, indent=1)
    else:
        print('\n'.join(check(open(sys.argv[1]).read(), sys.argv[2])) or 'ok')
