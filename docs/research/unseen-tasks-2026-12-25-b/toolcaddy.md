# toolcaddy: the tin into the caddy, the caddy onto the shelf

**Task.** A small wooden tool caddy (an open box with a handle bar across its middle, on a post at either side) stands
on the table; the bar divides the box's opening into two compartments. Beside it lie a small rectangular tin and a low
flat shelf (a slab fixed to the table). Put the tin into the caddy (either compartment) and set the caddy down on the
shelf, wholly on it, by carrying it by its handle bar. The order is free.

**What makes it hard.** The caddy's box is too wide to grip (11.4-12.2 x 8.6-9.2 cm): only the bar can be gripped. The bar
and its posts are in the way of the hand that brings the tin. The tin fits a compartment only with its long side along
the caddy.

| Part | Size (random in the range) |
|---|---|
| Caddy (free body) | box 11.4-12.2 cm long, 8.6-9.2 cm wide, walls' top 2.5-3.1 cm, walls and floor 4 mm; 100-180 g |
| Handle bar | across the caddy's width at the middle of its length; 10-13 mm wide, 10 mm high, top 6.2-6.9 cm; posts 12 mm wide |
| Tin (free body) | 3.5-3.8 x 2.4-2.7 cm, 2.2-3.0 cm high; 30-70 g |
| Shelf (fixed) | 2.6-3.6 cm longer and wider than the caddy, 1.0-1.7 cm high |

Friction 0.5-0.9 (tin, caddy); shelf 0.7. The caddy (15-18.5 cm from the base) is on one side of the arm and the shelf
on the other, sides swapped at random; every yaw is random; the tin is anywhere 13-21 cm from the base, at least 4.5 cm
from both. Camera and calibration error as in the example tasks. `SKILL` is empty.

**Success (final state, after 0.8 s of standing still).** The tin's centre is inside the box, below the walls' top; the
caddy's underside is within 3 mm of the shelf's top at all four corners, tilted less than 3 deg; no corner is more than
2 mm over the shelf's edge (so 13-18 mm of placing error is allowed at zero turn, less when turned).
**Failure labels:** the program's own; `tipped`, `tin_not_in`, `not_on_shelf`, `overhang`.
