#!/usr/bin/env python3
"""Generate the carrier board (.kicad_pcb): outline, mounting holes, placed footprints with nets.

Run with KiCad's own Python, which provides pcbnew:
    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \\
        gen_pcb.py spdif-delay-pico.kicad_pcb [--router freerouting|grid]

The board is generated, like the schematic. Edit PLACE below, never the .kicad_pcb by hand.
Tracks come from one of two routers:
    freerouting (default)  the freerouting-cli binary, which must be on PATH. Its results can
                           differ a little between versions, so the routed board is committed.
    grid                   the small built-in router in route.py. No dependencies, rougher result.
GND is routed like any net and also poured as a zone on both layers.
Afterwards fill the zones and check the board:
    kicad-cli pcb drc --refill-zones --save-board --severity-all --schematic-parity -o drc.rpt OUTPUT
Parts, pin numbers, nets and footprints come from gen_schematic.py.

Board coordinates in PLACE: millimetres, x to the right, y toward the front panel.
y = 0 is the back edge (jacks), y = BOARD_H is the front edge (OLED, knob, mic leads).
Each part is placed by its body box (F.Fab outline plus pads) after rotation:
    (rotation in degrees counter-clockwise, left edge x, top edge y)
then nudged by at most half a routing grid step so that pad 1 lands on a grid node (not NO_NUDGE).
Fails loudly if a part is missing from PLACE, a body leaves the board (other than a listed
back-edge overhang), or two bodies overlap.
"""
import os
import shutil
import subprocess
import sys

try:
    import pcbnew
except ImportError:
    sys.exit("gen_pcb.py needs KiCad's Python (pcbnew). See the usage line at the top of this file.")
from gen_schematic import FOOTPRINTS, PARTS, PICO_NAMES, POWER
from route import GRID, add_ground_zones, route

