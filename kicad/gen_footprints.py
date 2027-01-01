#!/usr/bin/env python3
"""Generate the project's custom footprints into spdif_delay.pretty/.

Usage: python3 gen_footprints.py
Footprints are generated, like the schematic. Edit this file, never the .kicad_mod files.

Sources for the geometry (none checked against a physical part yet):
  Cliff FCR684205R / FCR684205T: "PCB Layout For Electrical Circuit" and "Package Dimensions"
      pages of the Cliff datasheets (R v1.0 2016-07-28, T v2.1 2023-07-11). Both parts share one layout.
  Adafruit #6250 / #6251: pad positions parsed from Adafruit's Eagle board file,
      github.com/adafruit/Adafruit-PCM510x-I2S-DAC-PCB.
  Pololu #5267: Pololu's dimension drawing for items 5266-5269, 2025-12-19. Size confirmed on a #5266 (Justin, 2026-12-31).
  Pico: KiCad's own Module:RaspberryPi_Pico_Common_THT (KiCad libraries, CC-BY-SA 4.0 with the design
      exception), copied with the printed outline cut back where the USB end passes the board edge.
Printed outlines stop short of the board edge, so none is clipped: these parts all hang over it.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "spdif_delay.pretty")
P = 2.54
STOCK = os.environ.get("KICAD_FOOTPRINT_DIR", "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")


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
    w, edge = half + 0.12, -4.2                          # the board edge is 4.44 mm in front of the pins
    b += [line(-w, edge, -w, back + 0.12, "F.SilkS", 0.12), line(-w, back + 0.12, w, back + 0.12, "F.SilkS", 0.12),
          line(w, back + 0.12, w, edge, "F.SilkS", 0.12)]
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
    x0, x1, y0, y1 = ex(0) - 0.12, ex(30.48) - 0.25, ey(0) + 0.12, ey(20.32) - 0.12     # open at the board edge
    b += [line(x1, y0, x0, y0, "F.SilkS", 0.12), line(x0, y0, x0, y1, "F.SilkS", 0.12), line(x0, y1, x1, y1, "F.SilkS", 0.12)]
    b += rect(ex(0) - 0.5, ey(0) + 0.5, ex(32.45) + 0.5, ey(20.32) - 0.5, "F.CrtYd", 0.05)
    b.append(text("user", "3.5mm JACK", ex(26.0), ey(10.16) - 4.2, "F.Fab"))
    b.append(text("user", "VIN", ex(6.35), ey(2.54) - 1.8, "F.SilkS"))
    b.append(text("user", "3V", ex(21.59), ey(17.78) + 1.8, "F.SilkS"))
    return footprint("Adafruit_PCM510x_6250_6251", "Adafruit #6250 / #6251 PCM510x I2S DAC breakout on a 1x8 and a "
                     "1x6 socket row, rows 15.24 mm apart. Generated from Adafruit's board file, not checked on a part.", b)


def pololu_apm81815():
    """Pololu #5267 on a 1x4 socket, parts side up. Origin at pin 1 (EN); the module extends toward +Y.

    Drawing: board 10.2 x 19.1 mm, four holes at 2.54 mm pitch, 1.27 mm from the end and side edges.
    From above with the holes at the top, the pins read EN, VIN, GND, VOUT from left to right.
    The outline is on F.Fab and in the courtyard so nothing is placed under the module: it sits only
    about 11 mm above the board.
    """
    x0, x1, y0, y1 = -1.29, 8.91, -1.27, 17.83
    b = [text("reference", "REF**", 3.81, 9.0, "F.SilkS"), text("value", "Pololu_APM81815", 3.81, 11.0, "F.Fab")]
    b += [pad(str(i + 1), i * P, 0, (1.7, 1.7), 1.0, first=(i == 0)) for i in range(4)]
    b += rect(x0, y0, x1, y1, "F.Fab", 0.1)
    b += rect(x0 - 0.12, y0 - 0.12, x1 + 0.12, y1 + 0.12, "F.SilkS", 0.12)
    b += rect(x0 - 0.5, y0 - 0.5, x1 + 0.5, y1 + 0.5, "F.CrtYd", 0.05)
    b.append(text("user", "PARTS UP", 3.81, 13.2, "F.SilkS"))
    return footprint("Pololu_APM81815", "Pololu 5266-5269 APM81815 step-down carrier on a 1x4 socket, parts side up. "
                     "Pins EN VIN GND VOUT. Generated from Pololu's drawing.", b)


def pico():
    """KiCad's stock Pico footprint with the front silkscreen cut at y = -1.65 (the board edge is at -1.905)."""
    name, cut = "RaspberryPi_Pico_Common_THT", -1.65
    path = os.path.join(STOCK, "Module.pretty", name + ".kicad_mod")
    if not os.path.isfile(path):
        sys.exit(f"FOOTPRINT GENERATION FAILED: stock footprint missing: {path}")
    changed = 0

    def trim(m):
        nonlocal changed
        block = m.group(0)
        if '"F.SilkS"' not in block:
            return block
        (x1, y1), (x2, y2) = [tuple(map(float, re.search(rf"\({k} (\S+) (\S+)\)", block).groups())) for k in ("start", "end")]
        if min(y1, y2) >= cut:
            return block
        changed += 1
        if max(y1, y2) <= cut:
            return ""
        if x1 != x2:
            sys.exit("FOOTPRINT GENERATION FAILED: a slanted Pico outline crosses the board edge")
        return block.replace(f"(start {x1:g} {y1:g})", f"(start {x1:g} {max(y1, cut):g})").replace(f"(end {x2:g} {y2:g})", f"(end {x2:g} {max(y2, cut):g})")
    text_in = open(path).read()
    out = re.sub(r"\t\(fp_line\n.*?\n\t\)\n", trim, text_in, flags=re.S)
    if not changed:
        sys.exit("FOOTPRINT GENERATION FAILED: found no Pico outline past the board edge (stock footprint changed?)")
    return out.replace(f'(footprint "{name}"', '(footprint "Pico_board_edge"', 1).replace('(descr "', '(descr "KiCad stock footprint, outline cut at the board edge by gen_footprints.py. ', 1)


FOOTPRINTS = {"Pololu_APM81815": pololu_apm81815, "Pico_board_edge": pico, "Cliff_FCR684205": cliff_toslink, "Adafruit_PCM510x_6250_6251": adafruit_pcm510x}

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
