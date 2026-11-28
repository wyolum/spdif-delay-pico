#!/usr/bin/env python3
"""Check that every part's footprint exists and that its pad numbers cover the symbol's pin numbers.

Usage: python3 check_footprints.py [KICAD_FOOTPRINT_DIR]
The stock library directory defaults to $KICAD_FOOTPRINT_DIR, then to the macOS KiCad app bundle.
Exits non-zero and names every problem. Pads with no symbol pin are listed, not treated as errors.
"""
import os
import re
import sys
from gen_schematic import FOOTPRINTS, PARTS

HERE = os.path.dirname(os.path.abspath(__file__))
MAC = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
if len(sys.argv) > 2:
    sys.exit("usage: check_footprints.py [KICAD_FOOTPRINT_DIR]")
stock = sys.argv[1] if len(sys.argv) == 2 else os.environ.get("KICAD_FOOTPRINT_DIR", MAC)
if not os.path.isdir(stock):
    sys.exit(f"FOOTPRINT CHECK FAILED: stock footprint directory not found: {stock}")

errors, notes = [], []
for ref in sorted(PARTS):
    lib, name = FOOTPRINTS[ref].split(":")
    base = HERE if lib == "spdif_delay" else stock
    path = os.path.join(base, lib + ".pretty", name + ".kicad_mod")
    if not os.path.isfile(path):
        errors.append(f"{ref}: footprint file missing: {path}")
        continue
    pads = set(re.findall(r'\(pad "([^"]+)"', open(path).read()))
    pins = {p[0] for p in PARTS[ref]["pins"]}
    if pins - pads:
        errors.append(f"{ref}: pins {sorted(pins - pads)} have no pad in {FOOTPRINTS[ref]} (pads: {sorted(pads)})")
    if pads - pins:
        notes.append(f"{ref}: pads {sorted(pads - pins)} of {name} have no symbol pin")
for n in notes:
    print("note:", n)
if errors:
    sys.exit("FOOTPRINT CHECK FAILED:\n  " + "\n  ".join(errors))
print(f"footprints OK: {len(PARTS)} parts, {len(set(FOOTPRINTS.values()))} distinct footprints, {len(notes)} notes")
