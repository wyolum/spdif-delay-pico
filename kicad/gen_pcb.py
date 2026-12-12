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
then nudged by at most half a routing grid step so that pad 1 lands on a grid node.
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
from gen_schematic import FOOTPRINTS, PARTS, POWER
from route import GRID, add_ground_zones, route

HERE = os.path.dirname(os.path.abspath(__file__))
STOCK = os.environ.get("KICAD_FOOTPRINT_DIR", "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints")
BOARD_W, BOARD_H = 110.0, 62.0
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
    "C1": (90, 31.75, 4.0),
    "C2": (90, 36.25, 4.0),
    "U4": (0, 39.75, -2.3),
    "U1": (0, 54.0, -0.6),
    "U6": (90, 79.0, -1.97),
    # 5 V supply, left side, away from the DAC
    "U5": (90, 5.0, 20.0),
    "D1": (0, 4.0, 44.0),
    # input protection between the barrel jack and the regulator
    "F1": (0, 5.0, 27.0),
    "D3": (0, 4.0, 34.0),
    # 33 pF on the receiver output, next to U2
    "C5": (0, 21.0, 13.0),
    # reset button, toward the front edge
    "SW1": (0, 43.5, 48.5),
    "J7": (90, 5.0, 49.0),
    "C4": (0, 44.0, 28.0),
    # optical buffer, behind the two TOSLINK jacks
    "U3": (0, 30.5, 16.0),
    "C3": (90, 42.5, 16.0),
    "R1": (0, 29.0, 37.5),
    "R2": (0, 29.0, 44.5),
    # front edge: leads to the front panel
    "J4": (90, 10.0, 57.5),
    "R3": (0, 21.0, 49.0),
    "R4": (0, 21.0, 52.5),
    "J5": (90, 36.0, 57.5),
    "U7": (90, 79.0, 57.5),
    # right side, under the DAC: logic-analyser header, status LED, IR receiver
    "J6": (90, 79.0, 33.0),
    "J3": (90, 79.0, 37.5),
    "R5": (0, 79.0, 43.0),
    "D2": (0, 93.5, 42.0),
    "U8": (0, 96.0, 49.0),
}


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
        fp.SetPosition(pcbnew.VECTOR2I(here.x + mm(round(px / GRID) * GRID - px), here.y + mm(round(py / GRID) * GRID - py)))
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
