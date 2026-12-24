"""Milestone 5 driver (PLAN.md, milestone 5, "Runs and predictions"): 27 dev sessions of Gemma 4 31B, task text,
3 per cell: the four held-out tasks on library v5 (text_v5) and on v4 (text_v4c, the control), and rack on v5.
Then each counted session's best submission is scored once on its task's 100 final scenes.

    nohup python3 -u drive_m5.py > runs/m5_driver.log 2>&1 &

- 4 sessions at a time (the model calls are serialized by run_vlm.py's cross-run queue, one per 62 s); the next
  session goes to the cell with the fewest sessions so far (ties in CELLS order), so the reps go round-robin and
  quota trouble spreads over the cells.
- A counted session: its state.json has `finished`, no `stopped` (the runner stopped it on a failed model call) and
  no ABORTED.md. Anything else is kept, marked with ABORTED.md (why), not counted, and the cell gets another rep.
  A container restart kills the driver: run it again and it resumes (unfinished folders get ABORTED.md).
- After its session, a worker runs the final (one final at a time, so 100-scene finals do not crowd the CPUs; the
  trials' limit is wall-clock). A final interrupted by a restart is moved aside and run again from the start (its
  seeds were never used for anything).
- The driver stops a cell after 3 aborted sessions, and stops starting sessions after 4 aborts in a row (a quota
  exhausted for the day, a service outage): run it again later.
"""
import glob
import json
import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = 'gemini/gemma-4-31b-it'
SLUG = 'gemini__gemma-4-31b-it'
CELLS = [('toybox', 'text_v5'), ('toybox', 'text_v4c'), ('bridge', 'text_v5'), ('bridge', 'text_v4c'),
         ('stove', 'text_v5'), ('stove', 'text_v4c'), ('corner', 'text_v5'), ('corner', 'text_v4c'),
         ('rack', 'text_v5')]
NEED = 3
PARALLEL = int(os.environ.get('M5_PARALLEL', 4))
MAX_ABORTS_CELL = 3
MAX_ABORTS_ROW = 4
PY = sys.executable
RUNNER = os.environ.get('M5_RUNNER', f'{HERE}/run_vlm.py')     # a fake runner for the driver's own test

lock = threading.Lock()
final_lock = threading.Lock()
running = {c: 0 for c in CELLS}
reserved = set()
aborts_row = [0]


def log(msg):
    with lock:
        print(f'{time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())} {msg}', flush=True)


def cell_dir(cell):
    task, cond = cell
    return f'{HERE}/runs/{cond}/{SLUG}/{task}'


def reps(cell):
    out = []
    for d in glob.glob(f'{cell_dir(cell)}/rep*'):
        try:
            out.append(int(os.path.basename(d)[3:]))
        except ValueError:
            pass
    return sorted(out)


def status(d):
    """'counted', 'aborted' or 'unfinished' (no state, or a session not ended)."""
    if os.path.exists(f'{d}/ABORTED.md'):
        return 'aborted'
    try:
        st = json.load(open(f'{d}/state.json'))
    except (OSError, ValueError):
        return 'unfinished'
    if 'finished' not in st:
        return 'unfinished'
    return 'aborted' if st.get('stopped') else 'counted'


def mark_aborted(d, why):
    open(f'{d}/ABORTED.md', 'w').write(
        f'# Aborted, not counted\n\n{why}\n\nMarked by drive_m5.py at {time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())}. '
        f'The cell gets another rep (PLAN.md, milestone 5).\n')


def counts(cell):
    c = a = 0
    for k in reps(cell):
        s = status(f'{cell_dir(cell)}/rep{k}')
        c += s == 'counted'
        a += s == 'aborted'
    return c, a


def needs_final(d):
    st = json.load(open(f'{d}/state.json'))
    return st.get('best_reply') is not None and 'final' not in st


