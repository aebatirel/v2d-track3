# Task: put the marker away in the drawer

Open the drawer of a small cabinet, put the marker that lies on the table into the drawer, and close the drawer
again, without dragging the cabinet over the table.

## Scene (randomised each time)

- **Cabinet:** a small wooden cabinet with one drawer, standing on the table with its front turned towards the arm.
  - A closed box 10-12 cm deep (from front to back) and 5.0-5.6 cm tall; its width is the marker's length + 3.1-4.1
    cm (10.7-13.8 cm). Top, bottom, back and side walls 5 mm thick. The drawer fills the whole front.
  - Mass 1.5-2.5 kg. It is not fixed: pulling or pushing it hard enough drags it over the table.
  - The middle of its front is 19-22 cm from the arm's base axis, at an azimuth between -35 and +10 degrees; the
    front faces the base within 20 degrees.
  - One colour, at random: light wood, off-white, dark wood or sage green; the drawer a little darker.
- **Drawer:** slides straight out of the cabinet's front, perpendicular to it, from fully in to an end stop 7.0-8.5 cm
  out. At the start it is closed (in about half the scenes) or open by up to 5 mm.
  - A front panel 6 mm thick, as large as the cabinet's front, with a round knob in its middle (at mid-height):
    12-15 mm across, sticking out 18-22 mm, dark brown.
  - Behind the panel an open tray (floor and walls 4 mm thick) runs through the cabinet: its inside is 8.7-10.7 cm
    long (from the panel back) and the marker's length + 1-2 cm wide; its floor is 1 cm above the table and its walls'
    tops 9 mm below the cabinet's top. Only the part that is out of the cabinet is open from above.
  - The slide has dry friction (0.5-2.0 N) and damping (1-5 N per m/s); the drawer weighs 80-150 g.
- **Marker:** a thick felt-tip marker (a plain cylinder) lying on its side on the table.
  - 1.8-2.4 cm across; its length is the drawer's run + 0.6-1.2 cm (7.6-9.7 cm): longer than the part of the drawer
    that comes out, so it does not go in lengthwise.
  - Mass 10-30 g. Blue, red, green or black.
  - It lies 13-20 cm from the arm's base axis, at an azimuth between -55 and +30 degrees, its axis at a random angle,
    clear of the cabinet with its drawer fully out (its centre at least half its length + 4.5 cm away).
- **Physics:** marker friction coefficient 0.5-0.9.
- **Camera:** looks down at the workspace from a fixed pose. Its calibration error is a few mm.

## Scoring (after `run` returns)

The arm then holds still for 0.5 s more, and the scene is judged.

**Success** needs all of:
- the drawer is closed: within 4 mm of fully in;
- the marker is inside the drawer's tray: seen from above, its centre and both of its ends inside the tray's inside
  (1 mm tolerance), and its centre's height between 3 mm below the tray's floor and the tray walls' top;
- the cabinet has not been dragged: it moved less than 15 mm and turned less than 5 degrees.

**Failure labels:**

| Label | Meaning |
|---|---|
| `perception` | you return it |
| `unreachable` | you return it |
| `grasp_miss` | you return it |
| `cabinet_moved` | the cabinet moved 15 mm or more, or turned 5 degrees or more |
| `not_closed` | the marker is inside the drawer, but the drawer is open by more than 4 mm |
| `dropped` | the marker lies on the table more than 2 cm from where it lay at the start |
| `not_placed` | the marker lies on the table where it lay at the start (within 2 cm) |
| `not_inside` | the marker is anywhere else: e.g. on the cabinet, on a tray wall, caught between the drawer and the cabinet |
| `crash` | your program raised an exception |

The labels are checked in the order of the table (`cabinet_moved` first). A label you return is kept as the failure.

**Measurements reported:**
- `drawer_open_mm` (how far the drawer is out), `marker_in` (the marker is inside the tray: True or False),
  `marker_yaw_deg` (the marker's axis from the direction across the drawer), `cabinet_shift_mm` (how far the cabinet
  moved), `sim_time_s` (the simulated time when `run` returned).

## The video's numbers (`sk`)

`sk` is empty: there is no video for this task.
