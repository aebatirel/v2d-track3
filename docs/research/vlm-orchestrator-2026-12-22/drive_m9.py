"""Milestone 9 driver (PLAN.md, "Milestone 9", Sessions): 18 sessions of Gemma 4 31B, task text only, 3 per cell: slidebox, chest and bottle on library v7
with its general step (text_v7) and without (text_v7x, examples alone). Everything else as drive_m5.py, whose code this uses: 4 sessions at a time,
round-robin over the cells, aborted sessions kept and repeated, one final of 100 scenes per counted session, resumable. Stops after 4 aborts in a row.

    nohup setsid python3 -u drive_m9.py >> runs/m9_driver.log 2>&1 < /dev/null &
"""
import time
import drive_m5 as D

D.CELLS = [(t, c) for t in ('slidebox', 'chest', 'bottle') for c in ('text_v7', 'text_v7x')]
D.running = {c: 0 for c in D.CELLS}
D.RUNNER = f'{D.HERE}/run_vlm9.py'


def mark_aborted(d, why):
    open(f'{d}/ABORTED.md', 'w').write(f'# Aborted, not counted\n\n{why}\n\nMarked by drive_m9.py at '
                                       f'{time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())}. The cell gets another rep (PLAN.md, milestone 9).\n')


D.mark_aborted = mark_aborted
if __name__ == '__main__':
    D.main()