HERE = os.path.dirname(os.path.abspath(__file__))
STOCK = os.environ.get("KICAD_FOOTPRINT_DIR", "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
BOARD_W, BOARD_H = 124.0, 66.0
ORIGIN = (60.0, 60.0)            # page position of the board's back-left corner
HOLES = [(3.5, 3.5), (BOARD_W - 3.5, 3.5), (3.5, BOARD_H - 3.5), (BOARD_W - 3.5, BOARD_H - 3.5)]
HOLE_FP = "MountingHole:MountingHole_3.2mm_M3"
HOLE_KEEPOUT = 3.2               # mm radius kept clear of part bodies around each hole centre
# Jacks that poke through the back panel may hang over the back edge by this much (mm).
OVERHANG_OK = {"U2": 2.7, "U4": 2.7, "U6": 2.4, "U1": 1.7, "J1": 0.4}

PLACE = {
    # back edge, left to right: 12 V in, optical in, optical out, Pico (USB), DAC (3.5 mm jack)
    "J1": (-90, 7.0, 0.0),
    "U2": (0, 19.25, -2.3),
    # C1 and C2: +3V3 leg toward the jack each one serves, as close as the jack bodies allow
    "C1": (0, 31.58, 6.37),
    "C2": (180, 32.45, 3.2),
    "U4": (0, 39.75, -2.3),
    "U1": (0, 55.6, -0.6),
    "U6": (90, 96.1, -1.97),
    # bulk capacitor beside the Pico's VSYS and GND pins
    "C4": (0, 78.3, 1.95),
    # 5 V supply, left side, away from the DAC
    "U5": (0, 5.06, 20.3),
    "D1": (0, 4.0, 41.0),
    # input protection, beside the regulator: F1 is too tall to go under the module
    "F1": (0, 18.4, 26.4),
    "D3": (0, 17.4, 31.0),
    # 33 pF on the receiver output, next to U2
    "C5": (0, 21.0, 14.6),
    # reset button, toward the front edge
    "SW1": (0, 43.2, 49.5),
    "J7": (90, 4.0, 47.5),
    # optical buffer, behind the two TOSLINK jacks, with its spare channels on J10 and their pull-ups RN1
    "U3": (0, 30.5, 16.0),
    "C3": (90, 42.0, 16.0),
    "J10": (90, 18.9, 37.2),
    "RN1": (0, 20.5, 43.0),
    "R1": (0, 21.0, 46.8),
    "R2": (90, 47.6, 16.0),
    # series resistors, each beside the pin that drives it: U3 pin 3, U1 pin 25, U1 pin 22
    "R7": (180, 17.8, 21.7),
    "R8": (0, 81.3, 38.5),
    "R9": (0, 81.3, 47.0),
    # spare Pico pins, one header per side
    "J8": (0, 48.7, 28.6),
    "J9": (0, 82.6, 10.0),
    # front edge: leads to the front panel
    "J4": (90, 10.0, 61.0),
    "R3": (0, 21.0, 50.2),
    "R4": (0, 21.0, 53.4),
    "J5": (90, 36.0, 61.0),
    "U7": (90, 82.0, 61.0),
    # right side: spare DAC pins and line out beside the DAC, logic header under it, LED, IR receiver
    "J11": (0, 91.6, 6.0),
    "J3": (0, 119.5, 9.5),
    "J6": (90, 97.0, 33.0),
    "R5": (0, 81.3, 42.7),
    "D2": (0, 97.0, 43.5),
    "U8": (0, 106.0, 45.0),
}

# Parts in gaps too tight for the grid nudge. They keep the exact position given in PLACE.
NO_NUDGE = {"C2", "C4"}
# Reference labels that would otherwise land on a neighbour: (x, y) of the text centre.
LABEL_AT = {"RN1": (40.4, 44.5), "F1": (27.4, 28.0), "D3": (22.5, 34.75), "D1": (18.0, 42.5),
            "C1": (35.0, 10.1), "C2": (35.8, 2.0), "C3": (45.9, 19.0), "C5": (24.1, 18.8), "U1": (66.5, 25.0),
            "U2": (25.0, 10.7), "U4": (45.6, 10.7), "U6": (106.5, 15.0), "U8": (109.2, 51.6),
            "R1": (34.6, 48.3), "R3": (34.6, 51.5), "R4": (34.6, 54.6), "R5": (94.9, 43.9), "R8": (94.9, 40.0), "R9": (94.9, 48.3)}

# Printed pin names: ref -> (side of the pin the text goes on, {pin: text}). "below" and "above" are printed vertically.
_num = lambda *names: {str(i + 1): n for i, n in enumerate(names)}
PICO_LEFT = {str(n): PICO_NAMES[n] for n in range(1, 21)}
PICO_RIGHT = {str(n): {"3V3_OUT": "3V3", "ADC_VREF": "VREF", "3V3_EN": "3VEN"}.get(PICO_NAMES[n], PICO_NAMES[n]) for n in range(21, 38)}
PIN_TEXT = [
    ("U1", "left", PICO_LEFT), ("U1", "right", PICO_RIGHT),
    ("U1", "left", {"38": "GND", "39": "VSYS", "40": "VBUS"}),          # C4 is on their other side
    ("J8", "left", _num("GP2", "GP3", "GP11", "GP12", "GP13", "3V3", "GND")),
    ("J9", "right", _num("VBUS", "3VEN", "VREF", "GP28", "GP22", "3V3", "GND")),
    ("J10", "below", _num("2OE", "2A", "2Y", "3OE", "3A", "3Y", "4OE", "4A", "4Y", "GND")),
    ("J11", "left", _num("3V", "FM", "MU", "MCK", "FIL", "DE", "GND")),
    ("J3", "left", _num("L", "R", "GND")),
    ("J4", "above", _num("CON", "SDA", "SCL", "PSH", "TRA", "TRB", "BAK", "GND", "VCC")),
    ("J5", "above", _num("TX", "RX", "GND")),
    ("J6", "below", _num("OPT IN", "OPT OUT", "BCK", "LRCK", "DATA", "MIC", "MUTE", "GND")),
    ("J7", "below", _num("12V", "5V", "VSYS", "3V3", "GND", "5VEN")),
    ("U5", "above", _num("EN", "VIN", "GND", "5V")),
    ("U7", "above", _num("3V", "GND", "BCLK", "DOUT", "LRCL", "SEL")),
    ("U8", "above", _num("OUT", "GND", "3V3")),
]
# Other printed text: (text, x, y, height) of the centre.
BOARD_TEXT = [
    ("12V IN", 13.3, 16.4, 1.0), ("OPTICAL IN", 24.8, 13.2, 1.0), ("OPTICAL OUT", 45.6, 13.2, 1.0),
    ("RESET", 46.5, 58.0, 1.0), ("SyncUp 0.11", 66.5, 61.0, 1.5), ("5V SUPPLY", 10.16, 27.0, 0.8),
    ("POWER", 11.4, 46.4, 0.8), ("SPARE BUFFERS", 32.0, 34.9, 0.8), ("PICO", 50.1, 47.6, 0.8), ("PICO", 83.8, 29.3, 0.8),
    ("DAC", 93.0, 25.4, 0.8), ("LINE OUT", 120.4, 18.5, 0.8), ("LOGIC", 108.0, 31.8, 0.8), ("DAC MODULE", 106.5, 17.0, 0.8),
    ("OLED + KNOB", 21.6, 64.9, 0.8), ("SERIAL", 40.0, 64.9, 0.8), ("MIC", 89.6, 64.9, 0.8),
    ("LED", 99.1, 49.2, 0.8), ("IR", 106.0, 51.6, 0.8),
]
# Values printed under the part, for assembly: ref -> text at the middle of the body.
VALUE_TEXT = {"R1": "10k", "R2": "10k", "R3": "4.7k", "R4": "4.7k", "R5": "330", "R7": "47", "R8": "68", "R9": "47",
              "C1": "0.1u", "C2": "0.1u", "C3": "0.1u", "C5": "33p", "D1": "5817", "D3": "5817"}


def mm(v):
    return pcbnew.FromMM(float(v))


def pt(x, y):
    return pcbnew.VECTOR2I(mm(x + ORIGIN[0]), mm(y + ORIGIN[1]))


def load(fpid):
    lib, name = fpid.split(":")
    base = HERE if lib == "spdif_delay" else STOCK
    path = os.path.join(base, lib + ".pretty")
    if not os.path.isfile(os.path.join(path, name + ".kicad_mod")):
        sys.exit(f"PCB GENERATION FAILED: footprint file missing: {path}/{name}.kicad_mod")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        sys.exit(f"PCB GENERATION FAILED: could not load {fpid}")
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp


def body_box(fp):
    """Bounding box (mm, board coordinates) of the F.Fab outline shapes and the pads."""
    xs, ys = [], []
    for item in fp.GraphicalItems():
        if item.GetClass() == "PCB_SHAPE" and item.GetLayer() == pcbnew.F_Fab:
            b = item.GetBoundingBox()
            xs += [b.GetLeft(), b.GetRight()]
            ys += [b.GetTop(), b.GetBottom()]
    for pad in fp.Pads():
        b = pad.GetBoundingBox()
        xs += [b.GetLeft(), b.GetRight()]
        ys += [b.GetTop(), b.GetBottom()]
    if not xs:
        sys.exit(f"PCB GENERATION FAILED: {fp.GetReference()} has no F.Fab outline or pads to place by")
    to = lambda v, o: pcbnew.ToMM(v) - o
    return (to(min(xs), ORIGIN[0]), to(min(ys), ORIGIN[1]), to(max(xs), ORIGIN[0]), to(max(ys), ORIGIN[1]))


def add_text(board):
    """Print the pin names and the board text on both sides, and the part values on the front."""
    L, R, C = pcbnew.GR_TEXT_H_ALIGN_LEFT, pcbnew.GR_TEXT_H_ALIGN_RIGHT, pcbnew.GR_TEXT_H_ALIGN_CENTER

    def put(text, x, y, size, angle=0, just=C, back=True):
        one(text, x, y, size, angle, just, False)
        if back:        # mirrored text grows the other way from its anchor, so swap left and right
            one(text, x, y, size, angle, {L: R, R: L, C: C}[just], True)

    def one(text, x, y, size, angle, just, back):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text)
        t.SetLayer(pcbnew.B_SilkS if back else pcbnew.F_SilkS)
        t.SetMirrored(back)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(size * 0.15))
        t.SetHorizJustify(just)
        t.SetTextAngleDegrees(angle)
        t.SetPosition(pt(x, y))
        board.Add(t)

    for ref, side, names in PIN_TEXT:
        gap = {"U5": 1.75}.get(ref, 1.6) if ref != "U1" else (1.7 if "40" in names else 2.1)
        pads = {p.GetNumber(): p.GetPosition() for p in board.FindFootprintByReference(ref).Pads()}
        for num, text in names.items():
            if num not in pads:
                sys.exit(f"PCB GENERATION FAILED: PIN_TEXT names {ref}.{num}, which has no pad")
            x, y = pcbnew.ToMM(pads[num].x) - ORIGIN[0], pcbnew.ToMM(pads[num].y) - ORIGIN[1]
            if side in ("left", "right"):
                put(text, x + (gap if side == "right" else -gap), y, 0.8, 0, L if side == "right" else R)
            else:
                put(text, x, y + (gap if side == "below" else -gap), 0.8, 90, R if side == "below" else L)
    for text, x, y, size in BOARD_TEXT:
        put(text, x, y, size)
    for ref, text in VALUE_TEXT.items():
        x0, y0, x1, y1 = body_box(board.FindFootprintByReference(ref))
        put(text, (x0 + x1) / 2, (y0 + y1) / 2, 0.8, 90 if y1 - y0 > x1 - x0 else 0, back=False)


