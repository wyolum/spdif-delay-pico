"""Grid maze router for the carrier board. Used by gen_pcb.py; needs pcbnew.

Method, in one paragraph: copper is planned on a square grid of pitch GRID on two layers.
Every pad, hole and board edge claims the grid nodes too close to it for another net's track.
Nets are routed one at a time, shortest first. Each connection is a least-cost path (Dijkstra)
from one pad to the copper already laid for that net, moving only along x or y, with a cost
for bends, for using the back layer, and for vias. A finished path claims its neighbouring
node. GND is not routed as tracks: it is a filled zone on both layers.

GRID is 2.54 / 4 = 0.635 mm and gen_pcb.py puts pad 1 of every part on a grid node, so one track
fits exactly midway between two pads at 0.1 in pitch. All tracks are WIDTH wide.
Spacing guaranteed by the grid:
    track to track: centres at least one node apart, so gap >= 0.635 - 0.4 = 0.235 mm
    track to foreign pad: centre more than PAD_MARGIN beyond the pad, so gap > 0.41 - 0.2 = 0.21 mm
    via (0.8 mm): the 8 nodes around it are kept for its own net, so gap to a track >= 0.898 - 0.6 = 0.298 mm
Fails loudly, naming the net and pad, if any connection cannot be made.
"""
import heapq
import sys

import pcbnew

