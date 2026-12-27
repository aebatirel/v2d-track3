"""The goal of the chest as the camera sees it (from the task text; written by hand, not by a model). In the shut chest the cube cannot be seen:
it must be nowhere else."""


def check(r, sc, first):
    lid = sc.find('lid')
    if lid is None or lid.open is not None:
        return 'lid_open'
    if any(p.length < 0.032 and p.id != lid.id for p in sc.all('block')):
        return 'cube_outside'
    return None