def run_final(cell, k):
    d = f'{cell_dir(cell)}/rep{k}'
    task, cond = cell
    with final_lock:
        if not needs_final(d):
            return
        if os.path.exists(f'{d}/final'):            # interrupted by a restart: run it again from the start
            aside = f'{d}/final_interrupted_{int(time.time())}'
            os.rename(f'{d}/final', aside)
            if os.path.exists(f'{d}/final.log'):
                os.rename(f'{d}/final.log', aside + '.log')
            log(f'final {task} {cond} rep{k}: an interrupted final moved to {os.path.basename(aside)}')
        log(f'final {task} {cond} rep{k}: start')
        with open(f'{HERE}/runs/final_{task}_{cond}_rep{k}.log', 'w') as lf:
            subprocess.run([PY, '-u', RUNNER, 'final', '--run', d], cwd=HERE, stdout=lf, stderr=subprocess.STDOUT)
        st = json.load(open(f'{d}/state.json'))
        log(f'final {task} {cond} rep{k}: {st.get("final", {}).get("success")}/{st.get("final", {}).get("n")} '
            f'{st.get("final", {}).get("failures")}')


def pick():
    """The next (cell, rep) to run, or None."""
    with lock:
        if aborts_row[0] >= MAX_ABORTS_ROW:
            return None
        best = None
        for cell in CELLS:
            c, a = counts(cell)
            if c + running[cell] >= NEED or a >= MAX_ABORTS_CELL:
                continue
            if best is None or c + running[cell] < best[1]:
                best = (cell, c + running[cell])
        if best is None:
            return None
        cell = best[0]
        k = max(reps(cell) + [r for (c_, r) in reserved if c_ == cell] + [0]) + 1
        running[cell] += 1
        reserved.add((cell, k))
        return cell, k


def session(cell, k):
    task, cond = cell
    d = f'{cell_dir(cell)}/rep{k}'
    log(f'dev {task} {cond} rep{k}: start')
    with open(f'{HERE}/runs/dev_{task}_{cond}_rep{k}.log', 'w') as lf:
        p = subprocess.run([PY, '-u', RUNNER, 'dev', '--model', MODEL, '--task', task, '--cond', cond, '--rep', str(k)],
                           cwd=HERE, stdout=lf, stderr=subprocess.STDOUT)
    s = status(d) if os.path.isdir(d) else 'unfinished'
    if s == 'counted':
        aborts_row[0] = 0
        st = json.load(open(f'{d}/state.json'))
        log(f'dev {task} {cond} rep{k}: done, {st.get("tests")} tests, {st.get("submits")} submits, '
            f'best reply {st.get("best_reply")}')
    else:
        aborts_row[0] += 1
        os.makedirs(d, exist_ok=True)
        try:
            why = json.load(open(f'{d}/state.json')).get('stopped') or f'runner exit code {p.returncode}'
        except (OSError, ValueError):
            why = f'runner exit code {p.returncode}, no state.json'
        if not os.path.exists(f'{d}/ABORTED.md'):
            mark_aborted(d, f'The session did not end normally: {why}.')
        log(f'dev {task} {cond} rep{k}: ABORTED ({why}); aborts in a row {aborts_row[0]}')
    with lock:
        running[cell] -= 1
        reserved.discard((cell, k))
    if s == 'counted':
        run_final(cell, k)


def worker():
    while True:
        job = pick()
        if job is None:
            return
        session(*job)


def main():
    rev = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=HERE, capture_output=True, text=True).stdout.strip()
    log(f'start: repo {rev}, {PARALLEL} at a time, {len(CELLS)} cells x {NEED}')
    for cell in CELLS:                               # resume: what a killed driver left behind
        for k in reps(cell):
            d = f'{cell_dir(cell)}/rep{k}'
            if status(d) == 'unfinished':
                mark_aborted(d, 'The session was interrupted (the driver or the container stopped) before it ended.')
                log(f'resume: {cell[0]} {cell[1]} rep{k} was unfinished: ABORTED.md')
    for cell in CELLS:                               # finals that a killed driver did not finish
        for k in reps(cell):
            d = f'{cell_dir(cell)}/rep{k}'
            if status(d) == 'counted' and needs_final(d):
                run_final(cell, k)
    ts = [threading.Thread(target=worker) for _ in range(PARALLEL)]
    for t in ts:
        t.start()
        time.sleep(5)
    for t in ts:
        t.join()
    for cell in CELLS:
        c, a = counts(cell)
        log(f'cell {cell[0]} {cell[1]}: {c} counted, {a} aborted')
    log('all done' if all(counts(c)[0] >= NEED for c in CELLS) else 'stopped before all cells were done')


if __name__ == '__main__':
    main()