def build():
    errors = [f"{r}: not in PLACE" for r in PARTS if r not in PLACE]
    errors += [f"PLACE names {r}, which is not a part" for r in PLACE if r not in PARTS]
    if errors:
        sys.exit("PCB GENERATION FAILED:\n  " + "\n  ".join(errors))

    board = pcbnew.BOARD()
    nets = {}

    def net(name):
        if name not in nets:
            nets[name] = pcbnew.NETINFO_ITEM(board, name)
            board.Add(nets[name])
        return nets[name]

    outline = pcbnew.PCB_SHAPE(board)
    outline.SetShape(pcbnew.SHAPE_T_RECT)
    outline.SetStart(pt(0, 0))
    outline.SetEnd(pt(BOARD_W, BOARD_H))
    outline.SetLayer(pcbnew.Edge_Cuts)
    outline.SetWidth(mm(0.1))
    board.Add(outline)

    for i, (x, y) in enumerate(HOLES):
        fp = load(HOLE_FP)
        fp.SetReference(f"H{i + 1}")
        fp.SetAttributes(fp.GetAttributes() | pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM)
        fp.Value().SetVisible(False)
        fp.SetPosition(pt(x, y))
        board.Add(fp)

    boxes = {}
    for ref in PARTS:
        rot, left, top = PLACE[ref]
        fp = load(FOOTPRINTS[ref])
        fp.SetReference(ref)
        fp.SetValue(PARTS[ref]["value"])
        fp.Value().SetVisible(False)     # long values clutter the board; the schematic carries them
        fp.SetPosition(pt(0, 0))
        fp.SetOrientationDegrees(rot)
        x0, y0, _, _ = body_box(fp)
        fp.SetPosition(pt(left - x0, top - y0))
        # Nudge the part (at most GRID / 2) so pad 1 sits on a routing grid node.
        p1 = next((p for p in fp.Pads() if p.GetNumber() == "1"), None)
        if p1 is None:
            sys.exit(f"PCB GENERATION FAILED: {ref} has no pad 1 to align to the routing grid")
        px = pcbnew.ToMM(p1.GetPosition().x) - ORIGIN[0]
        py = pcbnew.ToMM(p1.GetPosition().y) - ORIGIN[1]
        here = fp.GetPosition()
        if ref not in NO_NUDGE:
            fp.SetPosition(pcbnew.VECTOR2I(here.x + mm(round(px / GRID) * GRID - px), here.y + mm(round(py / GRID) * GRID - py)))
        if ref in LABEL_AT:
            fp.Reference().SetPosition(pt(*LABEL_AT[ref]))
        # Net names match KiCad's netlist export: power nets are global, signals carry the root
        # sheet's "/", and each deliberately open pin gets its own "unconnected-(...)" net.
        pin_net = {}
        for p in PARTS[ref]["pins"]:
            num, pname, pnet = p[0], p[1], p[2]
            if pnet is None:
                pin_net[num] = f"unconnected-({ref}-{pname}-Pad{num})"
            else:
                pin_net[num] = pnet if pnet in POWER else "/" + pnet
        for pad in fp.Pads():
            name = pin_net.get(pad.GetNumber())
            if name:
                pad.SetNet(net(name))
        board.Add(fp)
        boxes[ref] = body_box(fp)

    add_text(board)
    for ref, (x0, y0, x1, y1) in boxes.items():
        if x0 < 0 or x1 > BOARD_W or y1 > BOARD_H or y0 < -OVERHANG_OK.get(ref, 0.0):
            errors.append(f"{ref}: body {x0:.1f},{y0:.1f} to {x1:.1f},{y1:.1f} leaves the {BOARD_W} x {BOARD_H} board")
        for hx, hy in HOLES:
            if x0 - HOLE_KEEPOUT < hx < x1 + HOLE_KEEPOUT and y0 - HOLE_KEEPOUT < hy < y1 + HOLE_KEEPOUT:
                errors.append(f"{ref}: body is within {HOLE_KEEPOUT} mm of the mounting hole at {hx},{hy}")
    refs = sorted(boxes)
    for i, a in enumerate(refs):
        for b in refs[i + 1:]:
            ax0, ay0, ax1, ay1 = boxes[a]
            bx0, by0, bx1, by1 = boxes[b]
            if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1:
                errors.append(f"{a} and {b}: bodies overlap")
    if errors:
        sys.exit("PCB PLACEMENT ERRORS:\n  " + "\n  ".join(errors))
    return board, boxes, nets


