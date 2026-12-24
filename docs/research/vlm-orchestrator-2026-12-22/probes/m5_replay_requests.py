"""Milestone 5 regression test of run_vlm.dev: replays saved sessions (their model replies and trial results; no
model calls, no simulation) through a copy of the runner in a temporary folder and compares every request it builds
with the saved one. Usage: python3 probes/m5_replay_requests.py <run_vlm.py to test> [<session folder> ...]"""
import argparse, glob, importlib.util, json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp()
for n in os.listdir(HERE):
    if n not in ('runs', 'run_vlm.py', '__pycache__'):
        os.symlink(f'{HERE}/{n}', f'{T}/{n}')
os.makedirs(f'{T}/runs'); shutil.copy(sys.argv[1], f'{T}/run_vlm.py'); sys.path.insert(0, T)
spec = importlib.util.spec_from_file_location('run_vlm', f'{T}/run_vlm.py'); R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)
R.wait_turn = lambda *a, **k: None
words = lambda ms: sorted(w.strip('(),{}') for m in ms for w in m['content'].split())
size = lambda ms: sum(len(m['content']) for m in ms)
for d in [os.path.abspath(x) for x in sys.argv[2:]] or sorted(glob.glob(f'{HERE}/runs/text_v5/*/*/rep*') + glob.glob(f'{HERE}/runs/text_v4c/*/*/rep*')):
    cond, _, task, rep = d.split('/')[-4:]
    def call(model, msgs, frames, path, d=d):
        p = f'{d}/{os.path.basename(path)}'
        if not os.path.exists(p):
            raise SystemExit('replay: no more saved replies')
        return json.load(open(p))
    def trials(task, program, seed0, n, out, d=d):
        p = f'{d}/{os.path.basename(out)}/trials.jsonl'
        rs = sorted((json.loads(l) for l in open(p)), key=lambda r: r['seed']) if os.path.exists(p) else []   # as run_trials
        if len(rs) < n:
            raise SystemExit('replay: trials not finished')
        return rs, 0
    R.call_model, R.run_trials = call, trials
    so, sys.stdout = sys.stdout, open(os.devnull, 'w')
    try:
        R.dev(argparse.Namespace(model='gemini/gemma-4-31b-it', task=task, cond=cond, rep=int(rep[3:])))
    except SystemExit:
        pass
    finally:
        sys.stdout = so
    new = f"{T}/runs/{d.split('/runs/')[1]}"; same, diff = 0, []
    for f in sorted(glob.glob(f'{new}/request_*.json'), key=lambda p: int(p.split('_')[-1][:-5])):
        o = f'{d}/{os.path.basename(f)}'
        if not os.path.exists(o): continue
        a, b = json.load(open(o)), json.load(open(f))
        if a == b or words(a) == words(b): same += 1        # same words: tied failure labels in another set order
        else: diff.append(f'{os.path.basename(f)}: {size(a)} -> {size(b)} characters')
    print(f'{task} {cond} {rep}: {same} requests identical, {len(diff)} differ {diff}')
shutil.rmtree(T)
