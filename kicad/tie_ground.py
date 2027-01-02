#!/usr/bin/env python3
"""Strengthen GND pads that KiCad reports as weakly tied to a pour (starved_thermal).

A pad between two tracks can end up with fewer than two thermal spokes, or with spokes that only
reach a scrap of pour. For each pad KiCad names, this script does one of two things per round:
  - scrap of pour: put a GND via in it where the other layer has pour, so it is a scrap no longer
  - too few spokes: add a short GND track from the pad into the pour, checked against every other net
It changes nothing else, and stops when KiCad reports none, or after MAX_ROUNDS.

Run with KiCad's own Python, after stitch_ground.py:
    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 \\
        tie_ground.py spdif-delay-pico.kicad_pcb
Exits non-zero, naming each pad, if any is still weak.
"""
import json
import math
import os
import subprocess
import sys
import tempfile

import pcbnew
from stitch_ground import NET, VIA_DIA, add_via, inside, kicad_cli, fills, mm, roomy

SPOKE_W = 0.5            # mm, width of an added spoke
CLEAR = 0.25             # mm kept from every other net
MAX_ROUNDS = 6


def weak_pads(path):
    """Refill and check the board. Returns [(ref.pad, layer, isolated, message)]."""
    out = os.path.join(tempfile.mkdtemp(prefix="tie_ground_"), "drc.json")
    r = subprocess.run([kicad_cli(), "pcb", "drc", "--refill-zones", "--save-board", "--severity-all", "--format", "json",
                        "-o", out, path], capture_output=True, text=True)
    if r.returncode != 0 or not os.path.isfile(out):
        sys.exit(f"GROUND TIES FAILED: kicad-cli could not check {path}:\n{r.stdout}{r.stderr}")
    found = []
    board = pcbnew.LoadBoard(path)
    pads = {p.m_Uuid.AsString(): f"{f.GetReference()}.{p.GetNumber()}" for f in board.GetFootprints() for p in f.Pads()}
    for v in json.load(open(out))["violations"]:
        if v["type"] == "starved_thermal":
            name = next((pads[i["uuid"]] for i in v["items"] if i["uuid"] in pads), None)
            if name is None:
                sys.exit(f"GROUND TIES FAILED: no pad found in {v}")
            layer = pcbnew.F_Cu if "F.Cu" in v["description"] else pcbnew.B_Cu
            found.append((name, layer, "isolated" in v["description"], v["description"]))
    return found


def others(board, layer):
    """Shapes on this layer that belong to other nets, and holes."""
    items = [t for t in board.GetTracks() if t.GetNetname() != NET and t.IsOnLayer(layer)]
    items += [p for f in board.GetFootprints() for p in f.Pads() if p.GetNetname() != NET]
    return [i.GetEffectiveShape(layer) for i in items]


def spoke(board, pad, layer, pour, blocked, index):
    """The shortest clear GND track from the pad centre to a point inside pour piece `index` (any if -1)."""
    c = pad.GetPosition()
    for tenths in range(14, 45, 2):
        for step in range(24):
            a = step * math.pi / 12
            e = pcbnew.VECTOR2I(int(c.x + mm(tenths / 10) * math.cos(a)), int(c.y + mm(tenths / 10) * math.sin(a)))
            if not roomy(pour, e.x, e.y, index):
                continue
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(c); t.SetEnd(e); t.SetWidth(mm(SPOKE_W)); t.SetLayer(layer); t.SetNet(pad.GetNet())
            old = [o for o in board.GetTracks() if o.GetNetname() == NET and o.GetLayer() == layer and o.GetClass() == "PCB_TRACK"
                   and (o.HitTest(c) and o.HitTest(pcbnew.VECTOR2I(int((c.x + e.x) / 2), int((c.y + e.y) / 2))))]
            if not old and not any(t.GetEffectiveShape(layer).Collide(s, mm(CLEAR)) for s in blocked):
                return t
    return None


def island_via(board, pad, layer, kept):
    """Tie the piece of pour nearest the pad to the other layer. Returns True if a via was added."""
    c, other = pad.GetPosition(), pcbnew.B_Cu if layer == pcbnew.F_Cu else pcbnew.F_Cu
    ps = kept[layer]
    near = [i for i in range(ps.OutlineCount()) if any(inside(ps, c.x + mm(r) * math.cos(a), c.y + mm(r) * math.sin(a), i)
            for r in (1.3, 1.6, 2.0) for a in [k * math.pi / 8 for k in range(16)])]
    near.sort(key=lambda i: abs(ps.Outline(i).Area()))
    for i in near:
        for tenths in range(16, 200, 3):
            for k in range(32):
                x, y = c.x + mm(tenths / 10) * math.cos(k * math.pi / 16), c.y + mm(tenths / 10) * math.sin(k * math.pi / 16)
                hit = any(math.hypot(x - v.GetPosition().x, y - v.GetPosition().y) < mm(VIA_DIA + 0.3)
                          for v in board.GetTracks() if v.GetClass() == "PCB_VIA")
                if not hit and roomy(ps, x, y, i) and roomy(kept[other], x, y):
                    add_via(board, pad.GetNet(), x, y)
                    return True
    return False


def main(path):
    if not os.path.isfile(path):
        sys.exit(f"GROUND TIES FAILED: board not found: {path}")
    spokes = vias = 0
    for round_no in range(MAX_ROUNDS):
        weak = weak_pads(path)
        if not weak:
            print(f"ground ties OK: {spokes} spokes and {vias} vias added")
            return
        board = pcbnew.LoadBoard(path)
        kept = fills(board)
        pads = {f"{f.GetReference()}.{p.GetNumber()}": p for f in board.GetFootprints() for p in f.Pads()}
        changed = 0
        for name, layer, isolated, _ in weak:
            pad = pads[name]
            if isolated and island_via(board, pad, layer, kept):
                vias += 1
                changed += 1
                continue
            t = spoke(board, pad, layer, kept[layer], others(board, layer), -1)
            if t is not None:
                board.Add(t)
                spokes += 1
                changed += 1
        if not changed:
            break
        pcbnew.SaveBoard(path, board)
    sys.exit("GROUND TIES INCOMPLETE:\n  " + "\n  ".join(f"{n}: {d}" for n, _, _, d in weak_pads(path)))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: tie_ground.py BOARD.kicad_pcb")
    main(sys.argv[1])
