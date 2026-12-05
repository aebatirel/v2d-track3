# N1f CPU tests (written 2026-12-05 before any GPU run; see `../../stepN1f_prereg.md`)

- `mock_loop4.py`: perc2's main loop and HAND_RECOVER pass with a fake FoundationPose. Run through `mock_accept.py`, which
  sets ACCEPT_M to 8 cm so the fake carried pose is accepted.
  - Usage: `python mock_accept.py mock_loop4.py INPUTS.json OUT_DIR PERC2_N1E.py`.
  - INPUTS.json key '23' gives the stored G1 ep 23 track (`g1`) and the G1 hands (`hands`). These come from the HF store.
  - PERC2_N1E.py is `git show 65be930c:pipeline/perc2.py`.
  - It checks:
    - flags off: equal to N1e;
    - REC_BACK: the forward pass is unchanged;
    - REC_CONTINUE: call order, depth masking, holds and stop at the next event;
    - no-harm: equal when no event fires.
  - Output: `mock_loop4_output.txt` (all checks pass).
- `seed_test.py`: FP_SEED with a stand-in constructor that draws the diameter as FoundationPose's
  `compute_mesh_diameter` does. Output: `seed_test_output.txt`.
- `diam_table.py`: the diameters logged by step 3 and N1e per (episode, big mesh), against the seed-0 prediction.
  Output: `diam_table.json`; it gives the twin list of H-seed2.
