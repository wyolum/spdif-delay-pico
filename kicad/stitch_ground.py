#!/usr/bin/env python3
"""Add GND stitching vias so the ground pours survive on both layers.

KiCad removes any piece of a pour that touches no pad or via of its net. Tracks cut the GND
pours into pieces, so many pieces vanish. This script finds those pieces and drops a GND via
into each one at a spot where the other layer still has pour, which ties the piece to ground.
It then adds a coarse grid of vias wherever both layers have pour, to knit the two together.

Run with KiCad's own Python, after gen_pcb.py and the first zone fill:
    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \\
        stitch_ground.py spdif-delay-pico.kicad_pcb
The board is saved with its zones refilled. Run it once per routed board: gen_pcb.py starts clean.

How a spot is judged safe for a via: the centre and 8 points on a circle of radius RING around
it must all lie inside the pour on both layers. The pour already stays 0.3 mm from other nets,
so a 0.8 mm via placed this way keeps at least 0.4 mm from them.
Exits non-zero, naming each one, if a removed piece of MIN_REPORT mm2 or more is left.
"""
import math
import os
import shutil
import subprocess
import sys
import tempfile

try:
    import pcbnew
except ImportError:
    sys.exit("stitch_ground.py needs KiCad's Python (pcbnew). See the usage line at the top of this file.")

NET = "GND"
VIA_DIA, VIA_DRILL = 0.8, 0.4
RING = 0.5             # mm: sample circle that must be inside the pour on both layers
STEP = 0.5             # mm: search pitch for a via spot inside a removed piece
MIN_ISLAND = 3.0       # mm2: smaller removed pieces are ignored
MIN_REPORT = 25.0      # mm2: a removed piece this big that cannot be tied in is an error.
                       # Smaller leftovers are strips between tracks with no pour on the other layer;
                       # each one is still listed.
KNIT_PITCH = 8.0       # mm: grid of extra vias joining the two pours
KNIT_SPACING = 4.0     # mm: no knit via closer than this to another via
MAX_ROUNDS = 5
MAC_CLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
LAYERS = (pcbnew.F_Cu, pcbnew.B_Cu)

mm = lambda v: pcbnew.FromMM(float(v))


def kicad_cli():
    cli = shutil.which("kicad-cli") or (MAC_CLI if os.path.isfile(MAC_CLI) else None)
    if cli is None:
        sys.exit("STITCHING FAILED: kicad-cli not found on PATH or in the macOS KiCad app bundle")
    return cli


def refill(path):
    """Fill the zones of the board file in place, using kicad-cli."""
    report = os.path.join(tempfile.gettempdir(), "stitch_ground_drc.rpt")
    r = subprocess.run([kicad_cli(), "pcb", "drc", "--refill-zones", "--save-board", "-o", report, path],
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"STITCHING FAILED: kicad-cli could not refill {path}:\n{r.stdout}{r.stderr}")


def fills(board):
    """{layer: filled SHAPE_POLY_SET} for the GND zones."""
    out = {}
    for z in board.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() == NET:
            out[z.GetLayer()] = z.GetFilledPolysList(z.GetLayer())
    missing = [board.GetLayerName(layer) for layer in LAYERS if layer not in out]
    if missing:
        sys.exit(f"STITCHING FAILED: no {NET} zone on {', '.join(missing)}")
    return out


def inside(polyset, x, y, index=-1):
    return polyset.Contains(pcbnew.VECTOR2I(int(x), int(y)), index)


def roomy(polyset, x, y, index=-1):
    """True if the point and a ring of 8 points around it are all inside the pour."""
    if not inside(polyset, x, y, index):
        return False
    r = mm(RING)
    return all(inside(polyset, x + r * math.cos(a * math.pi / 4), y + r * math.sin(a * math.pi / 4), index)
               for a in range(8))


def with_all_islands(path):
    """Fill a temporary copy of the board with island removal off; return its fills."""
    tmp = tempfile.mkdtemp(prefix="stitch_ground_")
    copy = os.path.join(tmp, "all_islands.kicad_pcb")
    b = pcbnew.LoadBoard(path)
    for z in b.Zones():
        if not z.GetIsRuleArea():
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_NEVER)
    pcbnew.SaveBoard(copy, b)
    pro = os.path.splitext(path)[0] + ".kicad_pro"          # same design rules as the real board
    if os.path.isfile(pro):
        shutil.copy(pro, os.path.join(tmp, "all_islands.kicad_pro"))
    refill(copy)
    b = pcbnew.LoadBoard(copy)
    return b, fills(b), tmp