GRID = 0.635
PAD_MARGIN = 0.41          # mm beyond a pad's box that another net's track centre must stay out of
EDGE_MARGIN = 1.0          # mm from the board edge kept free of tracks
WIDTH = 0.4
POWER_NETS = {"+12V", "+5V", "VSYS", "+3V3", "/12V_IN", "/12V_F"}     # routed last
GND_HALO = 1.7             # mm around each GND pad kept free of tracks on the back, so the pour reaches it
SKIP_PREFIX = "unconnected-"                       # deliberately open pins: their pads only block
POUR_NET = "GND"
VIA_DIA, VIA_DRILL = 0.8, 0.4
COST_STEP = {0: 1.0, 1: 4.0}     # layer 0 = F.Cu, 1 = B.Cu. The back is mostly left to the ground pour
COST_BEND, COST_VIA = 0.6, 20.0
BLOCKED = -1
DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def route(board, nets, origin, size):
    """Route every net except the pour net, add the GND zones, and return a per-net summary."""
    ox, oy = origin
    w, h = size
    nx, ny = int(round(w / GRID)) + 1, int(round(h / GRID)) + 1
    own = [[[0] * ny for _ in range(nx)] for _ in range(2)]
    ids = {name: i + 1 for i, name in enumerate(sorted(nets))}
    mm = lambda v: pcbnew.FromMM(float(v))
    pos = lambda x, y: pcbnew.VECTOR2I(mm(x + ox), mm(y + oy))
    layer_id = {0: pcbnew.F_Cu, 1: pcbnew.B_Cu}

    def claim(layer, i, j, net):
        if 0 <= i < nx and 0 <= j < ny:
            cur = own[layer][i][j]
            if cur == 0:
                own[layer][i][j] = net
            elif cur != net:
                own[layer][i][j] = BLOCKED

    def claim_box(x0, y0, x1, y1, net):
        for i in range(int((x0 - 1e-6) // GRID) + 1, int((x1 + 1e-6) // GRID) + 1):
            for j in range(int((y0 - 1e-6) // GRID) + 1, int((y1 + 1e-6) // GRID) + 1):
                for layer in (0, 1):
                    claim(layer, i, j, net)

    # board edge
    k = int(round(EDGE_MARGIN / GRID))
    for i in range(nx):
        for j in range(ny):
            if i < k or j < k or i > nx - 1 - k or j > ny - 1 - k:
                own[0][i][j] = own[1][i][j] = BLOCKED

    # pads and holes
    terminals = {}
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            b = pad.GetBoundingBox()
            x0, y0 = pcbnew.ToMM(b.GetLeft()) - ox, pcbnew.ToMM(b.GetTop()) - oy
            x1, y1 = pcbnew.ToMM(b.GetRight()) - ox, pcbnew.ToMM(b.GetBottom()) - oy
            name = pad.GetNetname()
            net = ids.get(name, BLOCKED)
            claim_box(x0 - PAD_MARGIN, y0 - PAD_MARGIN, x1 + PAD_MARGIN, y1 + PAD_MARGIN, net)
            if net != BLOCKED and not name.startswith(SKIP_PREFIX):
                c = pad.GetPosition()
                cx, cy = pcbnew.ToMM(c.x) - ox, pcbnew.ToMM(c.y) - oy
                terminals.setdefault(name, []).append((f"{fp.GetReference()}.{pad.GetNumber()}", cx, cy))
        # keep-out areas drawn in a footprint (the Pico's antenna area) block tracks on both layers
        for zone in fp.Zones():
            if zone.GetIsRuleArea() and zone.GetDoNotAllowTracks():
                b = zone.GetBoundingBox()
                claim_box(pcbnew.ToMM(b.GetLeft()) - ox, pcbnew.ToMM(b.GetTop()) - oy,
                          pcbnew.ToMM(b.GetRight()) - ox, pcbnew.ToMM(b.GetBottom()) - oy, BLOCKED)
    # Reserve the free nodes around every pour-net pad on the back layer. Without this, tracks
    # can ring a GND pad on both layers and cut it off from the pour.
    if POUR_NET in ids:
        for fp in board.GetFootprints():
            for pad in fp.Pads():
                if pad.GetNetname() != POUR_NET:
                    continue
                b = pad.GetBoundingBox()
                x0, y0 = pcbnew.ToMM(b.GetLeft()) - ox - GND_HALO, pcbnew.ToMM(b.GetTop()) - oy - GND_HALO
                x1, y1 = pcbnew.ToMM(b.GetRight()) - ox + GND_HALO, pcbnew.ToMM(b.GetBottom()) - oy + GND_HALO
                for i in range(max(0, int((x0 - 1e-6) // GRID) + 1), min(nx, int((x1 + 1e-6) // GRID) + 1)):
                    for j in range(max(0, int((y0 - 1e-6) // GRID) + 1), min(ny, int((y1 + 1e-6) // GRID) + 1)):
                        if own[1][i][j] == 0:
                            own[1][i][j] = ids[POUR_NET]
    snapped = {}
    for name, pads in terminals.items():
        for label, cx, cy in pads:
            i, j = int(round(cx / GRID)), int(round(cy / GRID))
            if not (0 <= i < nx and 0 <= j < ny):
                sys.exit(f"ROUTING FAILED: pad {label} ({name}) is off the routing grid")
            for layer in (0, 1):
                own[layer][i][j] = ids[name]      # a pad's own centre is always enterable by its net
            snapped[label] = (i, j)

    def free(layer, i, j, net):
        return own[layer][i][j] in (0, net)

    def via_ok(i, j, net):
        return all(free(layer, i + di, j + dj, net)
                   for layer in (0, 1) for di in (-1, 0, 1) for dj in (-1, 0, 1)
                   if 0 <= i + di < nx and 0 <= j + dj < ny)

    def search(net, sources, targets, pad_nodes):
        """Least-cost path from any source node to any target node. Nodes are (layer, i, j)."""
        best, prev, heap = {}, {}, []
        for s in sources:
            best[(s, -1)] = 0.0
            heapq.heappush(heap, (0.0, s, -1))
        while heap:
            cost, node, d = heapq.heappop(heap)
            if cost > best.get((node, d), 1e18):
                continue
            if node in targets:
                path, state = [node], (node, d)
                while state in prev:
                    state = prev[state]
                    path.append(state[0])
                return path[::-1]
            layer, i, j = node
            moves = []
            for nd, (di, dj) in enumerate(DIRS):
                a, b = i + di, j + dj
                if 0 <= a < nx and 0 <= b < ny and free(layer, a, b, net):
                    moves.append(((layer, a, b), nd, COST_STEP[layer] + (COST_BEND if d not in (-1, nd) else 0.0)))
            other = 1 - layer
            if (i, j) in pad_nodes:
                moves.append(((other, i, j), -1, 0.0))            # a through-hole pad joins both layers
            elif via_ok(i, j, net):
                moves.append(((other, i, j), -1, COST_VIA))
            for nxt, nd, step in moves:
                c = cost + step
                if c < best.get((nxt, nd), 1e18):
                    best[(nxt, nd)] = c
                    prev[(nxt, nd)] = (node, d)
                    heapq.heappush(heap, (c, nxt, nd))
        return None

    def span(name):
        xs = [p[1] for p in terminals[name]]
        ys = [p[2] for p in terminals[name]]
        return (max(xs) - min(xs)) + (max(ys) - min(ys))

    summary, failures = {}, []
    order = sorted((n for n in terminals if n != POUR_NET and len(terminals[n]) > 1),
                   key=lambda n: (n in POWER_NETS, span(n)))
    for name in order:
        net, info = ids[name], nets[name]
        width = WIDTH
        pads = list(terminals[name])
        pad_nodes = {snapped[p[0]] for p in pads}
        mx = sum(p[1] for p in pads) / len(pads)
        my = sum(p[2] for p in pads) / len(pads)
        pads.sort(key=lambda p: abs(p[1] - mx) + abs(p[2] - my))
        first, todo = pads[0], pads[1:]
        tree = {(layer,) + snapped[first[0]] for layer in (0, 1)}
        done = [first]
        length, vias = 0.0, 0
        for label, cx, cy in pads:                                 # short stub from each pad centre to its node
            i, j = snapped[label]
            if abs(cx - i * GRID) > 1e-4 or abs(cy - j * GRID) > 1e-4:
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(pos(cx, cy))
                t.SetEnd(pos(i * GRID, j * GRID))
                t.SetWidth(mm(width))
                t.SetLayer(pcbnew.F_Cu)
                t.SetNet(info)
                board.Add(t)
        while todo:
            todo.sort(key=lambda p: min(abs(p[1] - q[1]) + abs(p[2] - q[2]) for q in done))
            label, cx, cy = todo.pop(0)
            sources = [(layer,) + snapped[label] for layer in (0, 1)]
            path = search(net, sources, tree, pad_nodes)
            if path is None:
                failures.append(f"{name}: no path to pad {label}")
                i0, j0 = snapped[label]
                rev = {v: k for k, v in ids.items()}
                for layer in (0, 1):
                    print(f"-- owners around {label} on layer {layer} (. free, # blocked, * own net, letter = other net)")
                    for j in range(max(0, j0 - 12), min(ny, j0 + 13)):
                        print("".join("." if own[layer][i][j] == 0 else "#" if own[layer][i][j] == BLOCKED
                                      else "*" if own[layer][i][j] == net else chr(96 + own[layer][i][j] % 26 + 1)
                                      for i in range(max(0, i0 - 30), min(nx, i0 + 31))))
                done.append((label, cx, cy))
                continue
            done.append((label, cx, cy))
            tree.update((layer,) + snapped[label] for layer in (0, 1))
            run = None
            for (la, ia, ja), (lb, ib, jb) in zip(path, path[1:]):
                if la != lb:
                    run = None
                    if (ia, ja) not in pad_nodes:
                        v = pcbnew.PCB_VIA(board)
                        v.SetPosition(pos(ia * GRID, ja * GRID))
                        v.SetViaType(pcbnew.VIATYPE_THROUGH)
                        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
                        v.SetWidth(pcbnew.F_Cu, mm(VIA_DIA))
                        v.SetDrill(mm(VIA_DRILL))
                        v.SetNet(info)
                        board.Add(v)
                        vias += 1
                    continue
                length += GRID
                step = (ib - ia, jb - ja)
                if run and run[0] == la and run[1] == step and run[2] == (ia, ja):
                    run[3].SetEnd(pos(ib * GRID, jb * GRID))       # extend the straight run
                    run[2] = (ib, jb)
                else:
                    t = pcbnew.PCB_TRACK(board)
                    t.SetStart(pos(ia * GRID, ja * GRID))
                    t.SetEnd(pos(ib * GRID, jb * GRID))
                    t.SetWidth(mm(width))
                    t.SetLayer(layer_id[la])
                    t.SetNet(info)
                    board.Add(t)
                    run = [la, step, (ib, jb), t]
            for layer, i, j in path:
                tree.add((layer, i, j))
                claim(layer, i, j, net)
            for (la, ia, ja), (lb, ib, jb) in zip(path, path[1:]):
                if la != lb and (ia, ja) not in pad_nodes:
                    for layer in (0, 1):
                        for di in (-1, 0, 1):
                            for dj in (-1, 0, 1):
                                claim(layer, ia + di, ja + dj, net)
        summary[name] = (len(pads), length, vias, width)
    if failures:
        sys.exit("ROUTING FAILED:\n  " + "\n  ".join(failures))

    summary = {k.lstrip("/"): v for k, v in summary.items()}
    add_ground_zones(board, origin, size)
    return summary


def add_ground_zones(board, origin, size):
    """Add an unfilled GND zone on each copper layer, inset 0.5 mm from the board edge.

    The zones are left unfilled: filling from a script crashes KiCad 10.0.3's Python.
    `kicad-cli pcb drc --refill-zones --save-board` fills them and saves the board.
    """
    ox, oy = origin
    w, h = size
    mm = lambda v: pcbnew.FromMM(float(v))
    gnd = board.FindNet(POUR_NET)
    if gnd is None:
        sys.exit(f"ROUTING FAILED: pour net {POUR_NET} is not on the board")
    for layer in (pcbnew.B_Cu, pcbnew.F_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(gnd)
        z.SetZoneName("GND_" + ("back" if layer == pcbnew.B_Cu else "front"))
        outline = z.Outline()
        outline.NewOutline()
        for x, y in ((0.5, 0.5), (w - 0.5, 0.5), (w - 0.5, h - 0.5), (0.5, h - 0.5)):
            outline.Append(mm(x + ox), mm(y + oy))
        z.SetLocalClearance(mm(0.3))
        z.SetMinThickness(mm(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        board.Add(z)
