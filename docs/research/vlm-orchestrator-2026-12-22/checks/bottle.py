"""The goal of the bottle as the camera sees it (from the task text; written by hand, not by a model): something as tall as the bottle stands on the
coaster, and the cube is somewhere else."""
import numpy as np


def check(r, sc, first):
    cube = next((p for p in first.all('block') if p.on is not None), None)
    at = np.asarray(cube.on.center if cube is not None else [0.25, 0.0], float)[:2]
    P = sc.P_all[np.linalg.norm(sc.P_all[:, :2] - at, axis=1) < 0.035]
    neck = P[P[:, 2] > 0.078][:, :2]                                # the camera sees one side only: on the thin neck that shifts the middle least
    if len(neck) < 30:
        return 'bottle_not_standing'
    off = float(np.linalg.norm((np.percentile(neck, 2, axis=0) + np.percentile(neck, 98, axis=0)) / 2 - at))
    return 'bottle_off_centre' if off > 0.013 else None