TRACK, TRACK_POWER, CLEARANCE, ROUTE_CLEARANCE = 0.4, 0.8, 0.2, 0.25
POWER_CLASS_NETS = ("+12V", "+5V", "VSYS", "+3V3", "GND", "/12V_IN", "/12V_F")


def set_rules(board, clearance):
    """Net classes: 0.4 mm signals, 0.8 mm power. Copper stays 0.3 mm from the board edge."""
    bds = board.GetDesignSettings()
    bds.m_CopperEdgeClearance = mm(0.3)
    settings = bds.m_NetSettings
    default = settings.GetDefaultNetclass()
    default.SetClearance(mm(clearance))
    default.SetTrackWidth(mm(TRACK))
    default.SetViaDiameter(mm(0.8))
    default.SetViaDrill(mm(0.4))
    power = pcbnew.NETCLASS("Power")
    power.SetClearance(mm(clearance))
    power.SetTrackWidth(mm(TRACK_POWER))
    power.SetViaDiameter(mm(1.0))
    power.SetViaDrill(mm(0.5))
    settings.SetNetclass("Power", power)
    for name in POWER_CLASS_NETS:
        settings.SetNetclassPatternAssignment(name, "Power")


def route_freerouting(board, out):
    """Export Specctra DSN, run freerouting-cli, import the session. Returns the reloaded board."""
    cli = shutil.which("freerouting-cli")
    if cli is None:
        sys.exit("PCB GENERATION FAILED: freerouting-cli is not on PATH. Install it from "
                 "github.com/freerouting/freerouting/releases, or run with --router grid.")
    stem = os.path.splitext(out)[0]
    dsn, ses, log = stem + ".dsn", stem + ".ses", stem + ".freerouting.log"
    set_rules(board, ROUTE_CLEARANCE)        # route with a little margin over the DRC clearance
    pcbnew.SaveBoard(out, board)
    if not pcbnew.ExportSpecctraDSN(board, dsn):
        sys.exit(f"PCB GENERATION FAILED: could not export {dsn}")
    if os.path.exists(ses):
        os.remove(ses)
    with open(log, "w") as f:
        result = subprocess.run([cli, "-de", dsn, "-do", ses, "-mp", "30"], stdout=f, stderr=subprocess.STDOUT)
    if result.returncode != 0 or not os.path.isfile(ses):
        sys.exit(f"PCB GENERATION FAILED: freerouting-cli exit {result.returncode}, see {log}")
    text = open(log).read()
    if "(0 unrouted and 0 violations)" not in text:
        sys.exit(f"PCB GENERATION FAILED: freerouting-cli did not report a complete route, see {log}")
    board = pcbnew.LoadBoard(out)
    if not pcbnew.ImportSpecctraSES(board, ses):
        sys.exit(f"PCB GENERATION FAILED: could not import {ses}")
    set_rules(board, CLEARANCE)
    add_ground_zones(board, ORIGIN, (BOARD_W, BOARD_H))
    for path in (dsn, ses):
        os.remove(path)
    version = next((ln.split("INFO")[1].strip() for ln in text.splitlines() if "Freerouting CLI" in ln), "version unknown")
    return board, version


