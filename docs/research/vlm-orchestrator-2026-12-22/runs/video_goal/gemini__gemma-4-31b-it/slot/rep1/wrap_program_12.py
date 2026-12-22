"""Runner's wrapper (condition video_goal): runs the model's program and logs what it returned, so that the
feedback can tell the program's own failure labels from the judge's. Logging changes nothing in the scene."""
import importlib.util

_spec = importlib.util.spec_from_file_location('model_program', '/home/user/v2d-track3/docs/research/vlm-orchestrator-2026-12-22/runs/video_goal/gemini__gemma-4-31b-it/slot/rep1/program_12.py')
_prog = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_prog)


def run(r, sk, **options):
    out = _prog.run(r, sk, **options)
    r.log('program_returned', label=None if out is None else str(out)[:40])
    return out
