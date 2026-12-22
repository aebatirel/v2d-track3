# Pen holder for the SO-101 gripper (v1)

A printed block that the arm's jaws clamp. A pen slides freely in its 45° sleeve and rests on the paper under its
own weight plus a binder clip's (PLAN.md, section 4). It was designed as a 3D build on claude.ai, "Pen holder for
the SO-101 gripper", which shows it in the jaws with a pen and clip:
https://claude.ai/artifact/LPnUUHqs3viAXh6kyeJFo7

| File | What |
|---|---|
| `pen_holder_v1_print.stl` | To print. The sleeve leans to the gripper's +y (pen.py's default, `side: 1` in `pen_holder.json`). It stands on the sleeve's end, mm, about 26 × 20 × 59 mm. |
| `pen_holder_v1_lean_minus_y_print.stl` | The mirror image, for `side: -1`. Print only one of the two. |
| `pen_holder_v1_gripper_frame.stl` | Not for printing. The same part in the gripper's frame, moved so that the origin is where the pen axis leaves the base: gripper (−2, 0, −117.5) mm. Use it to check the fit against the kit's model. |
| `holder.part.txt` | The parametric source (3D Builds format). Settings: pen barrel diameter `pen_d` (9.0 mm), bore clearance `fit` (0.35 mm), lean side `side`, tongue width `grip_w` (9.8 mm). |

## Dimensions (v1, from the source)

- **Pen axis.** It leaves the base at gripper (−2, 0, −117.5) mm and leans 45° toward the gripper's +y. These are
  the numbers `pen_kin.Holder` plans with (`axis_x`, `sleeve_z`, `neck_deg`). Change them only together.
- **Tongue.** It is clamped between the fingertips:
  - 9.8 mm wide between the fingertip faces and 13 mm deep along y;
  - in the kit's pad-to-pad measure the jaws then read about 12 mm (`jaw_gap` 0.012). pen.py checks that the jaws
    stop there, ±2.5 mm.
- **Seating.** The fixed fingertip stands on a ledge, which sets the depth. Two low lips either side of it stop the
  block turning about the jaws' closing axis.
- **Bore.**
  - Tube outside diameter: pen + 5 mm.
  - The bore is the barrel + 0.35 mm for 10 mm at each end and + 1.2 mm in between, so the pen slides under its own
    weight. Both mouths have a 0.6 mm chamfer.
- **Sleeve.** 35 mm below the base along the axis. Above the base the tube runs 24 mm to a flat seat, where the
  binder clip on the pen rests.
- **Material.** About 6.9 cm³ (8.6 g solid PLA; less at 40 % infill).

## Printing and fitting

- **Print settings.** PLA, 4 walls, 40 % infill. It stands upright on the sleeve's end; a 45° slope under the ledge
  lets it print without supports.
- **Measure the pen first.**
  - Measure the barrel with calipers. If it is not 9.0 mm, change `pen_d` and export a new STL (open the 3D build
    and ask for it), or tell the cloud session.
  - Then also edit `pen_d` in `home_calib/pen_holder.json`.
- **Fit check, by hand.** The pen must slide down under the clip's weight and must not wobble.
- **Clip.** Set it so that, hanging free, the pen tip sticks out 35 mm past the sleeve's lower end
  (`Holder.tip_out`: `l_tip` + `slack` − `sleeve_len`).
- **Tongue fit.** The tongue width comes from the kit's model of the jaws, not from the printed robot. If the jaws
  stop more than 2.5 mm from 12 mm on the real arm, pen.py refuses the grip:
  - measure the real fingertip gap when the jaws close on the tongue;
  - adjust `grip_w`, or `jaw_gap` in `pen_holder.json`.

## Caveats

- **Not tested on the real arm.** The geometry comes from the kit's model of the SO-101 jaws, not from a
  measurement of the printed robot. The fit, the grip's strength and the pen's slide are meant to work but have not
  been checked on the real parts.
- **The design should be checked before use.** It is an attachment for a low-force plotter task. Even so, have
  someone who knows the arm look it over before it runs unattended. Keep hands clear while the arm moves; Ctrl-C
  stops it.
- **Open choices** (also in RUN.md):
  - the clip below the barrel's end instead of above the sleeve;
  - the lean side;
  - a different pen.
