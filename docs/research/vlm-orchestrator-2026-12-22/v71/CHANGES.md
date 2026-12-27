# Library v7.1: what changed against v7 (frozen in lib7/)

Use it with `--lib v71` in `run_trials10.py`. Same functions, same document (`lib7/API_v7.md`), one new label (`blocked`, from `put`).

| Fault in v7 | Seen as | Now |
|---|---|---|
| Closing a lid at the edge of the reach: the point above the knob is 3 to 12 mm too far with the hand upright | `unreachable` | on its way down to a knob the hand may lean |
| A second look after opening a chest mixes up chest and lid | names change, `perception` | the shut lid is remembered and recognised in every look |
| An open box is sometimes read as a dish rack, the block inside disappears | the program grips the 8 cm lid and drags the box away | what a lid was slid off is a box in every look |
| A lid at its end stop pulls the box along by 1 cm and is called "stuck" | `stuck` although it is open | only a box that is gone from the first part of the way was dragged |
| A grasp that missed or let a part slip is chosen again, although the document promises another side | `grasp_miss`, `dropped`, several times | such grasps are remembered, the next one comes from another side (parts and paths) |
| No way round an open lid found: carried over it out of reach, the lid stops the hand, `put` lets go 6 cm off | nothing reported, the cube lies outside | more ways and two more heights tried; `put` measures where the hand is: more than 2 cm off, it keeps the part and returns `blocked` |
