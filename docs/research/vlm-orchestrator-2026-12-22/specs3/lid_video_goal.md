# Task: do what the person in the video does

What to do is shown only by the video at the end of this description.

## Scene (randomised each time)

- **Pot:**
  - a straight-walled pot, radius 42-54 mm (outer), height 35-50 mm, wall 3 mm, open at the top, mass 0.6 kg;
  - it stands 15-20 cm from the arm's base axis, at an azimuth between -35 and +5 degrees;
  - it is free to move on the table.
- **Lid:** a flat plate, 4 mm thick, overhanging the pot's outer wall by 3 mm.
  - Under the plate, a skirt 8 mm deep fits inside the pot with a 3 mm radial gap to the wall. The skirt leans 20°
    inward, giving a 2.9 mm lead-in.
  - On top, a cylindrical knob at the centre, radius 9-13 mm, height 15-22 mm, dark grey.
  - Lid mass 50-140 g. At the start, the lid sits on the pot, off centre by up to 2.4 mm within the skirt's play.
- **Physics:** friction coefficient 0.5-1.0.
- **Camera:** looks down at the workspace from a fixed pose. Its calibration error is a few mm.

## Required checkpoint

If, in the demonstration, a part is set down on the table and later picked up again: when your robot has set it
down on the table and released it, before it picks it up again, call `r.checkpoint('aside', target=xy)`. Here `xy`
is where you meant to put that part's centre (2 numbers, metres). The judge records the part's position at that
moment.

## The video

A person, filmed by a camera on their head. 12 frames, evenly spaced over 17.1 s (t = 0.00, 1.55, 3.10, 4.65, 6.20, 7.75, 9.35, 10.90, 12.45, 14.00, 15.55, 17.10 s). The frames follow this text, in order.

The person's objects, their sizes and where they stand differ from your scene's: match them by what they are for.
**Do with the parts in your scene what the person does with theirs, so that your scene ends the way the person's
ends.**

[[FRAMES]]

## `sk`

Not used in this task: `run` still receives it, but it holds nothing you need.

Reply with the complete program in a single ```python code block (the whole module, not a diff), and a line
`ACTION: TEST` or `ACTION: SUBMIT` after the block. A reply without an action line is treated as `ACTION: SUBMIT`.
Short reasoning outside the block is fine. Do not ask questions; make reasonable engineering choices and state them
in comments.
