#!/usr/bin/env python3
"""Generate the project's custom footprints into spdif_delay.pretty/.

Usage: python3 gen_footprints.py
Footprints are generated, like the schematic. Edit this file, never the .kicad_mod files.

Sources for the geometry (none checked against a physical part yet):
  Cliff FCR684205R / FCR684205T: "PCB Layout For Electrical Circuit" and "Package Dimensions"
      pages of the Cliff datasheets (R v1.0 2016-07-28, T v2.1 2023-07-11). Both parts share one layout.
  Adafruit #6250 / #6251: pad positions parsed from Adafruit's Eagle board file,
      github.com/adafruit/Adafruit-PCM510x-I2S-DAC-PCB.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "spdif_delay.pretty")
P = 2.54


def text(kind, value, x, y, layer):
    return (f'  (fp_text {kind} "{value}" (at {x:.3f} {y:.3f}) (layer "{layer}")'
            f' (effects (font (size 1 1) (thickness 0.15))))')


def line(x1, y1, x2, y2, layer, w):
    return (f'  (fp_line (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f})'
            f' (stroke (width {w}) (type solid)) (layer "{layer}"))')


def rect(x1, y1, x2, y2, layer, w):
    return [line(x1, y1, x2, y1, layer, w), line(x2, y1, x2, y2, layer, w),
            line(x2, y2, x1, y2, layer, w), line(x1, y2, x1, y1, layer, w)]


def pad(num, x, y, size, drill, first=False):
    shape = "rect" if first else "oval"
    return (f'  (pad "{num}" thru_hole {shape} (at {x:.3f} {y:.3f}) (size {size[0]} {size[1]})'
            f' (drill {drill}) (layers "*.Cu" "*.Mask"))')


def npth(x, y, drill):
    return (f'  (pad "" np_thru_hole circle (at {x:.3f} {y:.3f}) (size {drill} {drill})'
            f' (drill {drill}) (layers "*.Cu" "*.Mask"))')


def footprint(name, descr, body):
    return "\n".join([f'(footprint "{name}" (version 20221018) (generator gen_footprints)',
                      '  (layer "F.Cu")', f'  (descr "{descr}")', '  (attr through_hole)'] + body + [")"]) + "\n"


def cliff_toslink():
    """Cliff FCR684205R / FCR684205T. Origin at pin 2. The optical jack opens toward -Y.

    Datasheet layout: three 0.8 mm holes at 2.54 mm pitch; two 2.0 mm pegs 9.20 mm apart, 2.10 mm
    in front of the pin row (6.00 - 3.90); one 2.0 mm peg on the centre line 3.90 mm behind it.
    Package drawing: the body front face is 4.60 mm in front of the pin row, the body is 12.0 mm
    deep and 11.5 mm wide, and the nose sticks out 2.30 mm further.
    Looking into the jack the pins read 3, 2, 1 from left to right, so seen from above with the
    jack pointing away, pin 1 is on the left (-X).
    """
    front, back, nose, half = -4.60, -4.60 + 12.0, -4.60 - 2.30, 11.5 / 2
    b = [text("reference", "REF**", 0, back + 1.2, "F.SilkS"),
         text("value", "Cliff_FCR684205", 0, back + 2.7, "F.Fab")]
    for n, x in (("1", -P), ("2", 0.0), ("3", P)):
        b.append(pad(n, x, 0, (1.5, 2.2), 0.9, first=(n == "1")))
    for x, y in ((-4.60, -2.10), (4.60, -2.10), (0.0, 3.90)):
        b.append(npth(x, y, 2.05))
    b += rect(-half, front, half, back, "F.Fab", 0.1)
    b += rect(-4.75, nose, 4.75, front, "F.Fab", 0.1)
    b += rect(-half - 0.12, front - 0.12, half + 0.12, back + 0.12, "F.SilkS", 0.12)
    b += rect(-half - 0.5, nose - 0.5, half + 0.5, back + 0.5, "F.CrtYd", 0.05)
    b.append(text("user", "JACK", 0, front - 1.1, "F.Fab"))
    return footprint("Cliff_FCR684205", "Cliff FCR684205R / FCR684205T TOSLINK jack, 3 pins, 3 pegs. "
                     "Jack opens toward -Y. Generated from the Cliff datasheets, not checked on a part.", b)


def adafruit_pcm510x():
    """Adafruit #6250 / #6251 on two socket rows. Origin at pad 1 (VIN). Module mounted face up.

    Board file (Eagle, mm, y up): board 30.48 x 20.32. Row A (8 pins) at y = 2.54, pad 1 at
    x = 6.35, pitch 2.54 toward +x. Row B (6 pins) at y = 17.78, pad 1 (3V) at x = 21.59,
    pitch 2.54 toward -x. The 3.5 mm jack sits at y = 10.16 and overhangs the x = 30.48 edge
    by about 2 mm. KiCad's y axis points down, so y is negated here.
    Pads 1-8: VIN GND WSEL DIN BCK Lout G Rout. Pads 9-14: 3V FM MU MCK FIL DE.
    """
    ex = lambda x: x - 6.35
    ey = lambda y: -(y - 2.54)
    b = [text("reference", "REF**", ex(15.24), ey(-1.8), "F.SilkS"),
         text("value", "Adafruit_PCM510x_6250_6251", ex(15.24), ey(10.16), "F.Fab")]
    for i in range(8):
        b.append(pad(str(i + 1), ex(6.35 + i * P), ey(2.54), (1.7, 1.7), 1.0, first=(i == 0)))
    for i in range(6):
        b.append(pad(str(9 + i), ex(21.59 - i * P), ey(17.78), (1.7, 1.7), 1.0))
    b += rect(ex(0), ey(0), ex(30.48), ey(20.32), "F.Fab", 0.1)
    b += rect(ex(30.48), ey(10.16 - 3.2), ex(32.45), ey(10.16 + 3.2), "F.Fab", 0.1)
    b += rect(ex(0) - 0.12, ey(0) + 0.12, ex(30.48) + 0.12, ey(20.32) - 0.12, "F.SilkS", 0.12)
    b += rect(ex(0) - 0.5, ey(0) + 0.5, ex(32.45) + 0.5, ey(20.32) - 0.5, "F.CrtYd", 0.05)
    b.append(text("user", "3.5mm JACK", ex(26.0), ey(10.16) - 4.2, "F.Fab"))
    b.append(text("user", "VIN", ex(6.35), ey(2.54) - 1.8, "F.SilkS"))
    b.append(text("user", "3V", ex(21.59), ey(17.78) + 1.8, "F.SilkS"))
    return footprint("Adafruit_PCM510x_6250_6251", "Adafruit #6250 / #6251 PCM510x I2S DAC breakout on a 1x8 and a "
                     "1x6 socket row, rows 15.24 mm apart. Generated from Adafruit's board file, not checked on a part.", b)


FOOTPRINTS = {"Cliff_FCR684205": cliff_toslink, "Adafruit_PCM510x_6250_6251": adafruit_pcm510x}

if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("usage: gen_footprints.py  (no arguments)")
    os.makedirs(LIB, exist_ok=True)
    for name, fn in FOOTPRINTS.items():
        path = os.path.join(LIB, name + ".kicad_mod")
        with open(path, "w") as f:
            f.write(fn())
        print("wrote", os.path.relpath(path, HERE))
    table = os.path.join(HERE, "fp-lib-table")
    with open(table, "w") as f:
        f.write('(fp_lib_table\n  (version 7)\n'
                '  (lib (name "spdif_delay")(type "KiCad")(uri "${KIPRJMOD}/spdif_delay.pretty")(options "")(descr "Generated by gen_footprints.py"))\n)\n')
    print("wrote", os.path.relpath(table, HERE))
