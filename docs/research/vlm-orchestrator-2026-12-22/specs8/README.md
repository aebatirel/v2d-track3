# Milestone 8 task texts

- `jar.md`, `slidebox.md` (near), `chest.md`, `bottle.md` (far): byte-identical copies of `sealed/m8_tasks/<task>.md`, copied after the library v6.1 freeze (210d75ea).
- Reviewed against the task modules' samplers and scorers (sizes, ranges, masses, frictions, colours, clearances, thresholds, label order, measurements) and the shared constants
  in the kit's `sim/pour.py` and `sim/lid.py`: no factual error found, nothing changed. As before, the label tables do not list `time_limit`.
- Labels checked against PLAN.md: jar (pour by tilting; a lid by its knob) and slidebox (pull and push a slide by its knob; pick; stack) are near: every step is a dev step kind.
  chest (a lid about a horizontal hinge) and bottle (a lying part turned upright) are far: each has a step kind no dev task has.
- Both conditions get the same task text and the same common text apart from the library's name and capability paragraph (`specs61/`).
