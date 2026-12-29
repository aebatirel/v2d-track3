# Practice runs for the knock-in-a-flash repair (2026-12-29), panels 1-4

`kn0`-`kn5`: a hard knock (10-24 Ns) every 4.5-6 s, each inside a flash, 35 s, 23 knocks (`tools_knock/kk.sh`; names: panel_knock set). `knocks.txt`: what each knock did, iron on the metal only.
The scores (`*.json`) of kn0-kn5 were written with the old scoring, which also counted the iron in the air; `knocks.txt` does not.

| Folder | Arm | Worst on the metal | Over 5 mm |
|---|---|---|---|
| kn0 | arm of 28 December (d45c7180) | 45.2 mm | 3 of 23 |
| kn1 | keeps the motion sensor's speed when its place is found again; hovers 12 mm | 4.9 | 0 |
| kn2 | + laser readings judged with their neighbours (dropped: belief worse) | 8.3 | 1 |
| kn3 | + readings along the seam do not count for the plane; tilt goes back slowly | 7.1 | 1 |
| kn4 | + uncertainty per direction, with guessed numbers (**failed**: the believed place ran away by up to 58 mm, long waits; the iron on the metal stayed within 3.7) | 3.7 | 0 |
| kn5 | the same with measured numbers = the arm that was tested | 3.6 | 0 |

`whole/`: the final arm on whole panels, with a flash around every knock (`1f`...) and in the usual light.
The scripts in `tools_knock/` hold paths of the machine they ran on.
