"""Milestone 8 driver (PLAN.md, "Milestone 8", Sessions): 24 sessions of Gemma 4 31B, task text only, 3 per cell: the four new sealed tasks on
library v6.1 (text_v61) and on v5 (text_v5r, the control). Everything else as drive_m5.py, whose code this uses: 4 sessions at a time, round-robin
over the cells, aborted sessions kept and repeated, one final of 100 scenes per counted session, resumable. Stops after 4 aborts in a row (e.g. a
billing or quota refusal).

    nohup setsid python3 -u drive_m8.py >> runs/m8_driver.log 2>&1 < /dev/null &
"""
import json
import time
import drive_m5 as D

TASKS = list(json.load(open(f'{D.HERE}/m8_tasks.json')))           # near 1, near 2, far 1, far 2
D.CELLS = [(t, c) for t in TASKS for c in ('text_v61', 'text_v5r')]
D.running = {c: 0 for c in D.CELLS}


def mark_aborted(d, why):
    open(f'{d}/ABORTED.md', 'w').write(f'# Aborted, not counted\n\n{why}\n\nMarked by drive_m8.py at '
                                       f'{time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())}. The cell gets another rep (PLAN.md, milestone 8).\n')


D.mark_aborted = mark_aborted
if __name__ == '__main__':
    assert len(TASKS) == 4, TASKS
    D.main()
