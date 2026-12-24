# Milestone 5 task texts

- `common5.md`: `specs4/common4.md` with the library named `API_v5.md` / `lib5` and its one-sentence description
  extended to v5's additions (parts keep their identity, block sides, holes, side features, sliding; no
  task-specific word). Written before the v5 freeze. The v4 control (`text_v4c`) uses `specs4/common4.md`
  unchanged. Neither text mentions the pre-run check; both conditions run it (each against its own library).
- Rack on v5 uses `specs3/rack.md` unchanged (it names no library).
- `toybox.md`, `bridge.md`, `stove.md`, `corner.md`: byte-identical copies of `sealed/m5_tasks/<task>.md` (the
  sealed builder's texts), copied after the library v5 freeze (4da2544f). Reviewed against the task modules'
  samplers and scorers (sizes, ranges, masses, frictions, colours, clearances, thresholds, label order and
  measurements): no factual error found, nothing changed. As in milestone 4's texts, the label tables do not list
  `time_limit` (the common text says a motion past 60 s raises `TimeoutError`).
- Labels checked against PLAN.md's definitions: toybox (lid by its knob, a part into a container, covering with an
  orientation) and bridge (placing, stacking across two supports) are near: every step is a dev step kind, with new
  objects and a new combination. stove (turning a rotary knob about its axis) and corner (pushing a box that cannot
  be grasped into a corner) are far: each has a step kind no dev task has.