def track_summary(board):
    """Per-net track length (mm) and via count, read back from the board."""
    out = {}
    for t in board.GetTracks():
        name = t.GetNetname().lstrip("/")
        length, vias = out.get(name, (0.0, 0))
        if t.GetClass() == "PCB_VIA":
            out[name] = (length, vias + 1)
        else:
            out[name] = (length + pcbnew.ToMM(t.GetLength()), vias)
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    router = "freerouting"
    if "--router" in args:
        i = args.index("--router")
        if i + 1 >= len(args) or args[i + 1] not in ("freerouting", "grid"):
            sys.exit("usage: gen_pcb.py OUTPUT.kicad_pcb [--router freerouting|grid]")
        router = args[i + 1]
        del args[i:i + 2]
    if len(args) != 1:
        sys.exit("usage: gen_pcb.py OUTPUT.kicad_pcb [--router freerouting|grid]")
    out = args[0]
    board, boxes, nets = build()
    if router == "grid":
        set_rules(board, CLEARANCE)
        route(board, nets, ORIGIN, (BOARD_W, BOARD_H))
        note = "built-in grid router (all tracks 0.4 mm)"
    else:
        board, note = route_freerouting(board, out)
    pcbnew.SaveBoard(out, board)
    summary = track_summary(board)
    total = sum(v[0] for v in summary.values())
    vias = sum(v[1] for v in summary.values())
    print(f"wrote {out}: {BOARD_W} x {BOARD_H} mm, {len(boxes)} parts, {len(HOLES)} holes, {len(nets)} nets")
    print(f"router: {note}")
    print(f"{len(summary)} nets routed, {total:.0f} mm of track, {vias} vias. GND zones are unfilled until the DRC step.")
    for name in sorted(summary):
        print(f"  {name:10s} {summary[name][0]:6.1f} mm  {summary[name][1]} vias")
