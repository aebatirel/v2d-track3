# Prompt for the local Claude Code session that drives the arm

Paste everything below the line into the Claude Code session on the laptop that is connected to the SO-101. That
session is the one that ran the kit's real-arm programs before.

---

We are running the real pen trace on the SO-101. The plan and kit were built in the cloud session, in the
repository `aebatirel/v2d-track3`, branch `claude/upbeat-cray-58zfyl`, folder `docs/research/pen-trace-2026-12-21/`.

**Read first:**
- `RUN.md` (the run sheet);
- `PLAN.md` (the experiment and its pre-registered predictions P1–P5);
- the docstring at the top of `pen.py`;
- the repository's `STATUS.md` and `CLAUDE.md`.

The working rules in that CLAUDE.md apply here too.

## Setup

1. Get the code without changing anything else:
   - clone or pull `aebatirel/v2d-track3` and check out `claude/upbeat-cray-58zfyl`;
   - so101-viz stays read-only (`~/Documents/Code/so101-viz`, kit `v2d_demo`): do not edit, commit or pull it
     without asking me.
   - Note the kit's commit (`git -C ~/Documents/Code/so101-viz rev-parse --short HEAD`). The kit was built against
     86b9dcc; if it differs, tell me before any motion.
2. Use the same Python and folder as the kit's own programs (REAL_RUN.md):
   - `PY=~/Documents/Code/lerobot/.venv/bin/python`;
   - `cd ~/Documents/Code/so101-viz/v2d_demo`;
   - `PEN=<v2d-track3 checkout>/docs/research/pen-trace-2026-12-21/pen.py`.
3. Run `$PY $PEN --check` and show me the output.
   - If a package is missing (e.g. `cv2.aruco`), tell me what you would install and where. Install nothing without
     my OK.
4. Run the rehearsal on the simulated arm: `$PY $PEN --sheet V --sim --sim-offsets 1 --sim-seed 2`.
   - It should end with round-2 copies of about 0.03–0.12 mm, the same as in `results/pen_sim/V_off1_seed2_b/`.
   - Tell me if it does not.
5. Run the dry run on the real arm: `$PY $PEN --sheet V`. Nothing moves. Show me the plan summary.

## The session

- **Motion only on my word.** Before every command that moves the arm (`--execute`, `--rest --execute`), ask me in
  chat and wait for my "go".
- **Prompts.** Run it in a terminal I can type into. If you run it yourself, relay every prompt to me word for
  word, and type only what I answer. The program asks for:
  - `yes` before moving;
  - Enter when the holder is in;
  - `t` or Enter at each touch-off step: only I can see whether the pen touches;
  - the photo path;
  - Enter to open the jaws and to fold.
- **Photos.** I take them with the phone and AirDrop them to the Mac. Give the program the file path. HEIC is fine.
- **Stops.** If the program stops (a check fails, Ctrl-C, a stall):
  - do not retry on your own;
  - show me the message and the end of the run log;
  - the arm holds where it is; the way back is `$PY $PEN --rest --execute`, with my go.
- **Order:**
  1. sheet V (`--sheet V --execute`);
  2. sheet W (`--sheet W --execute`);
  3. sheet V again on a fresh sheet.

  Each run starts with the arm at rest and the holder out.
- **Problems.** If something looks wrong — the jaws stop far from 12 mm, the pen does not touch at any touch-off
  step, the overlay's traces miss the ink, the arm comes near the table or the holder — stop and tell me. Do not
  work around it in code during the session. A change to the kit or the plan is a separate decision, and it must
  be committed before the run that uses it.

## Afterwards: save and report

1. **Copy the runs.** Copy each run folder (`home_calib/runs/<time>_pen_<sheet>/`, in the kit folder) to
   `docs/research/pen-trace-2026-12-21/results/real_<date>/<time>_pen_<sheet>/`.
   - Keep `run.json` and gzip it if it is over a few MB.
   - Keep the `photo*_r*.json` measurements and the overlay pictures.
   - Keep downscaled copies of the photos: about 2000 px wide, JPEG.
   - Full-size photos go to the HF store (`HF_STORE` in `ops/config.env`) if it exists, never to git. Otherwise
     leave them on the laptop and say where they are.
2. **Write `results/real_<date>/README.md`:**
   - exact commands;
   - machine;
   - the kit commit and this repository's commit;
   - the jaw gap the grip stopped at;
   - the touch-off results;
   - each line's round-1 error;
   - the corrections' predicted errors;
   - the round-2 copies against their predictions;
   - the slip check;
   - anything that went wrong.

   Compare with PLAN.md's P1–P5 and with the simulation (`results/pen_sim/`). Mark which numbers are measured and
   which are estimates.
3. **Update the records.** Add an entry to `STATUS.md` and a dated entry to `docs/work-log.md`.
4. **Commit and push to `claude/upbeat-cray-58zfyl`:**
   - commit only the results, README and status files;
   - no secrets, no full-size photos;
   - end the commit message with the attribution lines your session uses.
5. **Report.** Give me a short summary in chat: the numbers, the overlays' paths, and what you would change next.
