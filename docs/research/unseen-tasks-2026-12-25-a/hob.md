# Hob: pan on the burner, knob on

**Task.** A flat table-top hob has one round burner plate near one end of its top and an upright bar-shaped knob near
the other end. The knob is off: its bar lies along the hob's short side. A small saucepan with a straight handle stands
on the table beside the hob. Put the pan on the burner, centred, its handle pointing away from the knob, and turn the
knob a quarter turn clockwise (seen from above), so that its bar lies along the hob's long side. The order is free. Do
not shove the hob.

**Facts a program may be told.** The burner plate stands 4 mm above the hob's top. The knob has no stop at a quarter
turn (it goes on to about 130 deg). There are no video numbers (`SKILL` is empty).

**Why it is more than pick and place.** The knob is turned in place, on an object that slides if pushed; the pan's
goal has an orientation, and the two hand actions work around each other (knob and pan are 9 cm apart).

**Success** (`finish`, 0.5 s after the program returned, measured in the hob's own frame), all of:
- the pan stands on the burner plate: bottom within 3 mm of its top, tilt at most 3 deg;
- the pan's axis is within 10 mm of the burner's centre;
- the handle points within 35 deg of straight away from the knob;
- the knob is 80-100 deg clockwise from off;
- the hob moved at most 10 mm and turned at most 4 deg.

Failure labels: the program's own label, else `hob_moved`, `pan_not_on_burner`, `pan_off_centre`, `handle_wrong`,
`knob_wrong`, in that order.

**Randomised per scene.**

| what | range |
|---|---|
| hob length x width x height | 16.5-18.0 x 10.0-11.2 x 2.2-3.0 cm |
| hob centre | 16.5-19.5 cm from the base axis, azimuth -30 to 20 deg |
| hob turn | long side square to the radius, +-15 deg; the knob at either end |
| hob mass, friction | 1.8-3.0 kg, 1.0 (rubber feet) |
| burner radius | 3.2-3.6 cm |
| knob bar | 3.4-4.2 cm long, 0.9-1.3 cm thick, 1.8-2.2 cm high, up to 3 deg from exactly off |
| knob friction | 0.008-0.025 N m |
| pan | radius 2.7-3.2 cm, height 4.4-5.4 cm, 50-120 g, friction 0.5-0.9 |
| pan handle | 2.8-3.6 cm long, 0.9-1.2 cm wide, 7 mm thick, any direction |
| pan place | 13-21 cm from the base axis, azimuth -65 to 60 deg, body and handle at least 3 cm from the hob |
| colours | hob and pan |
| camera calibration error | as in the example tasks (`true_camera`) |