def removed_pieces(kept, everything):
    """Pieces present with island removal off but absent from the real fill: [(layer, index, area, points)]."""
    out = []
    for layer in LAYERS:
        ps = everything[layer]
        for i in range(ps.OutlineCount()):
            outline = ps.Outline(i)
            area = abs(outline.Area()) / 1e12
            if area < MIN_ISLAND:
                continue
            bb = outline.BBox()
            pts = []
            y = bb.GetTop()
            while y <= bb.GetBottom():
                x = bb.GetLeft()
                while x <= bb.GetRight():
                    if inside(ps, x, y, i):
                        pts.append((x, y))
                    x += mm(STEP)
                y += mm(STEP)
            if pts and not any(inside(kept[layer], x, y) for x, y in pts[:: max(1, len(pts) // 50)]):
                out.append((layer, i, area, pts))
    return out


def add_via(board, net, x, y):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pcbnew.VECTOR2I(int(x), int(y)))
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetWidth(pcbnew.F_Cu, mm(VIA_DIA))
    v.SetDrill(mm(VIA_DRILL))
    v.SetNet(net)
    v.SetIsFree(True)
    board.Add(v)


def describe(board, piece, origin):
    layer, _, area, pts = piece
    xs = [pcbnew.ToMM(p[0]) - origin[0] for p in pts]
    ys = [pcbnew.ToMM(p[1]) - origin[1] for p in pts]
    return f"{board.GetLayerName(layer)} {area:.1f} mm2 at x {min(xs):.1f}..{max(xs):.1f}, y {min(ys):.1f}..{max(ys):.1f}"


def main(path):
    if not os.path.isfile(path):
        sys.exit(f"STITCHING FAILED: board not found: {path}")
    edge = pcbnew.LoadBoard(path).GetBoardEdgesBoundingBox()
    origin = (pcbnew.ToMM(edge.GetLeft()), pcbnew.ToMM(edge.GetTop()))
    tied = 0
    left = []
    for round_no in range(1, MAX_ROUNDS + 1):
        refill(path)
        board = pcbnew.LoadBoard(path)
        net = board.FindNet(NET)
        if net is None:
            sys.exit(f"STITCHING FAILED: net {NET} is not on the board")
        kept = fills(board)
        _, everything, tmp = with_all_islands(path)
        pieces = removed_pieces(kept, everything)
        added, left = 0, []
        for piece in pieces:
            layer, index, area, pts = piece
            other = pcbnew.B_Cu if layer == pcbnew.F_Cu else pcbnew.F_Cu
            cx = sum(p[0] for p in pts) / len(pts)
            cy = sum(p[1] for p in pts) / len(pts)
            spots = [p for p in sorted(pts, key=lambda p: (p[0] - cx) ** 2 + (p[1] - cy) ** 2)
                     if roomy(everything[layer], p[0], p[1], index) and roomy(kept[other], p[0], p[1])]
            if spots:
                add_via(board, net, *spots[0])
                added += 1
            else:
                left.append(piece)
        shutil.rmtree(tmp, ignore_errors=True)
        print(f"round {round_no}: {len(pieces)} removed pieces of {MIN_ISLAND} mm2 or more, {added} tied in with a via")
        tied += added
        pcbnew.SaveBoard(path, board)
        if added == 0:
            break
    else:
        refill(path)

    # knit the two pours together on a coarse grid
    refill(path)
    board = pcbnew.LoadBoard(path)
    net = board.FindNet(NET)
    kept = fills(board)
    vias = [t.GetPosition() for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    spots = [(v.x, v.y) for v in vias]
    knit = 0
    y = edge.GetTop() + mm(KNIT_PITCH / 2)
    while y < edge.GetBottom():
        x = edge.GetLeft() + mm(KNIT_PITCH / 2)
        while x < edge.GetRight():
            far = all(math.hypot(x - sx, y - sy) >= mm(KNIT_SPACING) for sx, sy in spots)
            if far and roomy(kept[pcbnew.F_Cu], x, y) and roomy(kept[pcbnew.B_Cu], x, y):
                add_via(board, net, x, y)
                spots.append((x, y))
                knit += 1
            x += mm(KNIT_PITCH)
        y += mm(KNIT_PITCH)
    pcbnew.SaveBoard(path, board)
    refill(path)

    board = pcbnew.LoadBoard(path)
    kept = fills(board)
    area = lambda ps: sum(abs(ps.Outline(i).Area()) for i in range(ps.OutlineCount())) / 1e12
    print(f"added {tied} island vias and {knit} knit vias on {NET}")
    for layer in LAYERS:
        print(f"  {board.GetLayerName(layer)}: {area(kept[layer]):.0f} mm2 of pour in {kept[layer].OutlineCount()} pieces")
    big = [p for p in left if p[2] >= MIN_REPORT]
    for p in left:
        print(("  NOT TIED IN: " if p[2] >= MIN_REPORT else "  left out (small): ") + describe(board, p, origin))
    if big:
        sys.exit(f"STITCHING INCOMPLETE: {len(big)} removed pieces of {MIN_REPORT} mm2 or more could not be tied in")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: stitch_ground.py BOARD.kicad_pcb")
    main(sys.argv[1])
