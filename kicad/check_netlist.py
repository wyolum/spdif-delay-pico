#!/usr/bin/env python3
"""Compare a KiCad netlist export against the intended connections in expected_nets.json.

Usage: kicad-cli sch export netlist -o out.net spdif-delay-pico.kicad_sch
       python3 check_netlist.py out.net
The netlist can come from any schematic, in any folder: the list does not depend on
gen_schematic.py. If a connection is meant to change, edit expected_nets.json to match.
Exits non-zero and names every mismatched net if the drawing and the table disagree.
"""
import json
import re
import sys
from pathlib import Path

TABLE = Path(__file__).resolve().with_name("expected_nets.json")

if len(sys.argv) != 2:
    sys.exit("usage: check_netlist.py NETLIST.net")
try:
    exp = {k: sorted(v) for k, v in json.loads(TABLE.read_text()).items()}
except (OSError, ValueError, AttributeError, TypeError) as e:
    sys.exit(f"NETLIST CHECK FAILED: cannot read the connection list {TABLE}: {e}")
if not exp or not all(exp.values()):
    sys.exit(f"NETLIST CHECK FAILED: the connection list {TABLE} is empty or has an empty net")
s = open(sys.argv[1]).read()
got = {}
for block in re.split(r"\(net\s*\(code", s)[1:]:
    name = re.search(r'\(name "([^"]+)"\)', block).group(1).lstrip("/")
    got[name] = sorted(f"{r}.{p}" for r, p in re.findall(r'\(node\s*\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)', block))
bad = False
for net in sorted(exp):
    if got.get(net) != exp[net]:
        bad = True
        print(f"MISMATCH {net}:\n  expected {exp[net]}\n  kicad    {got.get(net)}")
extra = [n for n in got if n not in exp and not n.startswith("unconnected-")]
if extra:
    bad = True
    print("UNEXPECTED NETS:", {n: got[n] for n in extra})
if not got:
    sys.exit(f"NETLIST CHECK FAILED: no nets parsed from {sys.argv[1]} (netlist format changed?)")
if bad:
    sys.exit("NETLIST CHECK FAILED")
print(f"netlist OK: {len(exp)} nets match, {sum(n.startswith('unconnected-') for n in got)} deliberate no-connects")
