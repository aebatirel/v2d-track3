# Task: do what the person in the video does

What to do is shown only by the video at the end of this description.

## Parts (both boards the same size in a given scene)

- **Two flat boards with half-height slots.**
- **Board size:** height H 38-45 mm, length 1.6-1.8 x H, thickness 7 mm. Board B weighs 8-20 g.
- **The slots:**
  - each board has one slot at the middle of its length;
  - 9 mm wide (1 mm clearance per side for the other board), H/2 deep;
  - a 3 mm, 45° lead-in at the slot's mouth.
  - **Board A's slot opens at its top edge. Board B's slot opens at its bottom edge.**

## Scene (randomised each time)

- **Board A:**
  - stands upright in a fixture: blocks at both ends of A, on both faces;
  - it cannot move or tip, and only its top part is free to the slot;
  - it is 15-19 cm from the arm's base axis, at an azimuth between -30 and +5 degrees;
  - any orientation about the vertical.
- **Board B:**
  - stands upright, slot down, in a holder: 8 mm high walls on both faces, 1.5 mm play (it comes out only straight
    up);
  - it is 14-18 cm from the base axis, 0.55-0.8 rad of azimuth to one side of A (chosen at random);
  - any orientation about the vertical.
- **Physics:** friction coefficient 0.5-0.9.
- **Camera:** looks down at the workspace from a fixed pose. Its calibration error is a few mm. Seen from above, each
  board is a thin straight top edge; A's top edge has a gap (its slot).

## The video

A person, filmed by a camera on their head. 12 frames, evenly spaced over 13.7 s (t = 0.00, 1.25, 2.50, 3.75, 5.00, 6.25, 7.45, 8.70, 9.95, 11.20, 12.45, 13.70 s). The frames follow this text, in order.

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
